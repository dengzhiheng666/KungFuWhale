# -*- coding: utf-8 -*-
"""Turn-41: 3 complete plan options, then ordered scene confirmation before plan approval."""
from __future__ import annotations

import copy

import pytest

import video_director as vd
import video_studio as vs


@pytest.fixture(autouse=True)
def _isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("KFW_VIDEO_DIR", str(tmp_path / "video"))


def _project():
    p = vs.create_project(name="", template_id="", brief={"topic": "三方案测试", "language": "zh-CN", "duration_sec": 40,
                                                          "prompt": "最终 Prompt：讲清一个知识点。"}, region="cn", lang="zh")
    def prep(pr):
        pr["auto_produce"] = True
        pr["plan_status"] = "draft"
        for i, s in enumerate(pr["plan"]["scenes"]):
            s["title"] = "Original scene %d" % (i + 1)
    vs._mutate_project(p["id"], prep)
    return p["id"]


def test_generate_plan_options_produces_three_complete_distinct_plans_and_pauses_production(monkeypatch):
    pid = _project(); base = vs.get_project(pid)["plan"]; calls = []
    def fake_generate(project_id, instructions="", *, which="flash", save=True):
        calls.append((project_id, instructions, which, save))
        assert save is False  # planning candidates must never save or approve anything
        plan = copy.deepcopy(base)
        n = len(calls)
        plan["title"] = ["Curiosity Quest", "Visual Journey", "Proof & Recap"][n - 1]
        plan["logline"] = "Distinct executive angle %d" % n
        plan["scenes"][0]["title"] = "Option %d opening" % n
        plan["scenes"][0]["lines"] = [{"id": "o%d_l1" % n, "cast_id": (plan.get("cast") or [{}])[0].get("id"), "text": "第 %d 个方案的旁白" % n}]
        return {"title": plan["title"], "logline": plan["logline"], "plan": plan}
    monkeypatch.setattr(vd, "generate_plan", fake_generate)
    out = vd.generate_plan_options(pid, "最终 Prompt：三分钟汉字医", which="pro", count=3)
    assert len(calls) == 3 and all(c[0] == pid and c[2] == "pro" and c[3] is False for c in calls)
    assert "PLAN OPTION 1 OF 3" in calls[0][1] and "PLAN OPTION 3 OF 3" in calls[2][1]
    assert "Story & curiosity led" in calls[0][1] and "Visual explanation led" in calls[1][1] and "Question & proof led" in calls[2][1]
    po = out["plan_options"]
    assert po["status"] == "ready" and po["selected_id"] is None and len(po["options"]) == 3
    assert [o["title"] for o in po["options"]] == ["Curiosity Quest", "Visual Journey", "Proof & Recap"]
    for i, opt in enumerate(po["options"], 1):
        assert opt["id"] == "po_" + "abc"[i - 1] and len(opt["plan"]["scenes"]) == len(base["scenes"])
        assert opt["scene_count"] == len(opt["plan"]["scenes"]) and opt["scene_count"] > 0
        assert opt["plan"]["scenes"][0]["title"] == "Option %d opening" % i
    assert out["auto_produce"] is False and out["_auto_produce_before_options"] is True
    assert out["plan"]["title"] == base["title"]  # current plan is not replaced until the user chooses
    assert out["plan_options"]["model"] == vd._model_name("pro")


def test_select_plan_option_then_confirm_scenes_in_order_before_final_approval(monkeypatch):
    pid = _project(); base = vs.get_project(pid)["plan"]
    def fake_generate(project_id, instructions="", *, which="flash", save=True):
        plan = copy.deepcopy(base); n = (instructions or "").count("PLAN OPTION")
        # distinct names by option index in instructions
        for idx, label in enumerate(("Option A", "Option B", "Option C"), 1):
            if ("PLAN OPTION %d OF 3" % idx) in instructions: plan["title"] = label; break
        plan["logline"] = "Complete plan for " + plan["title"]
        return {"title": plan["title"], "logline": plan["logline"], "plan": plan}
    monkeypatch.setattr(vd, "generate_plan", fake_generate)
    out = vd.generate_plan_options(pid, "brief", which="flash", count=3)
    chosen = out["plan_options"]["options"][1]
    selected = vs.select_plan_option(pid, chosen["id"])
    assert selected["plan"]["title"] == "Option B" and selected["plan_status"] == "draft"
    assert selected["plan_options"]["status"] == "selected" and selected["plan_options"]["selected_id"] == chosen["id"]
    sr = selected["scene_review"]; order = sr["order"]
    assert sr["status"] == "in_progress" and sr["current_index"] == 0 and len(order) == len(selected["plan"]["scenes"]) >= 2
    assert selected["auto_produce"] is False
    with pytest.raises(vs.VideoStudioError) as gate:
        vs.approve_plan(pid)
    assert "Confirm every scene" in gate.value.message
    with pytest.raises(vs.VideoStudioError):
        vs.confirm_scene_review(pid, {"scene_id": order[1]})  # cannot skip ahead
    for i, sid in enumerate(order):
        cur = vs.confirm_scene_review(pid, {"scene_id": sid, "choices": ["精简节奏"], "notes": "确认第 %d 镜" % (i + 1)})
        assert cur["scene_review"]["current_index"] == i + 1
        conf = cur["scene_review"]["confirmed"][sid]
        assert conf["notes"] == "确认第 %d 镜" % (i + 1) and conf["choices"] == ["精简节奏"]
        if i < len(order) - 1:
            assert cur["scene_review"]["status"] == "in_progress"
    assert cur["scene_review"]["status"] == "completed" and cur["plan_status"] == "draft"
    with pytest.raises(vs.VideoStudioError):
        vs.select_plan_option(pid, out["plan_options"]["options"][0]["id"])  # only once
    resumed = []
    monkeypatch.setattr(vs, "auto_advance_project", lambda project_id: resumed.append(project_id) or vs.get_project(project_id))
    done = vs.approve_plan(pid)
    assert done["plan_status"] == "approved" and done["auto_produce"] is True
    assert "_auto_produce_before_options" not in done and resumed == [pid]
