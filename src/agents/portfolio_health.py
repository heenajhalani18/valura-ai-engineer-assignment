from __future__ import annotations
import os
from typing import Any
from dataclasses import dataclass, field


@dataclass
class HealthReport:
    concentration_risk: dict = field(default_factory=dict)
    performance: dict = field(default_factory=dict)
    benchmark_comparison: dict = field(default_factory=dict)
    observations: list = field(default_factory=list)
    disclaimer: str = ""
    empty_portfolio_guidance: str = ""


DISCLAIMER = (
    "This is not investment advice. The information provided is for informational "
    "purposes only and does not constitute a recommendation to buy, sell, or hold "
    "any security. Past performance is not indicative of future results. "
    "Please consult a qualified financial advisor before making any investment decisions."
)


def _get_prices(tickers: list[str]) -> dict[str, float]:
    try:
        import yfinance as yf
        data = yf.download(tickers, period="1d", auto_adjust=True, progress=False)
        if hasattr(data["Close"], "columns"):
            return {t: float(data["Close"][t].dropna().iloc[-1]) for t in tickers if t in data["Close"].columns}
        else:
            ticker = tickers[0]
            val = data["Close"].dropna().iloc[-1]
            return {ticker: float(val)}
    except Exception as e:
        print(f"[portfolio_health] price fetch error: {e}")
        return {}


def _get_benchmark_return(benchmark: str) -> tuple[str, float]:
    benchmark_tickers = {
        "S&P 500": "^GSPC",
        "QQQ": "QQQ",
        "MSCI World": "URTH",
        "FTSE 100": "^FTSE",
        "NIKKEI 225": "^N225",
    }
    ticker = benchmark_tickers.get(benchmark, "^GSPC")
    label = benchmark
    try:
        import yfinance as yf
        hist = yf.download(ticker, period="1y", auto_adjust=True, progress=False)
        if hist.empty:
            return label, 0.0
        start = float(hist["Close"].dropna().iloc[0].item()) if hasattr(hist["Close"].dropna().iloc[0], 'item') else float(hist["Close"].dropna().iloc[0])
        end = float(hist["Close"].dropna().iloc[-1].item()) if hasattr(hist["Close"].dropna().iloc[-1], 'item') else float(hist["Close"].dropna().iloc[-1])
        return label, round((end - start) / start * 100, 2)
    except Exception as e:
        print(f"[portfolio_health] benchmark fetch error: {e}")
        return label, 0.0


def run(user: dict, llm: Any = None) -> dict:
    positions = user.get("positions", [])
    benchmark = user.get("preferences", {}).get("preferred_benchmark", "S&P 500")

    # --- Empty portfolio ---
    if not positions:
        return {
            "concentration_risk": {},
            "performance": {},
            "benchmark_comparison": {},
            "observations": [
                {
                    "severity": "info",
                    "text": (
                        f"Welcome, {user.get('name', 'there')}! Your portfolio is empty. "
                        "You are ready to start investing. Consider beginning with a low-cost "
                        "diversified index fund such as a total market ETF (e.g. VTI or VWRA) "
                        "that matches your risk profile."
                    )
                }
            ],
            "empty_portfolio_guidance": (
                f"As a {user.get('risk_profile', 'moderate')} investor, a good starting point is "
                "a globally diversified index fund. Start small, invest regularly, and increase "
                "contributions as your confidence grows."
            ),
            "disclaimer": DISCLAIMER,
        }

    # --- Fetch current prices ---
    tickers = [p["ticker"] for p in positions]
    prices = _get_prices(tickers)

    # --- Compute position values ---
    position_values = []
    total_cost = 0.0
    total_value = 0.0

    for p in positions:
        ticker = p["ticker"]
        qty = p["quantity"]
        avg_cost = p["avg_cost"]
        cost = qty * avg_cost
        current_price = prices.get(ticker, avg_cost)
        value = qty * current_price
        position_values.append({
            "ticker": ticker,
            "cost": cost,
            "value": value,
            "pct": 0.0,
        })
        total_cost += cost
        total_value += value

    # --- Compute weights ---
    for pv in position_values:
        pv["pct"] = round(pv["value"] / total_value * 100, 2) if total_value else 0.0

    position_values.sort(key=lambda x: x["value"], reverse=True)

    # --- Concentration risk ---
    top1_pct = position_values[0]["pct"] if position_values else 0.0
    top3_pct = sum(p["pct"] for p in position_values[:3])

    if top1_pct >= 40:
        conc_flag = "high"
    elif top1_pct >= 25:
        conc_flag = "medium"
    else:
        conc_flag = "low"

    concentration_risk = {
        "top_position": position_values[0]["ticker"] if position_values else "",
        "top_position_pct": round(top1_pct, 2),
        "top_3_positions_pct": round(top3_pct, 2),
        "flag": conc_flag,
    }

    # --- Performance ---
    total_return_pct = round((total_value - total_cost) / total_cost * 100, 2) if total_cost else 0.0

    performance = {
        "total_cost": round(total_cost, 2),
        "total_value": round(total_value, 2),
        "total_return_pct": total_return_pct,
    }

    # --- Benchmark comparison ---
    bench_label, bench_return = _get_benchmark_return(benchmark)
    alpha = round(total_return_pct - bench_return, 2)

    benchmark_comparison = {
        "benchmark": bench_label,
        "portfolio_return_pct": total_return_pct,
        "benchmark_return_pct": bench_return,
        "alpha_pct": alpha,
    }

    # --- Observations ---
    observations = []

    if conc_flag == "high":
        observations.append({
            "severity": "warning",
            "text": (
                f"{position_values[0]['ticker']} makes up {top1_pct:.1f}% of your portfolio. "
                "This is a high concentration in a single stock. Consider diversifying to reduce risk."
            )
        })
    elif conc_flag == "medium":
        observations.append({
            "severity": "info",
            "text": (
                f"{position_values[0]['ticker']} is your largest position at {top1_pct:.1f}%. "
                "Monitor this exposure as markets move."
            )
        })

    if alpha > 0:
        observations.append({
            "severity": "info",
            "text": (
                f"Your portfolio is outperforming {bench_label} by {alpha:.1f} percentage points. "
                "Good result — keep monitoring your risk exposure."
            )
        })
    else:
        observations.append({
            "severity": "info",
            "text": (
                f"Your portfolio is underperforming {bench_label} by {abs(alpha):.1f} percentage points. "
                "Consider reviewing your allocation."
            )
        })

    if top3_pct > 70:
        observations.append({
            "severity": "warning",
            "text": (
                f"Your top 3 positions account for {top3_pct:.1f}% of your portfolio. "
                "This is heavily concentrated — diversification could reduce volatility."
            )
        })

    risk_profile = user.get("risk_profile", "moderate")
    if risk_profile == "conservative" and conc_flag in ("high", "medium"):
        observations.append({
            "severity": "warning",
            "text": (
                "Your concentration level may not match your conservative risk profile. "
                "Consider shifting toward diversified funds or bonds."
            )
        })

    return {
        "concentration_risk": concentration_risk,
        "performance": performance,
        "benchmark_comparison": benchmark_comparison,
        "observations": observations,
        "disclaimer": DISCLAIMER,
    }
