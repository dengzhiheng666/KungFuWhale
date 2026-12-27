# -*- coding: utf-8 -*-
"""Strict accounting tests for KFW's DSH-compatible token usage and decode speed."""
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

import app
import common
import config
import server

ROOT = Path(__file__).resolve().parents[1]


class FakeWfile:
    def __init__(self):
        self.chunks = []

    def write(self, data):
        self.chunks.append(data)

    def flush(self):
        pass


def _usage(prompt=6477, completion=55, hit=6000, miss=477, total=None):
    return SimpleNamespace(
        prompt_tokens=prompt,
        completion_tokens=completion,
        total_tokens=(prompt + completion if total is None else total),
        prompt_cache_hit_tokens=hit,
        prompt_cache_miss_tokens=miss,
    )


def _delta(content=None, reasoning=None, tool_calls=None):
    return SimpleNamespace(content=content, reasoning_content=reasoning,
                           reasoning=None, tool_calls=tool_calls)


def _tool_delta(tid="call_1", name="read_file", arguments='{"path":"note.txt"}', index=0):
    return SimpleNamespace(
        index=index, id=tid,
        function=SimpleNamespace(name=name, arguments=arguments),
    )


def _chunk(delta=None, finish=None, usage=None):
    choices = []
    if delta is not None or finish is not None:
        choices = [SimpleNamespace(delta=delta, finish_reason=finish)]
    return SimpleNamespace(choices=choices, usage=usage)


def _events_for_agent(tmp_path, monkeypatch, streams):
    events = []
    monkeypatch.setattr(app, "sse", lambda wfile, obj: events.append(obj))

    class FakeCompletions:
        def __init__(self):
            self.it = iter(streams)

        def create(self, **kwargs):
            return next(self.it)

    client = SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions()))
    messages = [{"role": "user", "content": "Read note.txt, then answer."}]
    app.Handler._run_agent(
        None, FakeWfile(), client, dict(config.BACKENDS["deepseek"]), messages,
        4000, 0.2, 0.95, str(tmp_path), enable_thinking=True,
        mode="agent", reasoning_effort="max", zh=False,
    )
    return events


# ------------------------- Stream parsing: real DeepSeek chunk shapes -------------------------

def test_usage_on_finish_reason_chunk_with_tool_calls_is_captured_not_missed(monkeypatch):
    captured = []
    monkeypatch.setattr(common, "sse", lambda wfile, obj: captured.append(obj))
    final_delta = _delta(tool_calls=[_tool_delta(arguments='{"path":"note.txt"}')])
    chunks = [
        _chunk(delta=_delta(reasoning="I should read the file.")),
        _chunk(delta=final_delta, finish="tool_calls", usage=_usage()),
    ]
    acc = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0,
           "prompt_cache_hit_tokens": 0, "prompt_cache_miss_tokens": 0}
    completion, reasoning, tools, usage, first, finish = common._consume_stream(
        iter(chunks), FakeWfile(), 0.0, usage_acc=acc)

    assert finish == "tool_calls"
    assert "note.txt" in tools[0]["arguments"]
    assert reasoning == "I should read the file."
    assert first is not None  # a name-bearing/arguments-bearing tool delta starts decode timing
    expected = {"prompt_tokens": 6477, "completion_tokens": 55, "total_tokens": 6532,
                "prompt_cache_hit_tokens": 6000, "prompt_cache_miss_tokens": 477}
    assert usage == expected
    assert acc == expected
    assert [e["type"] for e in captured].count("tool_call") == 1
    assert [e["type"] for e in captured].count("reasoning") == 1


