# -*- coding: utf-8 -*-
"""Tests for the professional Video Agent sessions, prompt rewind/restore, monitor metadata and Trash."""
from __future__ import annotations

import copy
import json
from types import SimpleNamespace

import pytest

import video_director as vd
import video_minimax as mm
import video_studio as vs


@pytest.fixture(autouse=True)
def _isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("KFW_VIDEO_DIR", str(tmp_path / "video"))
    monkeypatch.setenv("MINIMAX_API_KEY_CN", "test-cn-key")
    monkeypatch.setenv("MINIMAX_API_KEY_US", "test-us-key")
    for region in ("cn", "us"):
        for kind in ("api", "admin"):
            mm.set_credential(region, kind, use_env=True)
    yield
    for region in ("cn", "us"):
        for kind in ("api", "admin"):
            mm.set_credential(region, kind, use_env=True)


def _usage(prompt=100, completion=20, reasoning=5):
    return SimpleNamespace(prompt_tokens=prompt, completion_tokens=completion, total_tokens=prompt + completion,
                           completion_tokens_details=SimpleNamespace(reasoning_tokens=reasoning))


def _resp(content="", tool_calls=None, usage=None):
    msg = SimpleNamespace(content=content, tool_calls=tool_calls)
    return SimpleNamespace(choices=[SimpleNamespace(message=msg, finish_reason="stop")], usage=usage or _usage())


def _call(call_id, name, args):
    return SimpleNamespace(id=call_id, function=SimpleNamespace(name=name, arguments=json.dumps(args, ensure_ascii=False)))


class Scripted:
    def __init__(self, script):
        self.script = list(script)
        self.calls = []

    def __call__(self, messages, **kwargs):
        self.calls.append((copy.deepcopy(messages), copy.deepcopy(kwargs)))
        if not self.script:
            raise AssertionError("unexpected extra model call")
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def test_agent_chat_records_session_run_steps_usage_and_monitor_data(monkeypatch):
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh"); pid = p["id"]
    fake = Scripted([
        _resp(tool_calls=[_call("c1", "get_project_state", {})], usage=_usage(110, 20, 7)),
        _resp(content="I reviewed the storyboard and everything is ready for your review.", usage=_usage(130, 30, 9)),
        _resp(content=json.dumps({"followups": ["检查当前成片。", "继续完成免费的步骤。", "准备发布简介。"]}, ensure_ascii=False)),
    ])
    monkeypatch.setattr(vd, "_complete_checked", fake)
    after = vd.chat(pid, "Review this project and tell me the next step.")
    session = after["agent"]["sessions"][0]
    assert len(after["agent"]["sessions"]) == 1 and after["agent"]["active_session_id"] == session["id"]
    assert session["title"].startswith("Review this project")
    assert [m["role"] for m in session["messages"]] == ["assistant", "user", "assistant"]
    assert session["messages"][0]["meta"]["kind"] == "welcome"
    assert after["chat"] == session["messages"]  # legacy alias kept in sync
    assert len(session["runs"]) == 1
    run = session["runs"][0]
    assert run["status"] == "completed" and run["trigger"] == "chat" and run["duration_ms"] >= 0
    assert [s["type"] for s in run["steps"]] == ["model", "tool", "model"]
    assert run["steps"][1]["name"] == "get_project_state" and run["steps"][1]["status"] == "completed"
    assert run["steps"][1]["summary"].startswith("Read project state")
    assert run["usage"] == {"prompt_tokens": 240, "completion_tokens": 50, "total_tokens": 290, "reasoning_tokens": 16}
    assert session["messages"][2]["meta"]["run_id"] == run["id"]
    assert session["messages"][1]["meta"]["run_id"] == run["id"] and run["user_message_id"] == session["messages"][1]["id"]
    assert run["state_before"]["plan"]["title"] == p["plan"]["title"]
    assert len(fake.calls) == 3 and fake.calls[0][1].get("thinking") is True
    assert fake.calls[2][1].get("thinking") is False and fake.calls[2][1].get("which") == "flash"
    # Session summary count is exposed to the project library.
    summary = next(x for x in vs.list_projects() if x["id"] == pid)
    assert summary["session_count"] == 1


