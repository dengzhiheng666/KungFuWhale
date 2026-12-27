# -*- coding: utf-8 -*-
"""One-click finish orchestration: Video Agent prompt, free-only release, paid approval safety."""
from __future__ import annotations

import copy

import pytest

import video_director as vd
import video_studio as vs


@pytest.fixture(autouse=True)
def _isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("KFW_VIDEO_DIR", str(tmp_path / "video"))


def _project(auto=False):
    p = vs.create_project(name="", template_id="", brief={"topic": "一键完成测试", "language": "zh-CN", "duration_sec": 30}, region="cn", lang="zh")
    pid = p["id"]
    def prep(pr):
        pr["auto_produce"] = bool(auto)
        pr["plan_status"] = "approved"
        pr["quality_review"] = {"status": "needs_attention", "round": 2, "frames_checked": 118, "issues": [
            {"severity": "warning", "category": "visual", "problem": "The frame at 20.00s is almost entirely blank.", "evidence": "empty dark canvas", "fix": {"type": "report_only"}, "status": "open"},
            {"severity": "warning", "category": "visual", "problem": "Formula card text is dim and low contrast.", "fix": {"type": "subtitle_style"}, "status": "open"},
        ]}
        pr.setdefault("proposals", []).append({"id": "prp_paid_test", "status": "pending", "kind": "music", "title": "Paid music card", "summary": "Needs approval", "cost": {"amount": 1.25, "currency": "CNY"}, "created_at": vs._now(), "payload_hash": "x", "params": {}})
    vs._mutate_project(pid, prep)
    # A pre-existing zero-cost local edit (e.g. agent-created free card)
    vs.create_proposal(pid, "edit", {"title": "Free cleanup edit", "summary": "zero cost", "operations": [{"op": "set_track", "track_id": "video", "name": "Video"}]})
    return pid


def test_finish_pending_only_creates_pending_proposals_and_never_applies(monkeypatch):
    pid = _project(auto=False)
    calls = []
    def fake_chat(project_id, message, chips=None, **kwargs):
        calls.append(message)
        assert "生成修改建议" in message and "高修改门槛" in message
        assert "The frame at 20.00s is almost entirely blank." in message
        assert "Paid music card" in message
        assert "本轮不会自动批准" in message
        # Agent uses the plan tool: high-threshold behavior must make this a pending card, not a save.
        proposed = copy.deepcopy(vs.get_project(project_id)["plan"])
        proposed["title"] = "Agent revised title"
        res = vd._tool_result(project_id, "update_plan_draft", {"plan": proposed, "reason": "try a new title"}, [])
        assert res["ok"] and res["kind"] == "plan_revision" and res["status"] == "pending_user_approval"
        # A new free edit is also only a pending card now.
        vs.create_proposal(project_id, "edit", {"title": "Agent follow-up edit", "summary": "free", "operations": [{"op": "set_track", "track_id": "video", "name": "Video"}]})
        return vs.get_project(project_id)
    monkeypatch.setattr(vd, "chat", fake_chat)
    before = vs.get_project(pid)
    out = vd.finish_pending(pid)
    assert len(calls) == 1
    prop_by_id = {x["id"]: x for x in out["proposals"]}
    assert out["plan"]["title"] == before["plan"]["title"] and out["plan_status"] == "approved"  # no direct plan mutation
    assert all(x["status"] == "pending" for x in out["proposals"] if x["kind"] == "edit" and x.get("title") in ("Free cleanup edit", "Agent follow-up edit"))
    revisions = [x for x in out["proposals"] if x.get("kind") == "plan_revision" and x.get("status") == "pending"]
    assert len(revisions) == 1 and revisions[0]["params"]["changes"] and revisions[0]["warnings"]
    assert prop_by_id["prp_paid_test"]["status"] == "pending"  # never auto-approve a paid card
    assert len(out["versions"]) == len(before["versions"])  # nothing applied, so no new version yet
    # Even after the user approves the revision card, it only becomes a DRAFT plan; a separate plan approval is required.
    after_revision = vs.approve_proposal(pid, revisions[0]["id"])
    assert after_revision["plan"]["title"] == "Agent revised title" and after_revision["plan_status"] == "draft"
    assert next(x for x in after_revision["proposals"] if x["id"] == "prp_paid_test")["status"] == "pending"


