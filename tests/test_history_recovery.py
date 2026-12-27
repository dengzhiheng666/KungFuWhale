# -*- coding: utf-8 -*-
"""History recovery from persisted Agent session snapshots.

Covers the data-loss path where browser history only kept a 2-message stub (empty assistant
with a cost/usage counter) while ``.sessions/<runId>.json`` held the model work, tools and
phase plan.  Also guards the server endpoint integration and the persistence-order fix that
keeps mirroring to disk when localStorage is over quota.
"""
import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

import agent
import app
import config
import history_recovery as hr
import server

ROOT = Path(__file__).resolve().parents[1]


def _raw_session(answer="final answer", *, progress=True, with_final=True, second_turn=False):
    messages = [
        {"role": "system", "content": "system prompt"},
        {"role": "user", "content": "make a video"},
        {"role": "assistant", "content": None, "reasoning_content": "I should inspect the folder first.",
         "tool_calls": [{"id": "c1", "type": "function",
                         "function": {"name": "list_files", "arguments": '{"path": ""}'}}]},
        {"role": "tool", "tool_call_id": "c1", "content": "a.txt\nb.txt"},
        {"role": "assistant", "content": None, "reasoning_content": "Now write the file.",
         "tool_calls": [{"id": "c2", "type": "function",
                         "function": {"name": "write_file", "arguments": '{"path":"out.txt","content":"hi"}'}}]},
        {"role": "tool", "tool_call_id": "c2", "content": "Wrote file: out.txt"},
    ]
    if with_final:
        messages.append({"role": "assistant", "content": answer, "reasoning_content": "Done."})
    if second_turn:
        messages += [
            {"role": "user", "content": "now summarise it in one sentence"},
            {"role": "assistant", "content": None, "reasoning_content": "Summarising.",
             "tool_calls": [{"id": "c3", "type": "function",
                             "function": {"name": "read_file", "arguments": '{"path":"out.txt"}'}}]},
            {"role": "tool", "tool_call_id": "c3", "content": "hi"},
            {"role": "assistant", "content": "One sentence summary.", "reasoning_content": "Ready."},
        ]
    return {
        "run_id": "run-1",
        "folder": "/tmp/work",
        "mode": "agent",
        "started_at": 100.0,
        "updated_at": 112.5,
        "progress": ([{"title": "Inspect", "status": "completed"},
                      {"title": "Produce", "status": "in_progress", "detail": "halfway"}]
                     if progress else []),
        "messages": messages,
    }


def _stub_entry():
    return {
        "id": "s1",
        "runId": "run-1",
        "title": "make a video",
        "createdAt": 100,
        "updatedAt": 1000,
        "messages": [
            {"role": "user", "content": "make a video"},
            {"role": "assistant", "content": "", "cost": 0.42},
        ],
        "fileChanges": {},
    }


def test_recovery_restores_steps_phases_answer_and_elapsed_time():
    entry = _stub_entry()
    saved = _raw_session()
    out, changed = hr.recover_history_entry(entry, saved)

    assert changed is True
    assert entry["messages"][1]["content"] == ""  # input is not mutated
    assistant = out["messages"][1]
    assert assistant["content"] == "final answer"
    assert not assistant.get("interrupted")
    assert assistant["cost"] == 0.42  # saved metrics are kept
    assert len(assistant["steps"]) == 3  # two tool rounds + the final-answer round

    first = assistant["steps"][0]
    assert first["label"] == "Step 1"
    assert "inspect the folder" in first["reason"]
    assert first["items"][0]["kind"] == "tool"
    assert first["items"][0]["name"] == "list_files"
    assert first["items"][0]["status"] == "done"
    assert first["items"][0]["result"] == "a.txt\nb.txt"
    assert first["prompt"] is None

    second = assistant["steps"][1]
    assert second["items"][0]["name"] == "write_file"
    assert "out.txt" in second["items"][0]["text"]
    assert second["items"][0]["result"] == "Wrote file: out.txt"

    assert [p["title"] for p in assistant["phases"]] == ["Inspect", "Produce"]
    assert assistant["phases"][1]["status"] == "in_progress"
    assert assistant["elapsedMs"] == 12500
    assert out["generationMs"] == 12500
    assert out["updatedAt"] == 112500

    # Recovery is idempotent: once the entry is enriched, another read does not change it.
    again, changed_again = hr.recover_history_entry(out, saved)
    assert changed_again is False
    assert again == out


