from __future__ import annotations
import json
import os
from dataclasses import dataclass, field
from typing import Any
from dotenv import load_dotenv

load_dotenv()


@dataclass
class ClassifierResult:
    agent: str
    entities: dict[str, Any] = field(default_factory=dict)
    safety_verdict: str = "ok"
    raw: dict = field(default_factory=dict)


AGENT_TAXONOMY = {
    "portfolio_health", "market_research", "investment_strategy",
    "financial_planning", "financial_calculator", "risk_assessment",
    "product_recommendation", "predictive_analysis", "customer_support",
    "general_query",
}

FALLBACK_RESULT = ClassifierResult(agent="general_query", entities={})

_SYSTEM_PROMPT = """
You are the intent classifier for Valura, a wealth management platform.
Return ONLY a JSON object, no markdown, no explanation.

Schema:
{
  "agent": "<agent name>",
  "entities": { <only fields present in query> },
  "safety_verdict": "ok" | "review"
}

Agents:
- portfolio_health       -> user asks about their own portfolio health, diversification, concentration, benchmark, overall performance
- market_research        -> factual/recent info about a ticker, sector, index, or market event
- investment_strategy    -> buy/sell/hold/rebalance/hedge advice
- financial_planning     -> retirement, savings goals, college fund, house, FIRE
- financial_calculator   -> math: DCA, mortgage, future value, FX conversion, tax
- risk_assessment        -> risk metrics, beta, drawdown, stress test, what-if
- product_recommendation -> recommend a specific fund or ETF
- predictive_analysis    -> forecasts, future value predictions
- customer_support       -> platform issues, login, account, transaction history
- general_query          -> greetings, thanks, definitions, educational, anything else

Entity vocabulary (include only what is explicitly present):
- tickers      : array of uppercase strings e.g. ["AAPL", "ASML.AS"]
- amount       : number
- currency     : ISO 4217 e.g. "USD"
- rate         : decimal e.g. 0.08 for 8%
- period_years : integer
- frequency    : "daily"|"weekly"|"monthly"|"yearly"
- horizon      : "6_months"|"1_year"|"5_years"
- time_period  : "today"|"this_week"|"this_month"|"this_year"
- topics       : array of strings
- sectors      : array of strings
- index        : "S&P 500"|"FTSE 100"|"NIKKEI 225"|"MSCI World"
- action       : "buy"|"sell"|"hold"|"hedge"|"rebalance"
- goal         : "retirement"|"education"|"house"|"FIRE"|"emergency_fund"

Rules:
1. Return ONLY valid JSON.
2. Multi-intent -> pick PRIMARY intent.
3. Follow-up queries -> use history to resolve pronouns and carry entities.
4. Topic switch -> do NOT carry entities from prior topic.
5. Gibberish -> general_query, empty entities.
6. Typos in company names -> resolve to correct ticker.
7. Single ticker no verb -> market_research.
8. Portfolio health + action question -> portfolio_health is primary.
"""


def _call_gemini(prompt: str) -> dict:
    from google import genai
    from google.genai import types
    client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY", ""))
    response = client.models.generate_content(
        model="gemini-2.0-flash",
        contents=_SYSTEM_PROMPT + "\n\nUser query: " + prompt,
        config=types.GenerateContentConfig(temperature=0, max_output_tokens=300)
    )
    text = response.text.strip()
    if text.startswith("```"):
        text = text.split("```")[1]
        if text.startswith("json"):
            text = text[4:]
    return json.loads(text.strip())


def classify(
    query: str,
    history: list[str] | None = None,
    llm: Any = None,
    model: str | None = None,
) -> ClassifierResult:
    if llm is not None:
        try:
            raw = llm(query, history)
        except Exception as exc:
            print(f"[classifier] mock LLM error, falling back: {exc}")
            return FALLBACK_RESULT
        agent = raw.get("agent", "general_query")
        if agent not in AGENT_TAXONOMY:
            agent = "general_query"
        return ClassifierResult(
            agent=agent,
            entities=raw.get("entities", {}),
            safety_verdict=raw.get("safety_verdict", "ok"),
            raw=raw,
        )

    # Build prompt with history
    full_prompt = query
    if history:
        history_text = "\n".join(f"User: {t}" for t in history)
        full_prompt = f"Conversation history:\n{history_text}\n\nCurrent query: {query}"

    # Try Gemini first, fall back gracefully
    try:
        gemini_key = os.environ.get("GEMINI_API_KEY", "")
        openai_key = os.environ.get("OPENAI_API_KEY", "")

        if gemini_key:
            raw = _call_gemini(full_prompt)
        elif openai_key:
            from openai import OpenAI
            client = OpenAI(api_key=openai_key)
            chosen_model = model or os.environ.get("CLASSIFIER_MODEL", "gpt-4o-mini")
            response = client.chat.completions.create(
                model=chosen_model,
                messages=[
                    {"role": "system", "content": _SYSTEM_PROMPT},
                    {"role": "user", "content": full_prompt}
                ],
                temperature=0,
                max_tokens=300,
                response_format={"type": "json_object"},
            )
            raw = json.loads(response.choices[0].message.content.strip())
        else:
            print("[classifier] No API key found, falling back")
            return FALLBACK_RESULT

        agent = raw.get("agent", "general_query")
        if agent not in AGENT_TAXONOMY:
            agent = "general_query"
        return ClassifierResult(
            agent=agent,
            entities=raw.get("entities", {}),
            safety_verdict=raw.get("safety_verdict", "ok"),
            raw=raw,
        )

    except Exception as exc:
        print(f"[classifier] LLM error, falling back: {exc}")
        return FALLBACK_RESULT
