# -*- coding: utf-8 -*-
"""Offline tests for Data Studio AI response parsing and normalization."""
import pytest

import studio_ai


def test_extract_json_handles_fences_and_prose():
    assert studio_ai._extract_json('```json\n{"sql":"SELECT 1"}\n```')["sql"] == "SELECT 1"
    assert studio_ai._extract_json('Here you go: {"rows":["Region"]}\nThanks')["rows"] == ["Region"]


def test_extract_json_rejects_invalid():
    with pytest.raises(studio_ai.AIError):
        studio_ai._extract_json("not json")


def test_normalize_nl2sql_blocks_writes():
    result = studio_ai._normalize_result("nl2sql", {"sql": "DELETE FROM t", "explanation": "x"}, {})
    assert result["sql"] == ""
    assert result["warnings"]


def test_normalize_nl2sql_keeps_select():
    result = studio_ai._normalize_result(
        "nl2sql",
        {"sql": "SELECT Region, SUM(Revenue) FROM sales GROUP BY Region", "explanation": "ok", "title": "Revenue"},
        {},
    )
    assert result["sql"].startswith("SELECT")
    assert result["title"] == "Revenue"
    assert result["warnings"] == []


def test_normalize_pivot_filters_and_values():
    result = studio_ai._normalize_result("pivot", {
        "name": "Sales pivot",
        "rows": ["Region", 123, ""],
        "values": [{"field": "Revenue", "agg": "sum"}, {"bad": True}],
        "filters": [{"field": "Status", "op": "equals", "value": "Won"}],
        "sort": {"direction": "desc"},
    }, {})
    assert result["rows"] == ["Region", "123"]
    assert result["values"] == [{"field": "Revenue", "agg": "sum"}]
    assert result["filters"][0]["field"] == "Status"


def test_normalize_dashboard_only_keeps_known_assets():
    result = studio_ai._normalize_result("dashboard", {
        "name": "Exec",
        "widgets": [
            {"type": "chart", "refId": "known", "title": "Known", "w": 6, "h": 4},
            {"type": "chart", "refId": "made-up", "title": "Unknown"},
            {"type": "pivot", "refId": "known", "w": 99, "h": 1},
        ],
    }, {"assets": [{"id": "known", "type": "chart"}]})
    assert [w["refId"] for w in result["widgets"]] == ["known", "known"]
    assert result["widgets"][1]["w"] == 12
    assert result["widgets"][1]["h"] == 2


def test_normalize_analysis_plan_requires_sections():
    with pytest.raises(studio_ai.AIError):
        studio_ai._normalize_result("analysis_plan", {"title": "Empty", "sections": []}, {})
    result = studio_ai._normalize_result("analysis_plan", {
        "title": "Review", "subtitle": "Sub",
        "sections": [{"title": "Summary", "prompt": "Summarize the result"}],
    }, {})
    assert result["sections"][0]["title"] == "Summary"


def test_normalize_automation_steps_and_schedule():
    result = studio_ai._normalize_result("automation", {
        "name": "Weekly",
        "trigger": {"type": "weekly", "time": "08:00", "days": [1, 8, 3]},
        "steps": [
            {"type": "refresh_pivot", "label": "Refresh", "assetId": "p1"},
            {"type": "create_pivot", "label": "New review", "assetId": "q1",
             "message": "Compare revenue by region and highlight the top two"},
            {"type": "create_analysis", "label": "Write review", "assetId": "q1",
             "message": "Explain the regional result for leadership"},
            {"type": "rm -rf", "label": "Nope"},
        ],
    }, {})
    assert result["trigger"]["days"] == [1, 3]
    assert [s["type"] for s in result["steps"]] == ["refresh_pivot", "create_pivot", "create_analysis"]
    assert result["steps"][1]["message"].startswith("Compare revenue")


def test_normalize_insight_shape():
    result = studio_ai._normalize_result("insight", {
        "summary": "Revenue is concentrated.",
        "observations": ["East leads"],
        "recommendations": ["Focus East"],
        "chart": {"type": "line", "title": "Trend", "x": "month", "value": "revenue", "agg": "sum"},
    }, {})
    assert result["chart"]["type"] == "line"
    assert result["observations"] == ["East leads"]


@pytest.mark.parametrize("chart_type", ["waterfall", "stacked100", "sankey", "treemap", "gauge"])
def test_normalize_chart_accepts_extended_types(chart_type):
    result = studio_ai._normalize_result("chart", {"name": "C", "type": chart_type, "x": "a", "value": "b"}, {})
    assert result["type"] == chart_type


def test_normalize_chart_falls_back_for_unknown_type():
    result = studio_ai._normalize_result("chart", {"name": "C", "type": "3d-pie", "x": "a", "value": "b"}, {})
    assert result["type"] == "bar"


@pytest.mark.parametrize("kind,expected", [
    ("file", "sqlite"),
    ("sqlite", "sqlite"),
    ("postgres", "PostgreSQL"),
    ("mysql", "MySQL"),
    ("sqlserver", "T-SQL"),
])
def test_normalize_nl2sql_passes_real_source_dialect(monkeypatch, kind, expected):
    captured = {}

    def fake_validate(sql, *, dialect="sqlite"):
        captured["dialect"] = dialect

    monkeypatch.setattr(studio_ai, "validate_read_sql", fake_validate)
    result = studio_ai._normalize_result(
        "nl2sql",
        {"sql": "SELECT 1"},
        {"source": {"kind": kind, "dialect": "whatever"}},
    )
    assert result["sql"] == "SELECT 1"
    assert captured["dialect"] == expected


def test_normalize_nl2sql_fails_closed_without_guard(monkeypatch):
    monkeypatch.setattr(studio_ai, "validate_read_sql", None)
    result = studio_ai._normalize_result("nl2sql", {"sql": "SELECT 1"}, {})
    assert result["sql"] == ""
    assert result["warnings"]


def test_clean_context_strips_credentials():
    cleaned = studio_ai._clean_context({
        "source": {"kind": "oracle", "password": "topsecret", "dsn": "scott/tiger@dbhost:1521/orcl"},
        "tables": [{"name": "t"}],
    })
    assert "password" not in cleaned["source"]
    assert "tiger" not in cleaned["source"]["dsn"]
    assert cleaned["tables"] == [{"name": "t"}]
    assert cleaned["source"]["kind"] == "oracle"


def test_clean_context_fails_closed_without_redactor(monkeypatch):
    monkeypatch.setattr(studio_ai, "strip_secrets", None)
    assert studio_ai._clean_context({"source": {"password": "topsecret"}}) == {}


def test_cap_prompt_truncates_and_flags():
    short, truncated = studio_ai._cap_prompt("hello")
    assert (short, truncated) == ("hello", False)
    long_prompt, truncated = studio_ai._cap_prompt("x" * (studio_ai.MAX_PROMPT_CHARS + 50))
    assert truncated is True
    assert len(long_prompt) > studio_ai.MAX_PROMPT_CHARS
    assert long_prompt.endswith("[request truncated]")
