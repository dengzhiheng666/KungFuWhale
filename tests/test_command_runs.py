# -*- coding: utf-8 -*-
"""Tests for live streaming/persistent command runs (embedded terminal windows)."""
from __future__ import annotations

import sys
import threading
from pathlib import Path
import time

import pytest

import command_runs
import common
from tools import shell_tools


@pytest.fixture(autouse=True)
def _cmd_root(tmp_path, monkeypatch):
    monkeypatch.setattr(command_runs, "RUN_ROOT", tmp_path / ".command_runs")
    events = []
    monkeypatch.setattr(common, "sse", lambda wfile, obj: events.append(obj))
    yield events
    with command_runs._ACTIVE_LOCK:
        command_runs._ACTIVE.clear()


def _cmd(script: str) -> str:
    return '"%s" "%s"' % (sys.executable, script)


def test_command_streams_live_persists_full_transcript_and_exposes_record_id(tmp_path, _cmd_root):
    events = _cmd_root
    script = tmp_path / "emit.py"
    script.write_text(
        "import sys,time\n"
        "sys.stdout.write('BEGIN_MARKER\\n'); sys.stdout.flush()\n"
        "time.sleep(0.15)\n"
        "sys.stdout.write('中文进度 line\\n'); sys.stdout.flush()\n"
        "sys.stderr.write('ERR_MARKER on stderr\\n'); sys.stderr.flush()\n"
        "sys.stdout.write('END_MARKER\\n'); sys.stdout.flush()\n",
        encoding="utf-8",
    )
    with command_runs.bind_stream(None, run_id="run-test-1"):
        result = shell_tools.execute_command_tool("run_command", {"command": _cmd(str(script))}, tmp_path, None, mode="agent")
        meta = command_runs.last_record()
    assert meta and meta["status"] == "succeeded" and meta["returncode"] == 0 and meta["tool"] == "run_command"
    assert "command_run_id: cmd_" in result and meta["id"] in result and "read_command_run" in result
    assert "BEGIN_MARKER" in result and "END_MARKER" in result
    phases = [e for e in events if e.get("type") == "command_run" and e.get("id") == meta["id"]]
    assert [e["phase"] for e in phases][0] == "start" and phases[-1]["phase"] == "end"
    assert phases[-1]["status"] == "succeeded" and phases[-1]["returncode"] == 0
    chunks = "".join(e.get("text", "") for e in phases if e["phase"] == "chunk")
    assert "BEGIN_MARKER" in chunks and "中文进度" in chunks and "ERR_MARKER" in chunks and "END_MARKER" in chunks
    # Full transcript is on disk, including stderr, and retrievable in slices via API/tool.
    full = command_runs._read_log(meta["id"])
    assert "BEGIN_MARKER" in full and "中文进度 line" in full and "ERR_MARKER" in full and "END_MARKER" in full
    api = command_runs.api_record(meta["id"], offset=0, limit=10)
    assert api["ok"] and len(api["output"]) == 10 and api["has_more"] is True and api["next_offset"] == 10
    api2 = command_runs.api_record(meta["id"], offset=api["next_offset"], limit=100000)
    assert api["output"] + api2["output"] == full and api2["has_more"] is False
    page = command_runs.tool_read_command_run({"id": meta["id"], "offset": 0, "limit": 200})
    assert "Command run cmd_" in page and "Status: succeeded" in page and "BEGIN_MARKER" in page
    search = command_runs.tool_read_command_run({"id": meta["id"], "query": "err_marker"})
    assert "ERR_MARKER on stderr" in search and "1 matching line" in search
    latest = command_runs.tool_read_command_run({})
    assert "Status: succeeded" in latest and meta["id"] in latest


def test_large_output_tool_result_still_tail_truncated_but_full_record_is_kept(tmp_path, _cmd_root):
    script = tmp_path / "big.py"
    script.write_text("import sys\nsys.stdout.write('BEGIN_MARKER\\n')\nsys.stdout.write('A' * (600 * 1024))\nsys.stdout.write('\\nEND_MARKER\\n')\n", encoding="utf-8")
    with command_runs.bind_stream(None, run_id="r-big"):
        result = shell_tools.execute_command_tool("run_command", {"command": _cmd(str(script))}, tmp_path, None, mode="agent")
        meta = command_runs.last_record()
    assert "END_MARKER" in result and "BEGIN_MARKER" not in result and "[truncated" in result
    assert len(result.encode("utf-8")) <= common.config.COMMAND_OUTPUT_MAX_BYTES + 128
    assert meta["id"] in result
    full = command_runs._read_log(meta["id"])
    assert "BEGIN_MARKER" in full and "END_MARKER" in full and len(full) > 600 * 1024
    assert meta["output_bytes"] > 600 * 1024