def test_usage_samples_are_replaced_not_summed_and_work_on_choices_empty_chunks(monkeypatch):
    monkeypatch.setattr(common, "sse", lambda wfile, obj: None)
    chunks = [
        # A provider that sends a usage-bearing finish chunk ...
        _chunk(delta=_delta(content="ok"), finish="stop", usage=_usage(100, 20, 80, 20)),
        # ... and then repeats the same cumulative sample on a choices=[] chunk.
        _chunk(usage=_usage(100, 20, 80, 20)),
    ]
    acc = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0,
           "prompt_cache_hit_tokens": 0, "prompt_cache_miss_tokens": 0}
    _text, _reasoning, _tools, usage, _first, finish = common._consume_stream(
        iter(chunks), FakeWfile(), 0.0, usage_acc=acc)
    assert finish == "stop"
    assert usage == {"prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120,
                     "prompt_cache_hit_tokens": 80, "prompt_cache_miss_tokens": 20}
    assert acc == usage  # replaced, not added twice -> no 240 total


def test_empty_protocol_only_tool_delta_does_not_start_first_token_clock(monkeypatch):
    monkeypatch.setattr(common, "sse", lambda wfile, obj: None)
    chunks = [
        _chunk(delta=_delta(tool_calls=[SimpleNamespace(
            index=0, id="call_1", function=SimpleNamespace(name=None, arguments=""))])),
        _chunk(delta=_delta(reasoning="first real token")),
    ]
    _t, _r, _tools, _usage_, first, _finish = common._consume_stream(iter(chunks), FakeWfile(), 0.0)
    assert first is not None
    # The timestamp must come from the reasoning chunk, not the empty tool delta.
    assert first > 0


# ------------------------- Emitted event matches DSH definitions -------------------------

def test_emit_usage_computes_decode_speed_as_output_tokens_over_first_to_finish(monkeypatch):
    events = []
    monkeypatch.setattr(common, "sse", lambda wfile, obj: events.append(obj))
    usage = {"prompt_tokens": 1000, "completion_tokens": 120, "total_tokens": 1120,
             "prompt_cache_hit_tokens": 800, "prompt_cache_miss_tokens": 200}
    common._emit_usage(
        FakeWfile(), usage, start_time=10.0, first_token_time=10.6,
        completion_time=11.0, model="deepseek-flash",
    )
    ev = events[-1]
    assert ev["type"] == "usage"
    assert ev["prompt_tokens"] == 1000 and ev["completion_tokens"] == 120
    assert ev["total_tokens"] == 1120
    assert ev["prompt_cache_hit_tokens"] == 800 and ev["prompt_cache_miss_tokens"] == 200
    assert ev["elapsed_ms"] == 1000       # model wall time: start -> finish
    assert ev["first_token_ms"] == 600    # TTFT, excluded from tok/s
    assert ev["decode_ms"] == 400         # first token -> finish only
    assert ev["tokens_per_second"] == 300.0
    assert ev["usage_source"] == "provider"
    assert ev["model"] == "deepseek-flash"
    assert isinstance(ev["completed_at_ms"], int)
    assert abs(int(time.time() * 1000) - ev["completed_at_ms"]) < 5000


def test_emit_usage_without_first_token_has_no_decode_speed_and_can_mark_estimated(monkeypatch):
    events = []
    monkeypatch.setattr(common, "sse", lambda wfile, obj: events.append(obj))
    usage = {"prompt_tokens": 50, "completion_tokens": 10, "total_tokens": 60}
    common._emit_usage(FakeWfile(), usage, 10.0, None, completion_time=11.0, estimated=True)
    ev = events[-1]
    assert ev["decode_ms"] is None and ev["first_token_ms"] is None
    assert ev["tokens_per_second"] == 0.0
    assert ev["usage_source"] == "estimated"
    common._emit_usage(FakeWfile(), usage, 10.0, 10.5, completion_time=10.75)
    ev = events[-1]
    assert ev["decode_ms"] == 250 and ev["tokens_per_second"] == 40.0


# ------------------------- Agent loop: exact per-call settlement -------------------------

