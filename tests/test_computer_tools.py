# -*- coding: utf-8 -*-
"""Tests for native CUA tools, per-app consent, screenshot placement and Flash-only routing."""
import json
import struct
import threading
import time
import zlib
from pathlib import Path
from types import SimpleNamespace

import pytest

import agent
import app
import config
from tools import computer_tools as cua
from tools.computer_tools import CuaResult, DesktopWindow


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _write_png(path, width=400, height=250):
    """Write a valid, tiny-compressing RGB PNG with the requested dimensions."""
    raw = b"".join(b"\x00" + b"\x00\x00\x00" * width for _ in range(height))

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    data = (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9))
            + chunk(b"IEND", b""))
    path.write_bytes(data)


class DummyWFile:
    def __init__(self):
        self.data = b""

    def write(self, data):
        self.data += data

    def flush(self):
        pass


class FakeBackend:
    """In-memory desktop backend; screenshots are real PNG files on disk."""

    def __init__(self, windows, capture_dims=None, foreground=None):
        self.windows = windows
        self.capture_dims = capture_dims
        self.foreground = foreground if foreground is not None else (windows[0].id if windows else None)
        self.calls = []
        self.capture_count = 0

    def _foreground_window(self):
        for window in self.windows:
            if window.id == self.foreground:
                copy = DesktopWindow(**window.__dict__)
                copy.focused = True
                return copy
        return None

    def list_windows(self):
        copies = [DesktopWindow(**w.__dict__) for w in self.windows]
        copies.sort(key=lambda w: (not w.focused, w.app.lower(), w.title.lower()))
        return copies

    def active_window(self):
        return self._foreground_window()

    def focus(self, window):
        self.foreground = window.id
        self.calls.append(("focus", window.id))

    def capture(self, window, out_path, max_side):
        self.capture_count += 1
        width, height = self.capture_dims or (window.width, window.height)
        _write_png(out_path, width, height)
        return width, height

    def click(self, x, y, button="left", clicks=1):
        self.calls.append(("click", x, y, button, clicks))

    def move(self, x, y):
        self.calls.append(("move", x, y))

    def drag(self, x1, y1, x2, y2, button="left"):
        self.calls.append(("drag", x1, y1, x2, y2, button))

    def scroll(self, x, y, direction, amount):
        self.calls.append(("scroll", x, y, direction, amount))

    def type_text(self, text):
        self.calls.append(("type", text))

    def press_key(self, combo):
        self.calls.append(("key", combo))


def _approved_recorder(requests, status="approved"):
    def fake_approval(wfile, command, description, tool_name, kind, pending_ids=None):
        requests.append({
            "command": command, "description": description, "tool_name": tool_name,
            "kind": kind, "pending_ids": pending_ids,
        })
        return status, command
    return fake_approval


@pytest.fixture(autouse=True)
def _reset_cua_state():
    cua.reset_run("test-run")
    yield
    cua.reset_run("test-run")


def _install(monkeypatch, backend):
    monkeypatch.setattr(cua, "_BACKEND", backend)


def _no_consent(monkeypatch):
    monkeypatch.setattr(config, "COMPUTER_USE_APP_CONSENT", False)


# ---------------------------------------------------------------------------
# Backend / tool layer
# ---------------------------------------------------------------------------
def test_tool_registered_and_auto_permission():
    tool = next(t for t in agent.AGENT_TOOLS if t["function"]["name"] == "computer_use")
    props = tool["function"]["parameters"]["properties"]
    assert props["action"]["enum"] == list(cua.ACTIONS)
    assert "target" in props and "x" in props and "to_x" in props and "text" in props and "key" in props
    assert config.TOOL_PERMISSION["computer_use"] == "auto"


def test_frontend_has_cua_approval_and_gallery_hooks():
    html = (Path(__file__).resolve().parents[1] / "index.html").read_text(encoding="utf-8")
    for token in ('data.type === "cua_screenshot"', "cmd.kind.cua_app", "cua.accessTitle",
                  "cua.allow", "cua.shots", 'kind: "cua"'):
        assert token in html, "frontend is missing %r" % token


def test_tools_for_step_removes_cua_for_text_models_and_plan():
    flash_names = {t["function"]["name"] for t in
                   agent._tools_for_step(agent.AGENT_TOOLS, {"vision": True}, "agent")}
    pro_names = {t["function"]["name"] for t in
                 agent._tools_for_step(agent.AGENT_TOOLS, {"vision": False}, "agent")}
    plan_names = {t["function"]["name"] for t in
                  agent._tools_for_step(agent.AGENT_TOOLS, {"vision": True}, "plan")}
    assert "computer_use" in flash_names
    assert "computer_use" not in pro_names
    assert "computer_use" not in plan_names
    assert "read_file" in plan_names and "write_file" not in plan_names


