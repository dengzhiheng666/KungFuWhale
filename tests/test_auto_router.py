# -*- coding: utf-8 -*-
"""Unit tests for the Auto model (Pro planner + Pro/Flash routing). No network required."""
import agent
import common
import config


def test_parse_auto_plan_valid():
    text = ('```json\n{"phases":[{"title":"Explore","model":"flash","reason":"vision"},'
            '{"title":"Build","model":"pro"}],"rationale":"split"}\n```')
    phases, rationale = agent._parse_auto_plan(text)
    assert [p["title"] for p in phases] == ["Explore", "Build"]
    assert [p["model"] for p in phases] == ["flash", "pro"]
    assert phases[0]["detail"] == "vision"
    assert rationale == "split"


def test_parse_auto_plan_noisy_output():
    # Full-width punctuation + prose around the JSON must still parse.
    text = ('这是计划：｛"phases":［{"title":"A","model":"flash","reason":"x"}］,'
            '"rationale":"r"｝。完成。')
    phases, rationale = agent._parse_auto_plan(text)
    assert phases and phases[0]["title"] == "A"
    assert rationale == "r"


def test_parse_auto_plan_needs_media():
    phases, _ = agent._parse_auto_plan(
        '{"phases":[{"title":"Look","model":"flash","needs_media":true,"reason":"vision"}]}')
    assert phases[0]["needs_media"] is True


def test_parse_auto_plan_bare_list():
    phases, _ = agent._parse_auto_plan('[{"title":"A","model":"pro"}]')
    assert phases and phases[0]["model"] == "pro"


def test_parse_auto_plan_invalid_falls_back():
    for bad in ("", "not json", '{"phases": []}', "[]"):
        phases, _ = agent._parse_auto_plan(bad)
        assert len(phases) == 1
        assert phases[0]["model"] == config.AUTO_DEFAULT_MODEL


def test_parse_auto_plan_unknown_model_defaults():
    phases, _ = agent._parse_auto_plan('{"phases":[{"title":"X","model":"weird"}]}')
    assert phases[0]["model"] == config.AUTO_DEFAULT_MODEL


def test_latest_user_has_media():
    assert agent._latest_user_has_media([
        {"role": "assistant", "content": "hi"},
        {"role": "user", "content": [{"type": "text", "text": "x"},
                                     {"type": "file", "file_id": "f"}]},
    ]) is True
    assert agent._latest_user_has_media([
        {"role": "user", "content": [{"type": "text", "text": "x"}]},
    ]) is False


def test_router_forces_flash_for_media_first_step():
    plan = [{"title": "a", "model": "pro", "status": "in_progress"}]
    router = agent.AutoRouter(plan, has_media=True)
    cfg, _client, model = router.resolve([], plan)
    assert model == "flash"
    assert cfg["model"] == config.BACKENDS["deepseek"]["model"]
    # After the first step the planner's assignment applies again.
    _cfg, _client, model = router.resolve([], plan)
    assert model == "pro"


def test_router_needs_media_phase_forces_flash():
    plan = [
        {"title": "a", "model": "flash", "status": "completed"},
        {"title": "b", "model": "pro", "status": "in_progress", "needs_media": True},
    ]
    router = agent.AutoRouter(plan, has_media=True)
    router.first_step = False
    _cfg, _client, model = router.resolve([], plan)
    assert model == "flash"


def test_project_media_for_text_strips_media_keeps_ocr():
    messages = [{"role": "user", "content": [
        {"type": "text", "text": "look"},
        {"type": "file", "file_id": "file-api-x"},
        {"type": "image_url", "image_url": {"url": "data:image/png;base64,AAA"}},
        {"type": "text", "text": "[OCR] text"},
    ]}]
    projected = agent._project_media_for_text(messages)
    assert [p["type"] for p in projected[0]["content"]] == ["text", "text"]
    assert projected[0]["content"][1]["text"] == "[OCR] text"
    assert len(messages[0]["content"]) == 4  # original untouched


def test_router_selects_phase_model_and_escalates():
    plan = [
        {"title": "a", "model": "flash", "status": "in_progress"},
        {"title": "b", "model": "pro", "status": "pending"},
    ]
    router = agent.AutoRouter(plan)
    cfg, _client, model = router.resolve([], plan)
    assert model == "flash"
    assert cfg["model"] == config.BACKENDS["deepseek"]["model"]
    router.note_turn("flash", True)
    _cfg, _client, model = router.resolve([], plan)
    assert model == "pro"