def test_agent_emits_one_exact_provider_usage_event_per_call_and_totals_all_prompts(tmp_path, monkeypatch):
    (tmp_path / "note.txt").write_text("hello world\n", encoding="utf-8")
    streams = [
        [
            _chunk(delta=_delta(reasoning="Read the file.")),
            _chunk(delta=_delta(tool_calls=[_tool_delta()]), finish="tool_calls",
                   usage=_usage(prompt=6477, completion=55, hit=6000, miss=477)),
        ],
        [
            _chunk(delta=_delta(content="Done")),
            _chunk(delta=_delta(content="."), finish="stop",
                   usage=_usage(prompt=7000, completion=40, hit=6500, miss=500)),
        ],
    ]
    events = _events_for_agent(tmp_path, monkeypatch, streams)
    usages = [e for e in events if e.get("type") == "usage"]
    assert len(usages) == 2
    assert all(e["usage_source"] == "provider" for e in usages)
    assert all(e.get("model_usages", {}).get("deepseek-flash") for e in usages)
    assert sum(e["prompt_tokens"] for e in usages) == 6477 + 7000
    assert sum(e["completion_tokens"] for e in usages) == 55 + 40
    assert sum(e["total_tokens"] for e in usages) == 6532 + 7040
    assert sum(e["prompt_cache_hit_tokens"] for e in usages) == 6000 + 6500
    assert sum(e["prompt_cache_miss_tokens"] for e in usages) == 477 + 500
    assert all(e["decode_ms"] is not None and e["decode_ms"] >= 0 for e in usages)
    # No run-level aggregate after the per-call events.
    assert events[-1] == {"type": "done"}
    assert any(e.get("type") == "tool_result" for e in events)


def test_agent_does_not_fabricate_usage_when_provider_omits_it(tmp_path, monkeypatch):
    streams = [[
        _chunk(delta=_delta(content="Just an answer."), finish="stop", usage=None),
    ]]
    events = _events_for_agent(tmp_path, monkeypatch, streams)
    assert [e for e in events if e.get("type") == "usage"] == []
    assert events[-1] == {"type": "done"}


# ------------------------- Plain /chat streaming: one event per provider call -------------------------

def test_plain_chat_stream_emits_exact_usage_for_each_continuation_call(monkeypatch):
    events = []
    monkeypatch.setattr(server, "sse", lambda wfile, obj: events.append(obj))
    monkeypatch.setattr(app, "sse", lambda wfile, obj: events.append(obj))
    monkeypatch.setattr(server, "get_continue_enabled", lambda: True)
    monkeypatch.setattr(server, "get_continue_max_rounds", lambda: 2)
    monkeypatch.setitem(config.BACKENDS["deepseek"], "api_key", "test-key")
    streams = iter([
        [_chunk(delta=_delta(content="Hello"), finish="length",
                usage=_usage(prompt=100, completion=5, hit=80, miss=20))],
        [_chunk(delta=_delta(content=" world"), finish="stop",
                usage=_usage(prompt=110, completion=4, hit=100, miss=10))],
    ])
    monkeypatch.setattr(server, "_create_compatible", lambda client, kwargs: next(streams))
    fake_self = SimpleNamespace(wfile=FakeWfile())
    server.Handler._stream(fake_self, {
        "messages": [{"role": "user", "content": "hi"}],
        "backend": "deepseek", "mode": "ask", "max_tokens": 200,
        "lang": "en", "reasoning_effort": "max", "enable_thinking": True,
    })
    usages = [e for e in events if e.get("type") == "usage"]
    assert len(usages) == 2
    assert [e["prompt_tokens"] for e in usages] == [100, 110]
    assert [e["completion_tokens"] for e in usages] == [5, 4]
    assert [e["prompt_cache_hit_tokens"] for e in usages] == [80, 100]
    assert all(e["usage_source"] == "provider" and e["decode_ms"] is not None for e in usages)
    assert events[-1] == {"type": "done"}


# ------------------------- Frontend formula + persistence shape -------------------------