def test_recovery_marks_interrupted_when_raw_session_has_no_final_answer():
    entry = _stub_entry()
    saved = _raw_session(with_final=False)
    # Simulate an older snapshot whose final turn ended right after progress_write.
    saved["messages"].append({"role": "system", "content": "[当前计划进度]\n1. [x] Inspect"})
    out, changed = hr.recover_history_entry(entry, saved)

    assert changed is True
    assistant = out["messages"][1]
    assert assistant["content"] == ""
    assert assistant["interrupted"] is True
    assert len(assistant["steps"]) == 2
    assert len(assistant["phases"]) == 2


def test_recovery_appends_turns_missing_from_browser_history():
    entry = _stub_entry()
    saved = _raw_session(second_turn=True)
    out, changed = hr.recover_history_entry(entry, saved)

    assert changed is True
    assert [m["role"] for m in out["messages"]] == ["user", "assistant", "user", "assistant"]
    assert out["messages"][2]["content"] == "now summarise it in one sentence"
    first_assistant, second_assistant = out["messages"][1], out["messages"][3]
    assert first_assistant["content"] == "final answer"
    assert second_assistant["content"] == "One sentence summary."
    assert len(first_assistant["steps"]) == 3
    assert len(second_assistant["steps"]) == 2
    # The phase plan belongs to the latest run only.
    assert not first_assistant.get("phases")
    assert len(second_assistant["phases"]) == 2
    assert second_assistant.get("interrupted") is not True


def test_recovery_preserves_richer_existing_answer_and_steps():
    entry = _stub_entry()
    existing_step = {"label": "Step 1", "reason": "saved reason", "items": [], "prompt": None}
    entry["messages"][1] = {
        "role": "assistant", "content": "a much longer saved answer from the browser",
        "steps": [existing_step], "phases": [{"title": "Saved plan", "status": "completed"}],
        "elapsedMs": 5, "updatedAt": 1000,
    }
    saved = _raw_session(answer="short")
    out, changed = hr.recover_history_entry(entry, saved)

    assistant = out["messages"][1]
    assert assistant["content"] == "a much longer saved answer from the browser"
    assert assistant["steps"] == [existing_step]
    assert assistant["phases"] == [{"title": "Saved plan", "status": "completed"}]
    assert assistant["elapsedMs"] == 5
    assert changed is False
    assert out == entry


def test_recovery_ignores_unrelated_session():
    entry = _stub_entry()
    saved = _raw_session()
    saved["messages"][1]["content"] = "a completely different prompt"
    out, changed = hr.recover_history_entry(entry, saved)
    assert changed is False
    assert out == entry


def test_agent_persists_final_answer_in_session_snapshot(tmp_path, monkeypatch):
    """The raw Agent snapshot must include the final assistant answer for recovery."""
    monkeypatch.setattr(agent.session, "SESSION_ROOT", tmp_path / "sessions")
    delta = SimpleNamespace(content="Here is the final result.", reasoning_content="Checking the answer.",
                            reasoning=None, tool_calls=None)
    chunk = SimpleNamespace(choices=[SimpleNamespace(delta=delta, finish_reason=None)], usage=None)
    stop = SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(
        content=None, reasoning_content=None, reasoning=None, tool_calls=None), finish_reason="stop")],
        usage=None)

    class FakeCompletions:
        def create(self, **kwargs):
            return iter([chunk, stop])

    client = SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions()))
    events = []
    monkeypatch.setattr(app, "sse", lambda wfile, obj: events.append(obj))
    app.Handler._run_agent(
        None, SimpleNamespace(write=lambda *a: None, flush=lambda: None), client,
        dict(config.BACKENDS["deepseek"]), [{"role": "user", "content": "say hi"}],
        1000, 0.7, 0.8, str(tmp_path), enable_thinking=True, mode="agent",
        run_id="history-final-answer-test",
    )
    saved = json.loads((tmp_path / "sessions" / "history-final-answer-test.json").read_text(encoding="utf-8"))
    assert saved["messages"][-1]["role"] == "assistant"
    assert saved["messages"][-1]["content"] == "Here is the final result."
    assert any(e.get("type") == "done" for e in events)

    entry = {"runId": "history-final-answer-test", "updatedAt": 1,
             "messages": [{"role": "user", "content": "say hi"}, {"role": "assistant", "content": ""}]}
    recovered, changed = hr.recover_history_entry(entry, saved)
    assert changed is True
    assert recovered["messages"][1]["content"] == "Here is the final result."
    assert not recovered["messages"][1].get("interrupted")


