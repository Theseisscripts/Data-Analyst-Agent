"""Tests for the deterministic dataset tools and Gemini function-call loop."""

from __future__ import annotations

import pandas as pd

from app.agents import gemini_agent
from app.agents.gemini_agent import execute_dataset_tool, run_analyst


def sample_frame() -> pd.DataFrame:
    return pd.DataFrame({"sales": [10, 20, 30, 40], "region": ["East", "West", "East", "North"]})


def test_overview_tool_returns_actual_dataset_facts() -> None:
    result = execute_dataset_tool("get_dataset_overview", {}, sample_frame())
    assert result["rows"] == 4
    assert result["columns_count"] == 2
    assert result["columns"][0]["name"] == "sales"


def test_column_statistics_and_value_counts() -> None:
    frame = sample_frame()
    stats = execute_dataset_tool("get_column_statistics", {"column": "sales"}, frame)
    counts = execute_dataset_tool("get_value_counts", {"column": "region", "limit": 2}, frame)
    assert stats["statistics"]["mean"] == 25
    assert counts["values"][0] == {"value": "East", "count": 2}


def test_unknown_column_is_a_clear_tool_error() -> None:
    try:
        execute_dataset_tool("get_column_statistics", {"column": "missing"}, sample_frame())
    except ValueError as exc:
        assert "Unknown column" in str(exc)
    else:
        raise AssertionError("Expected an unknown-column error")


def test_gemini_function_call_is_executed_and_returned(monkeypatch) -> None:
    responses = [
        {"candidates": [{"content": {"role": "model", "parts": [{"functionCall": {"name": "get_dataset_overview", "args": {}}}]}}]},
        {"candidates": [{"content": {"role": "model", "parts": [{"text": "The dataset has 4 rows and 2 columns."}]}}]},
    ]
    sent_payloads = []

    def fake_post(model, api_key, payload, timeout):
        sent_payloads.append(payload)
        return responses.pop(0)

    monkeypatch.setattr(gemini_agent, "_post_generate_content", fake_post)
    result = run_analyst("Summarize this dataset", sample_frame(), "fake-key", "gemini-test")
    assert result.answer == "The dataset has 4 rows and 2 columns."
    assert len(result.tool_calls) == 1
    assert result.tool_calls[0]["status"] == "success"
    assert sent_payloads[1]["contents"][-1]["parts"][0]["functionResponse"]["name"] == "get_dataset_overview"


def test_provider_error_is_not_silently_ignored(monkeypatch) -> None:
    class FakeResponse:
        ok = False
        status_code = 401
        text = "unauthorized"

        @staticmethod
        def json():
            return {"error": {"status": "UNAUTHENTICATED", "message": "API key not valid"}}

    monkeypatch.setattr(gemini_agent.requests, "post", lambda *args, **kwargs: FakeResponse())
    try:
        gemini_agent._post_generate_content("gemini-test", "invalid-key", {}, 5)
    except gemini_agent.GeminiAPIError as exc:
        assert "401" in str(exc)
        assert "API key not valid" in str(exc)
    else:
        raise AssertionError("Expected the API error to be surfaced")
