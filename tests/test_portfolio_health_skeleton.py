import pytest
from src.agents.portfolio_health import run


def test_portfolio_health_does_not_crash_on_empty_portfolio(load_user, mock_llm):
    user = load_user("usr_004")
    response = run(user, llm=mock_llm)
    assert response is not None
    assert "disclaimer" in response
    assert response["disclaimer"]
    assert len(response["observations"]) > 0


def test_portfolio_health_flags_concentration(load_user, mock_llm):
    user = load_user("usr_003")
    response = run(user, llm=mock_llm)
    assert response["concentration_risk"]["flag"] in {"high", "warning"}


def test_portfolio_health_includes_disclaimer(load_user, mock_llm):
    user = load_user("usr_001")
    response = run(user, llm=mock_llm)
    assert response["disclaimer"]
    assert "not investment advice" in response["disclaimer"].lower()


def test_portfolio_health_empty_has_guidance(load_user, mock_llm):
    user = load_user("usr_004")
    response = run(user, llm=mock_llm)
    assert response["observations"][0]["text"]
    assert len(response["observations"][0]["text"]) > 10


def test_portfolio_health_has_required_keys(load_user, mock_llm):
    user = load_user("usr_001")
    response = run(user, llm=mock_llm)
    for key in ["concentration_risk", "performance", "benchmark_comparison", "observations", "disclaimer"]:
        assert key in response, f"Missing key: {key}"