def test_finish_pending_without_open_findings_does_not_call_agent(monkeypatch):
    pid = _project(auto=False)
    def no_plan(pr):
        pr["quality_review"] = {"status": "passed", "issues": []}
    vs._mutate_project(pid, no_plan)
    monkeypatch.setattr(vd, "chat", lambda *a, **k: (_ for _ in ()).throw(AssertionError("agent should not be called")))
    out = vd.finish_pending(pid)
    edits = [x for x in out["proposals"] if x["kind"] == "edit" and x.get("title") == "Free cleanup edit"]
    assert edits and edits[0]["status"] == "pending"  # zero-cost local work is NOT released automatically any more
    assert next(x for x in out["proposals"] if x["id"] == "prp_paid_test")["status"] == "pending"


def test_successful_content_job_marks_old_export_for_rebuild():
    p = vs.create_project(name="", template_id="", brief={"topic": "重导出测试", "language": "zh-CN", "duration_sec": 20}, region="cn", lang="zh")
    pid = p["id"]
    def seed(pr):
        pr["jobs"] = [
            {"id": "job_manim", "kind": "manim", "status": "succeeded"},
            {"id": "job_image", "kind": "image", "status": "succeeded"},
            {"id": "job_failed", "kind": "manim", "status": "failed"},
        ]
    vs._mutate_project(pid, seed)
    assert vs._mark_auto_reexport_after_job(pid, "job_manim") is True
    assert vs.get_project(pid).get("_needs_auto_reexport") is True
    # Lookbook images do not invalidate the exported film; failed jobs never do.
    vs._mutate_project(pid, lambda pr: pr.update({"_needs_auto_reexport": False}))
    assert vs._mark_auto_reexport_after_job(pid, "job_image") is False
    assert vs._mark_auto_reexport_after_job(pid, "job_failed") is False
    assert not vs.get_project(pid).get("_needs_auto_reexport")


def test_finish_pending_waits_for_running_auto_advance_or_review(monkeypatch):
    pid = _project(auto=False)
    called = []
    monkeypatch.setattr(vd, "chat", lambda *a, **k: called.append(1))
    vs._mutate_project(pid, lambda pr: pr.update({"_auto_advance_running": True}))
    vd.finish_pending(pid)
    assert not called
    pending = next(x for x in vs.get_project(pid)["proposals"] if x.get("title") == "Free cleanup edit")
    assert pending["status"] == "pending"  # busy guard returns before releasing free work
    def review_running(pr):
        pr["_auto_advance_running"] = False
        pr["quality_review"]["status"] = "running"
    vs._mutate_project(pid, review_running)
    vd.finish_pending(pid)
    assert not called


def test_explicitly_approved_final_prompt_still_releases_plan_revision_and_plan():
    """Only the prompt-consult approval path may release free work explicitly authorized by the user."""
    pid = _project(auto=False)
    before = vs.get_project(pid)
    proposed = copy.deepcopy(before["plan"]); proposed["title"] = "Prompt-approved revision"
    rev = vs.create_proposal(pid, "plan_revision", {"plan": proposed, "reason": "approved scoped partial replan"})
    out = vs.release_pending_free_work(pid)
    assert out["plan"]["title"] == "Prompt-approved revision" and out["plan_status"] == "approved"
    assert next(x for x in out["proposals"] if x["id"] == rev["id"])["status"] == "succeeded"
    assert next(x for x in out["proposals"] if x["id"] == "prp_paid_test")["status"] == "pending"  # paid still gated