def test_list_windows_is_read_only_and_needs_no_consent(tmp_path, monkeypatch):
    windows = [
        DesktopWindow(101, "Alpha", "alpha.exe", 1, 100, 50, 1000, 500, True),
        DesktopWindow(202, "Beta", "beta.exe", 2, 0, 0, 800, 600, False),
    ]
    fake = FakeBackend(windows)
    _install(monkeypatch, fake)
    monkeypatch.setattr(config, "COMPUTER_USE_APP_CONSENT", True)

    out = cua.tool_computer(str(tmp_path), {"action": "list_windows"}, run_id="test-run")

    assert "alpha.exe" in out and "0x65" in out and "focused" in out
    assert "beta.exe" in out
    assert fake.capture_count == 0
    assert fake.calls == []


def test_window_titles_stay_hidden_until_the_app_is_approved(tmp_path, monkeypatch):
    windows = [DesktopWindow(303, "Q4 Secret Plan — Editor", "editor.exe", 9, 0, 0, 800, 600, True)]
    fake = FakeBackend(windows)
    _install(monkeypatch, fake)
    monkeypatch.setattr(config, "COMPUTER_USE_APP_CONSENT", True)
    requests = []
    monkeypatch.setattr(cua, "_request_approval", _approved_recorder(requests))
    wfile = DummyWFile()

    before = cua.tool_computer(str(tmp_path), {"action": "list_windows"}, run_id="test-run")
    after = cua.tool_computer(str(tmp_path), {"action": "list_windows"}, run_id="test-run")
    assert "Q4 Secret Plan" not in before and "editor.exe" in before
    assert "(hidden until approved)" in before
    assert "Q4 Secret Plan" not in after  # still hidden: merely listing does not approve

    cua.tool_computer(str(tmp_path), {"action": "screenshot", "target": "editor"},
                      run_id="test-run", wfile=wfile)
    approved = cua.tool_computer(str(tmp_path), {"action": "list_windows"}, run_id="test-run")
    assert "Q4 Secret Plan" in approved
    assert len(requests) == 1


def test_screenshot_requests_per_app_consent_and_reuses_it(tmp_path, monkeypatch):
    windows = [
        DesktopWindow(101, "Alpha", "alpha.exe", 1, 100, 50, 1000, 500, True),
        DesktopWindow(202, "Beta", "beta.exe", 2, 0, 0, 800, 600, False),
    ]
    fake = FakeBackend(windows)
    _install(monkeypatch, fake)
    monkeypatch.setattr(config, "COMPUTER_USE_APP_CONSENT", True)
    requests = []
    monkeypatch.setattr(cua, "_request_approval", _approved_recorder(requests))
    wfile = DummyWFile()

    first = cua.tool_computer(str(tmp_path), {"action": "screenshot", "target": "alpha"},
                              run_id="test-run", wfile=wfile)
    second = cua.tool_computer(str(tmp_path), {"action": "screenshot", "target": "0x65"},
                               run_id="test-run", wfile=wfile)
    third = cua.tool_computer(str(tmp_path), {"action": "screenshot", "target": "beta"},
                              run_id="test-run", wfile=wfile)

    assert not first.startswith("Error:")
    assert isinstance(first, CuaResult) and len(first.images) == 1
    assert second.images and third.images
    assert len(requests) == 2  # one approval for alpha, one for beta
    assert {r["kind"] for r in requests} == {"cua_app"}
    assert "view and control" in requests[0]["description"]
    # First and second captures target alpha; third targets beta.
    assert fake.capture_count == 3
    assert Path(first.images[0]["path"]).is_file()
    assert ".kungfu" in Path(first.images[0]["path"]).parts