def test_agent_session_management_new_select_rename_delete(monkeypatch):
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh"); pid = p["id"]
    monkeypatch.setattr(vd, "_complete_checked", Scripted([_resp(content="First reply")]))
    a = vd.chat(pid, "First chat prompt")
    first = a["agent"]["active_session_id"]
    b = vs.agent_new_session(pid, "Second theme")
    assert len(b["agent"]["sessions"]) == 2 and b["agent"]["active_session_id"] != first
    second = b["agent"]["active_session_id"]
    assert next(s for s in b["agent"]["sessions"] if s["id"] == second)["title"] == "Second theme"
    # Creating a new session again reuses an untouched active blank session.
    c = vs.agent_new_session(pid)
    assert len(c["agent"]["sessions"]) == 2
    d = vs.agent_rename_session(pid, second, "Renamed session")
    assert next(s for s in d["agent"]["sessions"] if s["id"] == second)["title"] == "Renamed session"
    e = vs.agent_select_session(pid, first)
    assert e["agent"]["active_session_id"] == first
    contents = [m["content"] for m in e["chat"]]
    assert contents[-2:] == ["First chat prompt", "First reply"]
    f = vs.agent_delete_session(pid, first)
    assert [s["id"] for s in f["agent"]["sessions"]] == [second]
    assert f["agent"]["active_session_id"] == second
    g = vs.agent_delete_session(pid, second)
    assert len(g["agent"]["sessions"]) == 1 and g["agent"]["sessions"][0]["id"] != second
    assert g["agent"]["sessions"][0]["messages"] == []


def test_prompt_rewind_auto_undo_keeps_restore_point_and_can_restore(monkeypatch):
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh"); pid = p["id"]
    original_title = p["plan"]["title"]
    plan_a = copy.deepcopy(p["plan"]); plan_a["title"] = "Plan A"
    followup_reply = lambda: _resp(content=json.dumps({"followups": ["继续检查。", "说明下一步。", "帮我优化。"]}, ensure_ascii=False))
    fake = Scripted([
        _resp(tool_calls=[_call("c1", "update_plan_draft", {"plan": plan_a, "reason": "name plan A"})]),
        _resp(content="Plan A is ready."), followup_reply(),
        _resp(tool_calls=[_call("c2", "propose_edit", {"title": "Add title B", "operations": [
            {"op": "add_title", "start": 1, "duration": 2, "text": "B"}]})]),
        _resp(content="I proposed a title card for approval."), followup_reply(),
        _resp(content="Edited prompt answer."), followup_reply(),
    ])
    monkeypatch.setattr(vd, "_complete_checked", fake)
    one = vd.chat(pid, "Call this Plan A")
    # High-threshold gate: the Agent only creates a pending plan-revision card; nothing is saved yet.
    assert one["plan"]["title"] == original_title
    revisions = [x for x in one["proposals"] if x.get("kind") == "plan_revision" and x.get("status") == "pending"]
    assert len(revisions) == 1
    one = vs.approve_proposal(pid, revisions[0]["id"])  # user approves the revision card -> DRAFT plan only
    assert one["plan"]["title"] == "Plan A" and one["plan_status"] == "draft"
    two = vd.chat(pid, "Add a title card")
    assert two["plan"]["title"] == "Plan A"
    pending = [x for x in two["proposals"] if x["status"] == "pending"]
    assert len(pending) == 1 and pending[0]["kind"] == "edit"
    sess = two["agent"]["sessions"][0]
    assert len(sess["messages"]) == 5 and len(sess["runs"]) == 2
    assert sess["messages"][0]["meta"]["kind"] == "welcome"
    first_prompt = sess["messages"][1]
    before_count = len(fake.calls)
    rewound = vd.rewind_and_rerun(pid, first_prompt["id"], "Call this a simpler plan", [])
    assert len(fake.calls) == before_count + 2  # one edited prompt reply + one follow-up generation call
    assert rewound["plan"]["title"] == original_title
    new_sess = rewound["agent"]["sessions"][0]
    assert [m["content"] for m in new_sess["messages"]][-2:] == ["Call this a simpler plan", "Edited prompt answer."]
    assert len(new_sess["runs"]) == 1 and new_sess["runs"][0]["trigger"] == "rewind"
    assert new_sess["messages"][1]["meta"]["edited_from"] == first_prompt["id"]
    assert len(new_sess["restore_points"]) == 1
    point = new_sess["restore_points"][0]
    assert point["prompt_preview"] == "Call this Plan A" and point["edited_prompt_preview"] == "Call this a simpler plan"
    assert point["snapshot"]["plan"]["title"] == "Plan A"
    assert [m["role"] for m in point["messages"]] == ["assistant", "user", "assistant", "user", "assistant"]
    assert len(point["runs"]) == 2
    assert next(x for x in rewound["proposals"] if x["id"] == pending[0]["id"])["status"] == "stale"
    assert any(v["label"] == "Rewind before prompt" for v in rewound["versions"])
    # Restoring the saved branch brings back Plan A + the four old turns, and saves the branch we leave.
    restored = vs.agent_restore_point(pid, new_sess["id"], point["id"])
    r_sess = restored["agent"]["sessions"][0]
    assert restored["plan"]["title"] == "Plan A"
    assert [m["role"] for m in r_sess["messages"]] == ["assistant", "user", "assistant", "user", "assistant", "assistant"]
    assert r_sess["messages"][-1]["meta"]["kind"] == "branch_restored"
    assert len(r_sess["restore_points"]) == 2
    assert any(r["label"] == "Branch before restore" for r in r_sess["restore_points"])
    assert len(r_sess["runs"]) == 2 and len(fake.calls) == before_count + 2
    assert any(v["label"] == "Restored agent branch" for v in restored["versions"])