def test_frontend_usage_metrics_matches_dsh_formula_in_node():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js is needed to execute the pure frontend formula")
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    match = re.search(r"  function usageMetrics\(s\) \{.*?\n  \}", html, re.S)
    assert match, "usageMetrics(s) helper missing from index.html"
    script = "\n".join([
        "function sessionGenerationMs(s) { return (s && s.generationMs) || 0; }",
        match.group(0),
        "const m = usageMetrics({usagePrompt:1000, usageTokens:120, usageDecodeMs:400,",
        "  usageDecodeTokens:120, usageCacheHit:800, usageCacheMiss:200, generationMs:5000});",
        "const m2 = usageMetrics({usagePrompt:2100, usageTokens:50, usageDecodeMs:250,",
        "  usageDecodeTokens:50, usageCacheHit:1700, usageCacheMiss:400, generationMs:9000});",
        "console.log(JSON.stringify([m, m2]));",
    ])
    raw = subprocess.run([node, "-e", script], capture_output=True, text=True, check=True,
                         encoding="utf-8").stdout
    first, second = json.loads(raw)
    assert first["total"] == 1120
    assert first["speed"] == 300.0  # 120 output tokens / 0.4s decode time, not wall time
    assert first["cacheHitRate"] == 80
    assert second["total"] == 2150
    assert second["speed"] == 200.0  # aggregate outputs / aggregate decode time


def test_frontend_persists_decode_timing_and_ignores_estimated_usage_events():
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    assert "usageDecodeMs: 0, usageDecodeTokens: 0, usageCacheHit: 0, usageCacheMiss: 0" in html
    assert 'if (typeof s.usageDecodeMs !== "number") s.usageDecodeMs = 0;' in html
    assert 'if (typeof s.usageDecodeTokens !== "number") s.usageDecodeTokens = 0;' in html
    assert 'if (data.usage_source === "estimated") return;' in html
    assert "sm.usageDecodeMs = (sm.usageDecodeMs || 0) + Math.max(0, Number(data.decode_ms) || 0);" in html
    assert "sm.usageDecodeTokens = (sm.usageDecodeTokens || 0) + (data.completion_tokens || 0);" in html
    assert "liveUsageSnapshot" not in html


def test_frontend_peak_schedule_uses_beijing_time_not_browser_timezone():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js is needed to execute the pure frontend schedule helper")
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    match = re.search(r"  function isOffpeakBeijing\(now\) \{.*?\n  \}", html, re.S)
    assert match, "isOffpeakBeijing(now) helper missing from index.html"
    cases = [
        ("2026-12-21T00:59:00Z", True),    # Mon 08:59 Beijing (before morning peak)
        ("2026-12-21T01:00:00Z", False),   # Mon 09:00 Beijing (peak starts)
        ("2026-12-21T02:00:00Z", False),   # Mon 10:00 Beijing (peak)
        ("2026-12-21T04:30:00Z", True),    # Mon 12:30 Beijing (lunch break)
        ("2026-12-21T07:00:00Z", False),   # Mon 15:00 Beijing (peak)
        ("2026-12-21T10:00:00Z", True),    # Mon 18:00 Beijing (evening starts)
        ("2026-12-21T11:14:00Z", True),    # Mon 19:14 Beijing (this machine's reported test time)
        ("2026-12-20T02:00:00Z", True),    # Sunday 10:00 Beijing (weekend)
        ("2026-12-25T02:00:00Z", False),   # Friday 10:00 Beijing (peak)
    ]
    script = "\n".join([
        match.group(0),
        "const cases = " + json.dumps(cases) + ";",
        "console.log(JSON.stringify(cases.map(([iso]) => isOffpeakBeijing(new Date(iso)))));",
    ])
    env = dict(os.environ)
    env["TZ"] = "America/Toronto"
    raw = subprocess.run([node, "-e", script], capture_output=True, text=True, check=True,
                         encoding="utf-8", env=env).stdout
    assert json.loads(raw) == [expected for _iso, expected in cases]


# ------------------------- Cost: cache-hit pricing, settlement period and migration ----------