def test_denied_app_is_remembered_and_never_captured(tmp_path, monkeypatch):
    windows = [DesktopWindow(101, "Alpha", "alpha.exe", 1, 0, 0, 800, 600, True)]
    fake = FakeBackend(windows)
    _install(monkeypatch, fake)
    monkeypatch.setattr(config, "COMPUTER_USE_APP_CONSENT", True)
    requests = []
    monkeypatch.setattr(cua, "_request_approval", _approved_recorder(requests, status="denied"))
    wfile = DummyWFile()

    first = cua.tool_computer(str(tmp_path), {"action": "screenshot", "target": "alpha"},
                              run_id="test-run", wfile=wfile)
    second = cua.tool_computer(str(tmp_path), {"action": "screenshot", "target": "alpha"},
                               run_id="test-run", wfile=wfile)

    assert first.startswith("Error:") and "not approved" in first
    assert second.startswith("Error:") and "denied" in second
    assert len(requests) == 1
    assert fake.capture_count == 0


def test_approval_is_per_run(tmp_path, monkeypatch):
    windows = [DesktopWindow(101, "Alpha", "alpha.exe", 1, 0, 0, 800, 600, True)]
    fake = FakeBackend(windows)
    _install(monkeypatch, fake)
    monkeypatch.setattr(config, "COMPUTER_USE_APP_CONSENT", True)
    requests = []
    monkeypatch.setattr(cua, "_request_approval", _approved_recorder(requests))
    wfile = DummyWFile()

    cua.tool_computer(str(tmp_path), {"action": "screenshot", "target": "alpha"},
                      run_id="test-run", wfile=wfile)
    cua.reset_run("test-run")
    cua.tool_computer(str(tmp_path), {"action": "screenshot", "target": "alpha"},
                      run_id="test-run", wfile=wfile)
    assert len(requests) == 2


def test_real_app_approval_event_blocks_until_the_user_approves(tmp_path, monkeypatch):
    windows = [DesktopWindow(101, "Alpha", "alpha.exe", 1, 0, 0, 800, 600, True)]
    fake = FakeBackend(windows)
    _install(monkeypatch, fake)
    monkeypatch.setattr(config, "COMPUTER_USE_APP_CONSENT", True)
    events, fake_sse = _captured_sse()
    monkeypatch.setattr(app, "sse", fake_sse)
    wfile = _FakeWFile()
    pending = []
    holder = {}

    def run():
        holder["result"] = cua.tool_computer(
            str(tmp_path), {"action": "screenshot", "target": "alpha"},
            run_id="test-run", wfile=wfile, pending_ids=pending)

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    event = None
    while time.monotonic() < deadline:
        event = next((e for e in events if e.get("type") == "command_approval"), None)
        if event is not None:
            break
        time.sleep(0.02)
    try:
        assert event is not None, "computer_use must request app approval through the normal dialog event"
        assert event["kind"] == "cua_app"
        assert "alpha.exe" in event["command"] and "view and control" in event["description"]
        assert pending == [event["id"]]
        assert thread.is_alive(), "the tool must wait for the user's decision"
        assert app._resolve_approval(event["id"], "approve", None)
        thread.join(timeout=10)
    finally:
        if thread.is_alive():
            app._resolve_approval(event["id"], "deny", None)
            thread.join(timeout=5)

    assert not thread.is_alive()
    assert pending == []
    assert not holder["result"].startswith("Error:")
    assert holder["result"].images


def test_click_maps_screenshot_coordinates_to_screen_pixels(tmp_path, monkeypatch):
    windows = [DesktopWindow(101, "Alpha", "alpha.exe", 1, 100, 50, 1000, 500, True)]
    fake = FakeBackend(windows, capture_dims=(500, 250))
    _install(monkeypatch, fake)
    _no_consent(monkeypatch)

    shot = cua.tool_computer(str(tmp_path), {"action": "screenshot", "target": "101"}, run_id="test-run")
    assert not shot.startswith("Error:")
    assert shot.images[0]["width"] == 500 and shot.images[0]["height"] == 250

    result = cua.tool_computer(str(tmp_path), {
        "action": "click", "target": "101", "x": 250, "y": 125, "button": "left", "clicks": 2,
    }, run_id="test-run")
    assert not result.startswith("Error:")
    mapped = (100 + 250 * 1000 / 500, 50 + 125 * 500 / 250)
    clicks = [c for c in fake.calls if c[0] == "click"]
    assert clicks[-1] == ("click", mapped[0], mapped[1], "left", 2)
    assert result.images  # post-action screenshot is attached and stored