def test_router_route_model_cap_per_phase():
    plan = [{"title": "a", "model": "flash", "status": "in_progress"}]
    router = agent.AutoRouter(plan)
    assert "scheduled" in router.request_model("pro", "hard")
    _cfg, _client, model = router.resolve([], plan)
    assert model == "pro"
    # AUTO_MAX_SWITCHES_PER_PHASE defaults to 2, so the second switch is allowed and the third blocked.
    assert "scheduled" in router.request_model("flash", "x")
    assert router.request_model("pro", "y").startswith("Error:")


def test_planner_messages_strips_tool_messages():
    messages = [
        {"role": "user", "content": "task"},
        {"role": "tool", "content": "ignored"},
        {"role": "assistant", "content": "ok"},
    ]
    planner = agent._planner_messages(messages)
    assert planner[0]["role"] == "system"
    assert [m["role"] for m in planner[1:]] == ["user", "assistant"]


def test_emit_usage_carries_model_breakdown():
    class Wfile:
        def __init__(self):
            self.buf = b""

        def write(self, b):
            self.buf += b

        def flush(self):
            pass

    wfile = Wfile()
    common._emit_usage(
        wfile,
        {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        1.0, None,
        model="deepseek-flash",
        model_usages={"deepseek-flash": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}},
    )
    text = wfile.buf.decode("utf-8")
    assert "model_usages" in text
    assert "deepseek-flash" in text


def test_plan_auto_route_finalizes_when_truncated(monkeypatch):
    """A truncated planning turn must still yield a plan via the no-tools finalization call."""
    from types import SimpleNamespace

    calls = {"n": 0}

    def fake_create(client, kwargs, max_attempts=4):
        calls["n"] += 1
        if calls["n"] == 1:
            truncated = SimpleNamespace(content='{"phases":[{"title":"Cut',
                                         tool_calls=None, reasoning_content=None)
            return SimpleNamespace(
                choices=[SimpleNamespace(finish_reason="length", message=truncated)],
                usage=None,
            )
        valid = SimpleNamespace(
            content='{"phases":[{"title":"A","model":"flash","needs_media":true}],"rationale":"r"}',
            tool_calls=None, reasoning_content=None)
        return SimpleNamespace(
            choices=[SimpleNamespace(finish_reason="stop", message=valid)],
            usage=None,
        )

    monkeypatch.setattr(agent, "_create_compatible", fake_create)

    class Wfile:
        def write(self, b):
            pass

        def flush(self):
            pass

    phases, rationale = agent._plan_auto_route(
        Wfile(), [{"role": "user", "content": "task"}], ".", zh=False)
    assert not agent._is_auto_fallback(phases)
    assert phases[0]["title"] == "A"
    assert phases[0]["needs_media"] is True
    assert calls["n"] >= 2


def test_close_open_phases_marks_completed():
    agent._set_progress("t-close-1", [
        {"title": "A", "status": "in_progress"},
        {"title": "B", "status": "pending"},
    ])
    phases = agent._close_open_phases("t-close-1")
    assert phases is not None
    assert phases[0]["status"] == "completed"
    assert agent._get_progress("t-close-1")[0]["status"] == "completed"


def test_close_open_phases_marks_blocked_on_stop():
    agent._set_progress("t-close-2", [{"title": "A", "status": "in_progress"}])
    phases = agent._close_open_phases("t-close-2", stopped=True)
    assert phases is not None
    assert phases[0]["status"] == "blocked"


def test_close_open_phases_noop_when_all_closed():
    agent._set_progress("t-close-3", [{"title": "A", "status": "completed"}])
    assert agent._close_open_phases("t-close-3") is None


def test_plan_auto_route_emits_trace(monkeypatch):
    """The planner streams a start/end trace so the UI can show expandable planning details."""
    import json as _json
    from types import SimpleNamespace

    valid = SimpleNamespace(
        content='{"phases":[{"title":"A","model":"flash"}],"rationale":"why"}',
        tool_calls=None, reasoning_content=None)

    def fake_create(client, kwargs, max_attempts=4):
        return SimpleNamespace(
            choices=[SimpleNamespace(finish_reason="stop", message=valid)], usage=None)

    monkeypatch.setattr(agent, "_create_compatible", fake_create)

    class Wfile:
        def __init__(self):
            self.buf = b""

        def write(self, b):
            self.buf += b

        def flush(self):
            pass

    wfile = Wfile()
    phases, rationale = agent._plan_auto_route(
        wfile, [{"role": "user", "content": "task"}], ".", zh=False)
    events = []
    for line in wfile.buf.decode("utf-8").splitlines():
        if line.startswith("data: "):
            try:
                events.append(_json.loads(line[6:]))
            except Exception:
                pass
    types = [e.get("type") for e in events]
    assert "plan_trace_start" in types
    assert "plan_trace_end" in types
    end = [e for e in events if e.get("type") == "plan_trace_end"][-1]
    assert end.get("rationale") == "why"
    assert phases and rationale == "why"