def _cost_helpers(html):
    pricing_start = html.index("  const USAGE_COST_VERSION = 3;")
    pricing_end = html.index("  let lastBalance = null;", pricing_start)
    helpers_start = html.index("  function isOffpeakBeijing(now) {")
    helpers_end = html.index("  function currentModelName() {", helpers_start)
    return html[pricing_start:pricing_end] + "\n" + html[helpers_start:helpers_end]


def test_cost_estimation_uses_cache_hit_miss_buckets_and_settlement_period():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js is needed to execute the pure frontend pricing helpers")
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    source = _cost_helpers(html)
    script = "\n".join([
        "const source = " + json.dumps(source) + ";",
        "const api = new Function(source + '; return { pricing, costForTokensCny, migrateUsageCost };')();",
        "const peakAt = new Date('2026-12-21T02:00:00Z');",       # Mon 10:00 Beijing
        "const offAt = new Date('2026-12-21T10:30:00Z');",       # Mon 18:30 Beijing
        "const out = {",
        "  chenPeak: api.costForTokensCny(43622514, 185570, 'deepseek-flash', 43123200, peakAt),",
        "  chenOff: api.costForTokensCny(43622514, 185570, 'deepseek-flash', 43123200, offAt),",
        "  proPeak: api.costForTokensCny(1000000, 100000, 'deepseek-v4-pro', 900000, peakAt),",
        "  allMiss: api.costForTokensCny(1000000, 0, 'deepseek-flash', 0, peakAt),",
        "  hitOnly: api.costForTokensCny(1000000, 0, 'deepseek-flash', 1000000, peakAt),",
        "  clamped: api.costForTokensCny(100, 0, 'deepseek-flash', 999999, peakAt),",
        "  unknown: api.costForTokensCny(1000000, 0, 'missing-model', 0, peakAt),",
        "  flashHitRates: api.pricing['deepseek-flash'].input_cache_hit_peak_cny_per_mtok,",
        "  proHitRates: api.pricing['deepseek-v4-pro'].input_cache_hit_offpeak_cny_per_mtok,",
        "};",
        "console.log(JSON.stringify(out));",
    ])
    raw = subprocess.run([node, "-e", script], capture_output=True, text=True, check=True,
                         encoding="utf-8").stdout
    result = json.loads(raw)
    assert result["chenPeak"] == pytest.approx(4.208116)
    assert result["chenOff"] == pytest.approx(2.104058)
    assert result["proPeak"] == pytest.approx(3.87)
    assert result["allMiss"] == pytest.approx(2.0)       # missing hit counts stay conservative
    assert result["hitOnly"] == pytest.approx(0.04)
    assert result["clamped"] == pytest.approx(0.000004)  # hit count cannot exceed prompt tokens
    assert result["unknown"] == 0
    assert result["flashHitRates"] == 0.04
    assert result["proHitRates"] == 0.15