def test_geometry_change_refuses_stale_coordinates(tmp_path, monkeypatch):
    windows = [DesktopWindow(101, "Alpha", "alpha.exe", 1, 0, 0, 800, 600, True)]
    fake = FakeBackend(windows)
    _install(monkeypatch, fake)
    _no_consent(monkeypatch)

    cua.tool_computer(str(tmp_path), {"action": "screenshot", "target": "101"}, run_id="test-run")
    fake.windows[0].width = 900  # window resized after the screenshot

    result = cua.tool_computer(str(tmp_path), {
        "action": "click", "target": "101", "x": 10, "y": 10,
    }, run_id="test-run")

    assert result.startswith("Error:") and "geometry changed" in result
    assert result.images  # fresh screenshot is attached for the retry
    assert not [c for c in fake.calls if c[0] == "click"]


def test_fails_closed_when_the_foreground_cannot_be_verified(tmp_path, monkeypatch):
    windows = [DesktopWindow(101, "Alpha", "alpha.exe", 1, 0, 0, 800, 600, True)]

    class BlindBackend(FakeBackend):
        def active_window(self):
            return None

    fake = BlindBackend(windows)
    _install(monkeypatch, fake)
    _no_consent(monkeypatch)

    result = cua.tool_computer(str(tmp_path), {"action": "screenshot", "target": "alpha"},
                               run_id="test-run")
    assert result.startswith("Error:") and "foreground" in result.lower()
    assert fake.capture_count == 0


def test_input_requires_a_screenshot_first(tmp_path, monkeypatch):
    windows = [DesktopWindow(101, "Alpha", "alpha.exe", 1, 0, 0, 800, 600, True)]
    fake = FakeBackend(windows)
    _install(monkeypatch, fake)
    _no_consent(monkeypatch)

    result = cua.tool_computer(str(tmp_path), {
        "action": "type", "target": "alpha", "text": "hello",
    }, run_id="test-run")
    assert result.startswith("Error:") and "screenshot" in result
    assert not [c for c in fake.calls if c[0] == "type"]


def test_type_key_scroll_drag_dispatch(tmp_path, monkeypatch):
    windows = [DesktopWindow(101, "Alpha", "alpha.exe", 1, 0, 0, 800, 600, True)]
    fake = FakeBackend(windows)
    _install(monkeypatch, fake)
    _no_consent(monkeypatch)
    cua.tool_computer(str(tmp_path), {"action": "screenshot", "target": "101"}, run_id="test-run")

    cua.tool_computer(str(tmp_path), {"action": "type", "target": "101", "text": "hi"}, run_id="test-run")
    cua.tool_computer(str(tmp_path), {"action": "key", "target": "101", "key": "ctrl+s"}, run_id="test-run")
    cua.tool_computer(str(tmp_path), {"action": "scroll", "target": "101", "direction": "up",
                                       "amount": 4}, run_id="test-run")
    cua.tool_computer(str(tmp_path), {"action": "drag", "target": "101", "x": 10, "y": 20,
                                       "to_x": 100, "to_y": 200}, run_id="test-run")

    assert ("type", "hi") in fake.calls
    assert ("key", "ctrl+s") in fake.calls
    assert any(c[0] == "scroll" and c[3] == "up" and c[4] == 4 for c in fake.calls)
    assert any(c[0] == "drag" and c[1:] == (10, 20, 100, 200, "left") for c in fake.calls)


def test_cua_screenshot_event_is_emitted(tmp_path, monkeypatch):
    windows = [DesktopWindow(101, "Alpha", "alpha.exe", 1, 100, 50, 800, 600, True)]
    fake = FakeBackend(windows)
    _install(monkeypatch, fake)
    _no_consent(monkeypatch)
    events = []
    cua.tool_computer(str(tmp_path), {"action": "screenshot", "target": "101"},
                      run_id="test-run", emit=events.append)
    shots = [e for e in events if e.get("type") == "cua_screenshot"]
    assert len(shots) == 1
    assert shots[0]["kind"] == "cua"
    assert shots[0]["path"].endswith(".png")
    assert shots[0]["width"] == 800 and shots[0]["height"] == 600


def test_action_limit_stops_runaway_loops(tmp_path, monkeypatch):
    windows = [DesktopWindow(101, "Alpha", "alpha.exe", 1, 0, 0, 800, 600, True)]
    fake = FakeBackend(windows)
    _install(monkeypatch, fake)
    _no_consent(monkeypatch)
    monkeypatch.setattr(config, "COMPUTER_USE_MAX_ACTIONS", 2)

    first = cua.tool_computer(str(tmp_path), {"action": "screenshot", "target": "101"}, run_id="test-run")
    second = cua.tool_computer(str(tmp_path), {"action": "screenshot", "target": "101"}, run_id="test-run")
    third = cua.tool_computer(str(tmp_path), {"action": "screenshot", "target": "101"}, run_id="test-run")
    assert not first.startswith("Error:") and not second.startswith("Error:")
    assert third.startswith("Error:") and "limit" in third
    # list_windows stays available for recovery/design decisions.
    assert "alpha.exe" in cua.tool_computer(str(tmp_path), {"action": "list_windows"}, run_id="test-run")