def test_rewind_rejects_legacy_prompt_without_snapshot_and_waits_for_running_jobs(monkeypatch):
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh"); pid = p["id"]
    raw_path = vs._project_file(pid)
    raw = json.loads(raw_path.read_text(encoding="utf-8"))
    raw.pop("agent", None)
    raw["chat"] = [{"id": "legacy_u1", "role": "user", "content": "Old prompt", "created_at": vs._now(), "meta": {}},
                   {"id": "legacy_a1", "role": "assistant", "content": "Old reply", "created_at": vs._now(), "meta": {}}]
    raw_path.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
    migrated = vs.get_project(pid)
    assert len(migrated["agent"]["sessions"]) == 1 and len(migrated["chat"]) == 2
    assert migrated["agent"]["sessions"][0]["title"] == "Old prompt"
    with pytest.raises(vs.VideoStudioError) as e:
        vs.agent_rewind_begin(pid, "legacy_u1", "Edited")
    assert e.value.kind == "rewind_unavailable"
    # A running job blocks a rewind to avoid a later paid completion mutating the restored project.
    monkeypatch.setattr(vd, "_complete_checked", Scripted([_resp(content="ok")]))
    done = vd.chat(pid, "New editable prompt")
    msg = next(m for m in done["agent"]["sessions"][0]["messages"] if m["role"] == "user" and m["id"] != "legacy_u1")
    def mark_running(project):
        project["jobs"].append({"id": "job_running", "kind": "video", "status": "running"})
    vs._mutate_project(pid, mark_running)
    with pytest.raises(vs.VideoStudioError) as e2:
        vs.agent_rewind_begin(pid, msg["id"], "Changed")
    assert "running" in str(e2.value.message).lower()


def test_project_trash_restore_and_permanent_delete(tmp_path):
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh"); pid = p["id"]
    # Add chat history and a pending card so we verify Trash preserves everything.
    vs.agent_new_session(pid, "Keep me")
    prop = vs.create_proposal(pid, "edit", {"title": "Test edit", "operations": [{"op": "add_title", "start": 1, "duration": 2, "text": "Hi"}]})
    assert prop["status"] == "pending"
    trashed = vs.trash_project(pid)
    assert trashed["project_id"] == pid and trashed["scene_count"] == 8 and trashed["bytes"] > 0
    assert not any(x["id"] == pid for x in vs.list_projects())
    entries = vs.list_trash()
    assert len(entries) == 1 and entries[0]["trash_id"] == trashed["trash_id"] and entries[0]["name"] == p["name"]
    with pytest.raises(vs.VideoStudioError) as e:
        vs.get_project(pid)
    assert e.value.kind == "not_found"
    restored = vs.restore_trash_entry(trashed["trash_id"])
    assert restored["id"] == pid and restored["name"] == p["name"]
    assert len(restored["agent"]["sessions"]) == 2 and restored["agent"]["sessions"][0]["title"] == "Keep me"
    assert any(x["id"] == prop["id"] and x["status"] == "pending" for x in restored["proposals"])
    assert any(x["id"] == pid for x in vs.list_projects()) and vs.list_trash() == []
    # Trash again, then permanently delete only from Trash.
    t2 = vs.trash_project(pid)
    assert (vs.trash_dir() / t2["trash_id"]).is_dir()
    vs.delete_trash_entry(t2["trash_id"])
    assert not (vs.trash_dir() / t2["trash_id"]).exists() and vs.list_trash() == []
    with pytest.raises(vs.VideoStudioError):
        vs.restore_trash_entry(t2["trash_id"])


def test_trash_blocks_running_jobs_and_empty_trash_handles_entries():
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh"); pid = p["id"]
    def mark(project):
        project["jobs"].append({"id": "job_live", "kind": "video", "status": "running"})
    vs._mutate_project(pid, mark)
    with pytest.raises(vs.VideoStudioError) as e:
        vs.trash_project(pid)
    assert "running" in str(e.value.message).lower()
    assert any(x["id"] == pid for x in vs.list_projects())
    def clear(project):
        project["jobs"] = []
    vs._mutate_project(pid, clear)
    vs.trash_project(pid)
    assert vs.empty_trash() == 1 and vs.list_trash() == []
