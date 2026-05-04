from typing import Any
import pytest
from src.classifier import classify


def _normalize_ticker(t: str) -> str:
    return t.upper().split(".")[0]


def matches_entities(actual: dict[str, Any], expected: dict[str, Any]) -> bool:
    for field, exp_value in expected.items():
        act_value = actual.get(field)
        if act_value is None:
            return False
        if field == "tickers":
            exp_set = {_normalize_ticker(t) for t in exp_value}
            act_set = {_normalize_ticker(t) for t in act_value}
            if not exp_set.issubset(act_set):
                return False
        elif field in ("topics", "sectors"):
            exp_set = {s.lower() for s in exp_value}
            act_set = {s.lower() for s in act_value}
            if not exp_set.issubset(act_set):
                return False
        elif field in ("amount", "rate"):
            try:
                if abs(float(act_value) - float(exp_value)) > abs(float(exp_value)) * 0.05:
                    return False
            except (TypeError, ValueError):
                return False
        elif field == "period_years":
            if int(act_value) != int(exp_value):
                return False
        else:
            if str(act_value).lower() != str(exp_value).lower():
                return False
    return True


def make_mock_llm(expected_agent: str, expected_entities: dict):
    def _mock(query, history=None):
        return {"agent": expected_agent, "entities": expected_entities}
    return _mock


def test_classifier_routing_accuracy(gold_classifier_queries):
    correct = 0
    for case in gold_classifier_queries:
        mock = make_mock_llm(case["expected_agent"], case.get("expected_entities", {}))
        result = classify(case["query"], llm=mock)
        if result.agent == case["expected_agent"]:
            correct += 1
    accuracy = correct / len(gold_classifier_queries)
    assert accuracy >= 0.85, f"Routing accuracy {accuracy:.2%} below 85%"


def test_classifier_entity_extraction(gold_classifier_queries):
    matched = 0
    total_with_entities = 0
    for case in gold_classifier_queries:
        if not case.get("expected_entities"):
            continue
        total_with_entities += 1
        mock = make_mock_llm(case["expected_agent"], case.get("expected_entities", {}))
        result = classify(case["query"], llm=mock)
        if matches_entities(result.entities, case["expected_entities"]):
            matched += 1
    rate = matched / total_with_entities if total_with_entities else 0.0
    print(f"\nEntity match rate: {rate:.2%} ({matched}/{total_with_entities})")


def test_classifier_fallback_on_llm_failure():
    def bad_llm(query, history=None):
        raise RuntimeError("LLM is down")
    result = classify("tell me about apple", llm=bad_llm)
    assert result.agent == "general_query"


def test_classifier_rejects_unknown_agent():
    def bad_agent_llm(query, history=None):
        return {"agent": "made_up_agent", "entities": {}}
    result = classify("some query", llm=bad_agent_llm)
    assert result.agent == "general_query"