def test_wait_can_return_a_fresh_screenshot(tmp_path, monkeypatch):
    windows = [DesktopWindow(101, "Alpha", "alpha.exe", 1, 0, 0, 800, 600, True)]
    fake = FakeBackend(windows)
    _install(monkeypatch, fake)
    _no_consent(monkeypatch)
    monkeypatch.setattr(config, "COMPUTER_USE_ACTION_SETTLE_MS", 0)

    result = cua.tool_computer(str(tmp_path), {
        "action": "wait", "target": "alpha", "seconds": 0,
    }, run_id="test-run")
    assert not result.startswith("Error:")
    assert result.images and fake.capture_count == 1


def test_unknown_action_is_rejected(tmp_path, monkeypatch):
    fake = FakeBackend([])
    _install(monkeypatch, fake)
    result = cua.tool_computer(str(tmp_path), {"action": "explode"}, run_id="test-run")
    assert result.startswith("Error:") and "unknown computer action" in result


# ---------------------------------------------------------------------------
# Agent-loop integration
# ---------------------------------------------------------------------------
class _FakeWFile:
    def __init__(self):
        self.chunks = []

    def write(self, data):
        self.chunks.append(data)

    def flush(self):
        pass


def _make_chunk(delta=None, finish_reason=None):
    choices = []
    if delta is not None or finish_reason is not None:
        choices = [SimpleNamespace(delta=delta, finish_reason=finish_reason)]
    return SimpleNamespace(choices=choices, usage=None)


def _tool_call_chunk(tid, name, arguments):
    delta = SimpleNamespace(
        content=None, reasoning_content=None, reasoning=None,
        tool_calls=[SimpleNamespace(
            index=0, id=tid,
            function=SimpleNamespace(name=name, arguments=arguments),
        )],
    )
    return _make_chunk(delta=delta)


def _text_stream(text):
    return [
        _make_chunk(delta=SimpleNamespace(content=text, reasoning_content=None,
                                          reasoning=None, tool_calls=None)),
        _make_chunk(finish_reason="stop"),
    ]


def _captured_sse():
    events = []

    def fake_sse(wfile, obj):
        events.append(obj)
        wfile.write(("data: " + json.dumps(obj, ensure_ascii=False) + "\n\n").encode("utf-8"))

    return events, fake_sse


def _make_client(streams, capture=None):
    class FakeCompletions:
        def create(self, **kwargs):
            if capture is not None:
                capture.append(kwargs)
            return next(streams)

    return SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions()))


def _run_agent(tmp_path, monkeypatch, streams, backend="deepseek", capture=None, messages=None):
    events, fake_sse = _captured_sse()
    monkeypatch.setattr(app, "sse", fake_sse)
    messages = messages or [{"role": "user", "content": "do the desktop task"}]
    client = _make_client(iter(streams), capture)
    app.Handler._run_agent(
        None, _FakeWFile(), client, dict(config.BACKENDS[backend]), messages,
        1000, 0.7, 0.8, str(tmp_path), enable_thinking=True,
    )
    return events, messages


def test_tool_message_content_attaches_native_image(tmp_path):
    image = tmp_path / "shot.png"
    _write_png(image, 120, 80)
    content = agent._tool_message_content("Computer screenshot", [{
        "path": str(image), "mime": "image/png",
    }])
    assert isinstance(content, list)
    assert content[0] == {"type": "text", "text": "Computer screenshot"}
    assert content[1]["type"] == "image_url"
    assert content[1]["image_url"]["url"].startswith("data:image/png;base64,")
    assert agent._tool_message_content("plain", []) == "plain"


def test_prune_keeps_newest_computer_screenshots():
    def tool_msg(text):
        return {"role": "tool", "content": [
            {"type": "text", "text": text},
            {"type": "image_url", "image_url": {"url": "data:image/png;base64,AA"}},
        ]}

    user_media = {"role": "user", "content": [
        {"type": "text", "text": "attached"},
        {"type": "image_url", "image_url": {"url": "data:image/png;base64,USER"}},
    ]}
    messages = [handle for handle in (tool_msg("one"), tool_msg("two"), tool_msg("three"))]
    messages.insert(0, user_media)
    agent._prune_computer_screenshots(messages, 2)
    assert messages[0]["content"][1]["type"] == "image_url"  # user attachment untouched
    assert messages[1]["content"][1]["type"] == "text"
    assert messages[2]["content"][1]["type"] == "image_url"
    assert messages[3]["content"][1]["type"] == "image_url"