def test_timeout_marks_record_and_retains_partial_output(tmp_path, _cmd_root):
    script = tmp_path / "slow.py"
    script.write_text("import time,sys\nprint('BEFORE_TIMEOUT', flush=True)\ntime.sleep(15)\n", encoding="utf-8")
    t0 = time.time()
    with command_runs.bind_stream(None, run_id="r-timeout"):
        code, out = shell_tools._run_shell_command(_cmd(str(script)), tmp_path, timeout=1, tool_name="run_command")
        meta = command_runs.last_record()
    assert time.time() - t0 < 8
    assert code == -1 and "Command timed out (exceeded 1 seconds)" in out
    assert meta["status"] == "timed_out" and meta["returncode"] == -1 and meta["duration_ms"] >= 900
    assert "BEFORE_TIMEOUT" in command_runs._read_log(meta["id"])
    end_events = [e for e in _cmd_root if e.get("type") == "command_run" and e.get("phase") == "end" and e.get("id") == meta["id"]]
    assert end_events and end_events[-1]["status"] == "timed_out"


def test_manual_stop_terminates_command_and_emits_stopped(tmp_path, _cmd_root):
    events = _cmd_root
    script = tmp_path / "long.py"
    script.write_text("import time\nprint('LIVE_START', flush=True)\ntime.sleep(30)\n", encoding="utf-8")
    holder = {}

    def job():
        with command_runs.bind_stream(None, run_id="r-stop"):
            try:
                holder["result"] = shell_tools._run_shell_command(_cmd(str(script)), tmp_path, timeout=30, tool_name="run_command")
            except Exception as e:
                holder["error"] = str(e)

    t = threading.Thread(target=job); t.start()
    rid = None
    for _ in range(80):
        with command_runs._ACTIVE_LOCK:
            ids = list(command_runs._ACTIVE.keys())
        if ids:
            rid = ids[0]; break
        time.sleep(0.05)
    assert rid, "command never became active"
    # wait briefly for a live chunk so we know streaming is working
    for _ in range(40):
        if any(e.get("phase") == "chunk" and e.get("id") == rid and "LIVE_START" in (e.get("text") or "") for e in events):
            break
        time.sleep(0.05)
    assert command_runs.stop(rid) is True
    t.join(timeout=10)
    assert not t.is_alive() and "result" in holder
    code, out = holder["result"]
    assert "Command stopped by user" in out
    meta = command_runs.get_record(rid)
    assert meta["status"] == "stopped" and "LIVE_START" in command_runs._read_log(rid)
    end_events = [e for e in events if e.get("type") == "command_run" and e.get("phase") == "end" and e.get("id") == rid]
    assert end_events and end_events[-1]["status"] == "stopped"
    assert command_runs.stop(rid) is False


def test_read_command_run_agent_tool_schema_and_dispatch(tmp_path, _cmd_root):
    import agent
    names = {t["function"]["name"] for t in agent.AGENT_TOOLS}
    assert "read_command_run" in names and "read_command_run" in agent.PLAN_READ_ONLY_TOOLS
    assert "read_command_run" in agent._PLANNER_TOOL_NAMES
    defn = next(t for t in agent.AGENT_TOOLS if t["function"]["name"] == "read_command_run")
    props = defn["function"]["parameters"]["properties"]
    assert {"id", "offset", "limit", "query"} <= set(props)
    with command_runs.bind_stream(None, run_id="r-read"):
        shell_tools._run_shell_command('"%s" -c "print(\'AGENT_READ_OK\')"' % sys.executable, tmp_path, timeout=20, tool_name="run_command")
        rid = command_runs.latest_record_id()
    # Read tool is read-only and dispatched without approval dialogs.
    out = agent._agent_execute_tool("read_command_run", {"id": rid, "query": "AGENT_READ_OK"}, tmp_path)
    assert "AGENT_READ_OK" in out and "1 matching line" in out
    assert "not found" in agent._agent_execute_tool("read_command_run", {"id": "../etc"}, tmp_path)


def test_frontend_has_embedded_command_card_and_auto_collapse():
    html = (Path(__file__).resolve().parents[1] / "index.html").read_text(encoding="utf-8")
    for needle in ('function createCommandWindow', 'data.type === "command_run"', 'phase === "end"', 'item._card.open = false',
                   'card.dataset.commandRunId', 'commandRunId: i.commandRunId', 'loadCommandRunOutput'):
        assert needle in html
    assert "/api/command-run/stop" in html and "Stop command" in html


def test_external_visual_test_command_record_emits_start_full_output_and_end(tmp_path, _cmd_root):
    events = _cmd_root
    with command_runs.bind_stream(None, run_id="r-visual"):
        rid = command_runs.begin_external_command("python app.py", tmp_path, tool_name="visual_test", description="App server started by visual_test", timeout_sec=5)
        assert rid and command_runs.get_record(rid)["status"] == "running"
        command_runs.finish_external_command(rid, "SERVER_READY\n", status="succeeded", returncode=0)
        meta = command_runs.last_record()
    assert meta and meta["id"] == rid and meta["status"] == "succeeded" and meta["tool"] == "visual_test"
    evs = [e for e in events if e.get("type") == "command_run" and e.get("id") == rid]
    assert [e["phase"] for e in evs][0] == "start" and evs[-1]["phase"] == "end"
    assert "SERVER_READY" in "".join(e.get("text", "") for e in evs if e["phase"] == "chunk")
    assert command_runs._read_log(rid) == "SERVER_READY\n"