def test_legacy_cache_heavy_session_cost_is_backfilled_for_session_and_messages():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js is needed to execute the pure frontend migration helpers")
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    source = _cost_helpers(html)
    script = "\n".join([
        "const source = " + json.dumps(source) + ";",
        "const api = new Function(source + '; return { migrateUsageCost, costBreakdownTotal };')();",
        "const legacy = { usagePrompt: 43622514, usageTokens: 185570, usageCacheHit: 43123200,",
        "  usageCacheMiss: 499314, usageCost: 88.72958799999995,",
        "  messages: [{ role: 'assistant', cost: 80, steps: [{ model: 'deepseek-flash', items: [",
        "    { kind: 'tool', name: 'text_to_speech', result: 'Generated speech (1386 billed characters, 10.0 s, voice: stella): a.wav' },",
        "    { kind: 'tool', name: 'speech_to_text', result: 'Transcript of a.wav (6.0 s audio, 200 billed seconds, about $0.01 at list price):\\nhi' },",
        "    { kind: 'tool', name: 'ocr', result: 'OCR result for doc.pdf (10 page(s), purpose=text_recognition):\\ntext' },",
        "    { kind: 'tool', name: 'web_search', result: 'Web search results for: x\\n- result' },",
        "    { kind: 'tool', name: 'web_fetch', result: '# Page\\n\\ncontent' },",
        "    { kind: 'tool', name: 'vision_read', result: \"Flash's description of x.jpg:\\nok\" },",
        "    { kind: 'tool', name: 'web_search', result: 'No results found for query: x' },",
        "    { kind: 'tool', name: 'web_search', result: 'Error: web search failed' }",
        "  ] }] },",
        "             { role: 'assistant', cost: 8.72958799999995, steps: [] }] };",
        "api.migrateUsageCost(legacy);",
        "const afterFirst = JSON.stringify({ cost: legacy.usageCost, messages: legacy.messages.map(m => m.cost) });",
        "api.migrateUsageCost(legacy);",
        "const afterSecond = JSON.stringify({ cost: legacy.usageCost, messages: legacy.messages.map(m => m.cost) });",
        "const completed = { usagePrompt: 1000000, usageTokens: 1000, usageCacheHit: 900000,",
        "  usageCost: 3.004, usageCostVersion: 2, messages: [{ role: 'assistant', cost: 3.004 }] };",
        "api.migrateUsageCost(completed);",
        "const noCacheInfo = { usagePrompt: 31632, usageTokens: 12837, usageCacheHit: 0,",
        "  usageCacheMiss: 0, usageCost: 0.08298, messages: [{ role: 'assistant', cost: 0.08298 }] };",
        "api.migrateUsageCost(noCacheInfo);",
        "console.log(JSON.stringify({ legacy, completed, noCacheInfo, afterFirst, afterSecond }));",
    ])
    raw = subprocess.run([node, "-e", script], capture_output=True, text=True, check=True,
                         encoding="utf-8").stdout
    result = json.loads(raw)
    legacy = result["legacy"]
    assert legacy["usageCostVersion"] == 3
    tool_costs = (1386 / 10000 * 3.0) + (200 / 3600 * 0.78) + (10 / 1000 * 1.5) + (2 / 1000 * 5.0)
    assert legacy["usageCost"] == pytest.approx(4.208116 + tool_costs)
    assert sum(m["cost"] for m in legacy["messages"]) == pytest.approx(legacy["usageCost"])
    assert legacy["messages"][0]["cost"] == pytest.approx(80 * 4.208116 / 88.72958799999995 + tool_costs)
    bd = legacy["usageCostBreakdown"]
    assert bd["llm"]["cny"] == pytest.approx(4.208116)
    assert bd["llm"]["cacheHitTokens"] == 43123200
    assert bd["llm"]["cacheMissTokens"] == 499314
    assert bd["llm"]["outputTokens"] == 185570
    assert bd["llm"]["byModel"]["deepseek-flash"]["cny"] == pytest.approx(4.208116)
    assert bd["tts"] == pytest.approx({"cny": 0.4158, "calls": 1, "billedChars": 1386})
    assert bd["asr"]["calls"] == 1 and bd["asr"]["billedSeconds"] == 200
    assert bd["asr"]["cny"] == pytest.approx(200 / 3600 * 0.78)
    assert bd["ocr"]["pages"] == 10 and bd["ocr"]["cny"] == pytest.approx(0.015)
    assert bd["web"]["searchCalls"] == 1 and bd["web"]["fetchCalls"] == 1
    assert bd["web"]["cny"] == pytest.approx(0.01)
    assert bd["unpriced"]["visionReads"] == 1
    assert result["afterFirst"] == result["afterSecond"]                 # one-time migration
    assert result["completed"]["usageCostVersion"] == 3
    assert result["completed"]["usageCost"] == pytest.approx(3.004)       # version 2 LLM total preserved
    assert result["noCacheInfo"]["usageCost"] == pytest.approx(0.08298)  # no hit data -> keep conservative cost
    assert result["noCacheInfo"]["usageCostVersion"] == 3