def test_agent_loop_passes_cua_image_back_in_tool_message(tmp_path, monkeypatch):
    image = tmp_path / "shot.png"
    _write_png(image, 120, 80)
    monkeypatch.setattr(config, "COMPUTER_USE_APP_CONSENT", False)
    calls = []

    def fake_tool(root, args, **kwargs):
        calls.append((str(root), args, kwargs))
        return CuaResult("Screenshot of Alpha attached.", images=[{
            "path": str(image), "mime": "image/png", "width": 120, "height": 80,
        }])

    monkeypatch.setattr(cua, "tool_computer", fake_tool)
    streams = [
        [_tool_call_chunk("call_1", "computer_use", '{"action":"screenshot","target":"alpha"}'),
         _make_chunk(finish_reason="tool_calls")],
        _text_stream("Done looking at the screen."),
    ]
    capture = []
    events, messages = _run_agent(tmp_path, monkeypatch, streams, capture=capture)

    assert calls, "computer_use should execute on a vision-capable Flash step"
    assert "run_id" in calls[0][2] and "wfile" in calls[0][2]
    tool_messages = [m for m in messages if m.get("role") == "tool"]
    assert tool_messages
    content = tool_messages[-1]["content"]
    assert isinstance(content, list)
    assert content[0]["type"] == "text"
    assert content[1]["type"] == "image_url"
    assert "data:image/png;base64," in content[1]["image_url"]["url"]
    assert any(e.get("type") == "tool_result" and e.get("images") for e in events)
    assert any(e.get("type") == "done" for e in events)


def test_pro_never_receives_cua_tools_or_attaches_screenshots(tmp_path, monkeypatch):
    called = []
    monkeypatch.setattr(cua, "tool_computer",
                        lambda *args, **kwargs: called.append(True) or CuaResult("no"))
    streams = [
        [_tool_call_chunk("call_1", "computer_use", '{"action":"screenshot","target":"alpha"}'),
         _make_chunk(finish_reason="tool_calls")],
        _text_stream("I cannot operate the desktop with this model."),
    ]
    capture = []
    events, messages = _run_agent(
        tmp_path, monkeypatch, streams, backend="deepseek-v4-pro", capture=capture)

    offered = {t["function"]["name"] for t in capture[0]["tools"]}
    assert "computer_use" not in offered
    assert called == []
    tool_messages = [m for m in messages if m.get("role") == "tool"]
    assert tool_messages and "not available" in tool_messages[-1]["content"]


def test_auto_does_not_escalate_a_cua_step_to_pro(tmp_path, monkeypatch):
    monkeypatch.setattr(cua, "tool_computer",
                        lambda *args, **kwargs: CuaResult("Error: the user denied app access"))
    events, fake_sse = _captured_sse()
    monkeypatch.setattr(app, "sse", fake_sse)
    streams = [
        [_tool_call_chunk("call_1", "computer_use", '{"action":"screenshot","target":"alpha"}'),
         _make_chunk(finish_reason="tool_calls")],
        _text_stream("The app is blocked; here is what I found."),
    ]
    clients = [_make_client(iter(streams[0:1])), _make_client(iter(streams[1:2]))]

    class FakeRouter:
        phase_index = 0

        def __init__(self):
            self.note_calls = []
            self.step = 0

        def resolve(self, messages, phases):
            client = clients[self.step]
            self.step += 1
            return dict(config.BACKENDS["deepseek"]), client, "flash"

        def note_turn(self, model, failed):
            self.note_calls.append((model, failed))

    router = FakeRouter()
    messages = [{"role": "user", "content": "open the app"}]
    client = _make_client(iter(streams[0:1]))
    agent.run_agent(
        _FakeWFile(), client, dict(config.BACKENDS["deepseek"]), messages,
        1000, 0.7, 0.8, str(tmp_path), enable_thinking=True, mode="ask",
        router=router, toolset=agent.AUTO_TOOLS,
    )

    assert router.step == 2
    assert router.note_calls == [], "a failed CUA Flash step must stay on Flash, not escalate to Pro"
    assert any(e.get("type") == "done" for e in events)