def test_chat_history_endpoint_enriches_stub_from_session(monkeypatch, tmp_path):
    history = {"current": "s1", "list": [_stub_entry()], "saved_at": "2026-12-21T00:00:00+00:00"}
    history_file = tmp_path / "chat-history.json"
    history_file.write_text(json.dumps(history, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(server, "CHAT_HISTORY_FILE", history_file)
    monkeypatch.setattr(server, "_load_session", lambda run_id: _raw_session() if run_id == "run-1" else None)

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/api/chat-history" % httpd.server_address[1], timeout=10) as response:
            data = json.loads(response.read().decode("utf-8"))
        assistant = data["history"]["list"][0]["messages"][1]
        assert assistant["content"] == "final answer"
        assert len(assistant["steps"]) == 3
        assert len(assistant["phases"]) == 2
        assert data["history"]["list"][0]["updatedAt"] == 112500
        # Reading the endpoint never rewrites the backing file (the client mirrors the merge).
        assert json.loads(history_file.read_text(encoding="utf-8"))["list"][0]["messages"][1]["content"] == ""
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_frontend_history_mirror_is_independent_of_localstorage_quota():
    index = (ROOT / "index.html").read_text(encoding="utf-8")
    start = index.index("  function persistSessions() {")
    end = index.index("  function normalizeSessionRecord(s) {", start)
    body = index[start:end]
    # The mirror must be scheduled before and outside the localStorage try block; a quota
    # error used to skip scheduleHistoryBackup entirely and freeze history at an old stub.
    assert body.index("scheduleHistoryBackup(payload);") < body.index("localStorage.setItem(SESSIONS_KEY")
    assert "function liveAssistantSnapshot(st)" in index
    assert "serializeStepsForHistory(st.steps)" in index
    assert "msg.streaming = true;" in index
    # Restoring a server-enriched copy must not depend on a succeeding localStorage write.
    restore_start = index.index("  async function restoreHistory() {")
    restore = index[restore_start:index.index("  // ---------- Session history management dialog ----------", restore_start)]
    assert "applySessionsData({ current: current, list: merged });" in restore
    assert "localStorage.setItem(SESSIONS_KEY, JSON.stringify({ current: current, list: merged }));" in restore
    skip_assets = index.index("  function serializeStepsForHistory(steps) {")
    serializer = index[skip_assets:index.index("  function beginStep(", skip_assets)]
    assert "let promptBudget" in serializer
    assert "out[i].prompt = null;" in serializer


def test_frontend_collects_process_state_for_background_streams():
    index = (ROOT / "index.html").read_text(encoding="utf-8")
    start = index.index('      } else if (data.type === "step_start") {')
    end = index.index('      } else if (data.type === "step_prompt") {', start)
    block = index[start:end]
    # State goes before the visibility check; DOM updates remain inside it.
    assert block.index("st.stepCount = data.index") < block.index("if (sid === currentSessionId)")
    assert "beginStep(st," in block[:block.index("if (sid === currentSessionId)")]
    start = index.index('      } else if (data.type === "progress") {')
    end = index.index('      } else if (data.type === "reasoning") {', start)
    block = index[start:end]
    # The rewrite must be reconciled in state before the visibility-gated DOM refresh.
    assert block.index("applyProgressUpdate(st, data.phases)") < block.index("if (sid === currentSessionId)")