def test_usage_event_handler_prices_each_model_with_cache_hits_and_settlement_time():
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    assert "completed_at_ms" in html
    assert "addLlmUsageToBreakdown(llmDelta, mk, mu, completedAt);" in html
    assert "addLlmUsageToBreakdown(llmDelta, data.model || st.modelName || currentModelName(), data, completedAt);" in html
    assert 'data.type === "tool_usage"' in html
    assert "addToolUsageToBreakdown(toolDelta, rec, new Date())" in html
    assert "sm.usageCostVersion = USAGE_COST_VERSION;" in html
    assert '"input_cache_hit_peak_cny_per_mtok": 0.04' in (ROOT / "config.py").read_text(encoding="utf-8")


def test_cost_ledger_adds_llm_tts_asr_ocr_and_web_records():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js is needed to execute the pure frontend ledger helpers")
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    source = _cost_helpers(html)
    script = "\n".join([
        "const source = " + json.dumps(source) + ";",
        "const api = new Function(source + '; return { newCostBreakdown, normalizeCostBreakdown, addCostBreakdown, addLlmUsageToBreakdown, addToolUsageToBreakdown, costBreakdownTotal, toolPricing };')();",
        "const bd = api.newCostBreakdown();",
        "const peak = new Date('2026-12-21T02:00:00Z');",
        "api.addLlmUsageToBreakdown(bd, 'deepseek-flash', { prompt_tokens: 1000000, completion_tokens: 100000,",
        "  prompt_cache_hit_tokens: 900000 }, peak);",
        "api.addToolUsageToBreakdown(bd, { category: 'tts', calls: 2, billedChars: 10000, cny: 3.0 });",
        "api.addToolUsageToBreakdown(bd, { category: 'asr', calls: 2, billedSeconds: 3600, cny: 0.78 });",
        "api.addToolUsageToBreakdown(bd, { category: 'ocr', calls: 1, pages: 1000, cny: 1.5 });",
        "api.addToolUsageToBreakdown(bd, { category: 'web', kind: 'search', calls: 1, cny: 0.005 });",
        "api.addToolUsageToBreakdown(bd, { category: 'web', kind: 'fetch', calls: 1, cny: 0.005 });",
        "const copy = api.normalizeCostBreakdown(JSON.parse(JSON.stringify(bd)));",
        "api.addCostBreakdown(copy, bd);",
        "console.log(JSON.stringify({ bd, total: api.costBreakdownTotal(bd), doubled: api.costBreakdownTotal(copy),",
        "  toolRates: api.toolPricing }));",
    ])
    raw = subprocess.run([node, "-e", script], capture_output=True, text=True, check=True,
                         encoding="utf-8").stdout
    result = json.loads(raw)
    bd = result["bd"]
    # 900k cached input at ¥0.04 + 100k uncached at ¥2 + 100k output at ¥8 per 1M.
    assert bd["llm"]["cny"] == pytest.approx(1.036)
    assert bd["llm"]["calls"] == 1
    assert bd["llm"]["cacheHitTokens"] == 900000 and bd["llm"]["cacheMissTokens"] == 100000
    assert bd["tts"] == {"cny": 3.0, "calls": 2, "billedChars": 10000}
    assert bd["asr"] == {"cny": 0.78, "calls": 2, "billedSeconds": 3600}
    assert bd["ocr"] == {"cny": 1.5, "calls": 1, "pages": 1000}
    assert bd["web"] == {"cny": 0.01, "calls": 2, "searchCalls": 1, "fetchCalls": 1}
    assert result["total"] == pytest.approx(1.036 + 3.0 + 0.78 + 1.5 + 0.01)
    assert result["doubled"] == pytest.approx(result["total"] * 2)
    assert result["toolRates"]["tts"]["list_cny"] == 3.0
    assert result["toolRates"]["asr"]["list_cny"] == 0.78
    assert result["toolRates"]["ocr"]["list_cny"] == 1.5
    assert result["toolRates"]["search"]["list_cny"] == 5.0
