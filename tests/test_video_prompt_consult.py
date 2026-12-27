# -*- coding: utf-8 -*-
"""Prompt co-creation: chat-refined final prompt is shown for approval and only then implemented."""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

import video_director as vd
import video_prompt_consult as vpc
import video_studio as vs


@pytest.fixture(autouse=True)
def _isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("KFW_VIDEO_DIR", str(tmp_path / "video"))


def _resp(obj):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(obj, ensure_ascii=False), tool_calls=[]))], usage=None)


def _project():
    return vs.create_project(name="", template_id="", brief={"topic": "现有项目", "language": "zh-CN", "duration_sec": 40}, region="cn", lang="zh")


def test_new_project_dialogue_refines_prompt_then_edits_are_approved_and_executed(monkeypatch):
    c = vpc.start("new", lang="zh")
    cid = c["id"]
    assert c["status"] == "chatting" and c["messages"][0]["role"] == "assistant" and c["final_prompt"] is None
    # Approving before a final prompt exists must be rejected and must not create anything.
    with pytest.raises(vs.VideoStudioError):
        vpc.approve(cid, {"title": "x", "prompt": "not ready"})
    replies = [
        {"reply": "这个主题很好。为了把最终 Prompt 定准，先确认两件事：", "ready": False, "final_prompt": None,
         "questions": [
             {"question": "主要受众是谁？", "options": [
                 {"label": "高中生", "description": "对应高中导数与函数基础"},
                 {"label": "初中生", "description": "用直观例子和较少符号"},
                 {"label": "大众科普", "description": "重点在直觉而非公式推导"}]},
             {"question": "目标时长？", "options": [
                 {"label": "60 秒", "description": "短小精悍，适合短视频"},
                 {"label": "90 秒", "description": "多留一点推导和例题时间"}]},
         ]},
        {"reply": "已整理好最终 Prompt，请审阅并可直接修改。", "ready": True, "final_prompt": {
            "title": "导数可视化", "prompt": "给高中生讲清导数，60 秒，包含互动停顿和一个完整例题。", "scope": "full", "scope_detail": "完整新项目",
            "language": "zh-CN", "duration_sec": 75, "topic": "导数", "audience": "高中生", "style": "深色数学动画", "must_include": "互动停顿"}},
    ]
    monkeypatch.setattr(vd, "_complete_checked", lambda messages, **kw: _resp(replies.pop(0)))
    c2 = vpc.message(cid, "做导数，受众高中生，60 秒，要互动停顿和完整例题。")
    assert c2["status"] == "chatting" and c2["final_prompt"] is None and len(c2["messages"]) == 3
    qs = c2["messages"][-1]["meta"]["questions"]
    assert len(qs) == 2 and len(qs[0]["options"]) == 3 and qs[1]["question"] == "目标时长？"
    assert all(o["label"] != "其他" for q in qs for o in q["options"])
    c3 = vpc.message(cid, "素材就这样帮我整理。")
    assert c3["status"] == "ready" and c3["final_prompt"]["scope"] == "full" and c3["final_prompt"]["title"] == "导数可视化"
    opts = c3["messages"][-1]["meta"]["optimizations"]
    assert len(opts) == 3 and all(o["label"] and o["description"] and o["instruction"] for o in opts)  # fallback gives three even if the model omits them
    calls = []
    def fake_generate(pid, instructions="", which="flash"):
        calls.append((pid, instructions))
        return vs.get_project(pid)
    monkeypatch.setattr(vd, "generate_plan_options", fake_generate)
    edited_prompt = "给高中生讲清导数，75 秒，深色数学动画，包含互动停顿、一个完整例题与生活实例。"
    out, pid, project = vpc.approve(cid, {"title": "导数：变化看得见", "prompt": edited_prompt, "scope": "partial", "scope_detail": "ignored for new"})
    assert out["status"] == "approved" and out["approved_prompt"]["title"] == "导数：变化看得见"
    assert out["approved_prompt"]["scope"] == "full"  # new projects are always full
    assert out["approved_prompt"]["prompt"] == edited_prompt
    assert calls and calls[0][0] == pid and calls[0][1] == edited_prompt
    p = vs.get_project(pid)
    assert p["name"] == "导数：变化看得见" and p["brief"]["prompt"] == edited_prompt and p["auto_produce"] is True
    assert p["brief"]["duration_sec"] == 75


def test_existing_project_partial_replan_sends_approved_scoped_prompt_to_agent(monkeypatch):
    p = _project(); pid = p["id"]
    c = vpc.start("replan", pid, lang="zh")
    reply = {"reply": "请审阅局部修改 Prompt。", "ready": True, "final_prompt": {
        "title": "保留主结构，只优化后半段", "prompt": "只修改第 3、4 个镜头：精简旁白，放大公式，其余镜头、音乐与时间线保持不变。", "scope": "partial",
        "scope_detail": "仅 sce_03 与 sce_04；其他镜头、配音、音乐、时间线保持原样", "language": "zh-CN", "duration_sec": 40}}
    monkeypatch.setattr(vd, "_complete_checked", lambda messages, **kw: _resp(reply))
    out = vpc.message(c["id"], "只想改第 3、4 镜，别动其他内容。")
    assert out["status"] == "ready" and out["final_prompt"]["scope"] == "partial"
    chat_calls, release_calls = [], []
    def fake_chat(project_id, message, chips=None, **kwargs):
        chat_calls.append((project_id, message, kwargs.get("which")))
        return vs.get_project(project_id)
    def fake_release(project_id):
        release_calls.append(project_id)
        return vs.get_project(project_id)
    monkeypatch.setattr(vd, "chat", fake_chat)
    monkeypatch.setattr(vs, "release_pending_free_work", fake_release)
    done, got_pid, project = vpc.approve(c["id"], {"scope_detail": "仅 sce_03 与 sce_04；保留其他所有内容"}, model="pro")
    assert done["status"] == "approved" and got_pid == pid and done["approved_model"] == "pro"
    assert len(chat_calls) == 1 and chat_calls[0][0] == pid and chat_calls[0][2] == "pro"
    instruction = chat_calls[0][1]
    assert "仅局部修改" in instruction and "仅 sce_03 与 sce_04；保留其他所有内容" in instruction
    assert "放大公式" in instruction and "付费 MiniMax 动作只能创建" in instruction
    assert release_calls == [pid]
    saved_brief = vs.get_project(pid)["brief"]
    assert "只修改第 3、4 个镜头" in saved_brief["prompt"]  # approved final Prompt is now the project's visible final Prompt


def test_existing_project_full_replan_uses_planner_with_approved_prompt(monkeypatch):
    p = _project(); pid = p["id"]
    c = vpc.start("replan", pid, lang="zh")
    reply = {"reply": "已按全新方向整理。", "ready": True, "final_prompt": {
        "title": "全新故事", "prompt": "把整个视频重新策划成面向初学者的轻松故事，保留 40 秒，全部重新设计镜头与旁白。", "scope": "full",
        "scope_detail": "全部重新计划", "language": "zh-CN", "duration_sec": 40}}
    monkeypatch.setattr(vd, "_complete_checked", lambda messages, **kw: _resp(reply))
    assert vpc.message(c["id"], "全部重新来一遍。")["final_prompt"]["scope"] == "full"
    plan_calls = []
    monkeypatch.setattr(vd, "generate_plan_options", lambda project_id, instructions="", **kw: plan_calls.append((project_id, instructions)) or vs.get_project(project_id))
    done, got_pid, project = vpc.approve(c["id"], {"scope": "full"})
    assert done["status"] == "approved" and got_pid == pid
    assert len(plan_calls) == 1 and plan_calls[0][0] == pid and "全部重新设计镜头与旁白" in plan_calls[0][1]
    assert "全部重新设计镜头与旁白" in vs.get_project(pid)["brief"]["prompt"]


def test_prose_clarification_retries_once_into_structured_multiple_choice(monkeypatch):
    cid = vpc.start("new", lang="zh")["id"]
    replies = [
        {"reply": "1. 主要受众是谁？\n2. 你喜欢什么风格？", "ready": False, "final_prompt": None},  # old prose format: invalid now
        {"reply": "先确认两点，下面可直接选择：", "ready": False, "final_prompt": None, "questions": [
            {"question": "主要受众是谁？", "options": [{"label": "中小学生", "description": "讲解更直观"}, {"label": "普通大众", "description": "少用公式"}]},
            {"question": "喜欢的风格？", "options": [{"label": "水墨国风", "description": "水墨和纸张质感"}, {"label": "信息图动画", "description": "清晰的结构化图解"}]}]},
    ]
    calls = []
    def fake(messages, **kw):
        calls.append(messages)
        return _resp(replies.pop(0))
    monkeypatch.setattr(vd, "_complete_checked", fake)
    out = vpc.message(cid, "做一个汉字医的3分钟教育视频")
    assert len(calls) == 2  # one corrective retry, then valid multiple-choice reply
    assert "selectable multiple-choice questions" in calls[1][-1]["content"]
    last = out["messages"][-1]
    assert last["meta"]["kind"] == "consult_reply" and not last["meta"]["ready"]
    assert [q["question"] for q in last["meta"]["questions"]] == ["主要受众是谁？", "喜欢的风格？"]
    assert all(2 <= len(q["options"]) <= 4 for q in last["meta"]["questions"])


def test_clean_questions_strips_model_supplied_other_choice_and_keeps_four_options():
    raw = [{"question": "受众？", "options": [
        {"label": "学生"}, {"label": "老师"}, {"label": "家长"}, {"label": "普通观众"}, {"label": "其他", "description": "自己输入"}]}]
    qs = vpc._clean_questions(raw)
    assert [o["label"] for o in qs[0]["options"]] == ["学生", "老师", "家长", "普通观众"]  # app appends the only Other/free-input option


def test_new_project_prompt_approval_passes_selected_pro_model_to_planner(monkeypatch):
    c = vpc.start("new", lang="zh")
    reply = {"reply": "最终 Prompt 已就绪。", "ready": True, "final_prompt": {
        "title": "模型选择测试", "prompt": "为高中生做一段 40 秒的导数直观动画，包含平均变化率与切线。", "scope": "full",
        "scope_detail": "完整新项目", "language": "zh-CN", "duration_sec": 40, "topic": "导数", "audience": "高中生", "style": "纸墨矢量动画", "must_include": "完整例题"}}
    monkeypatch.setattr(vd, "_complete_checked", lambda messages, **kw: _resp(reply))
    ready = vpc.message(c["id"], "请整理最终 Prompt。")
    assert ready["status"] == "ready" and len(ready["messages"][-1]["meta"]["optimizations"]) == 3
    seen = []
    def fake_generate(pid, instructions="", which="flash"):
        seen.append((pid, instructions, which)); return vs.get_project(pid)
    monkeypatch.setattr(vd, "generate_plan_options", fake_generate)
    out, pid, project = vpc.approve(c["id"], {"scope": "full"}, model="pro")
    assert out["status"] == "approved" and out["approved_model"] == "pro"
    assert len(seen) == 1 and seen[0][2] == "pro" and seen[0][0] == pid and "导数直观动画" in seen[0][1]


def test_clean_optimizations_always_returns_exactly_three_distinct_options():
    final = {"title": "汉字医", "audience": "大众科普观众"}
    supplied = [{"label": "精简结构", "description": "压缩篇幅", "instruction": "请把 Prompt 改得更短、更紧凑，保留必含内容。"},
                {"label": "加强互动", "description": "增加参与感", "instruction": "请为 Prompt 增加一个 5 秒暂停提问的互动环节。"},
                {"label": "强化画面", "description": "补充视觉", "instruction": "请补充更具体的画面和转场描述。"},
                {"label": "额外选项", "description": "应被截断", "instruction": "不应出现"}]
    opts = vpc._clean_optimizations(supplied, final, "new")
    assert len(opts) == 3 and [o["label"] for o in opts] == ["精简结构", "加强互动", "强化画面"]
    padded = vpc._clean_optimizations([{"label": "仅一个", "description": "d", "instruction": "i"}], final, "new")
    assert len(padded) == 3 and len({o["label"] for o in padded}) == 3


def test_replan_consultation_shows_current_full_prompt_cast_context_and_section_guidance(monkeypatch):
    p = _project(); pid = p["id"]
    def seed(pr):
        pr["brief"]["prompt"] = "CURRENT FULL PROMPT: 给大众讲汉字医，3 分钟，水墨手绘，主角小岚。"
        pr["plan"]["cast"] = [{"id": "xiaolan", "name": "小岚", "role": "医学史研究生主角", "description": "28 岁女性，齐肩黑发，浅米色风衣", "voice_id": "Chinese (Mandarin)_Warm_Girl"}]
    vs._mutate_project(pid, seed)
    c = vpc.start("replan", pid, lang="zh")
    welcome = c["messages"][0]["content"]
    assert "当前完整最终 Prompt" in welcome and "受众与语气" in welcome and "人物角色" in welcome and "输入框" in welcome
    captured = []
    reply = {"reply": "已按你的分区修改整理，请审阅。", "ready": True, "final_prompt": {
        "title": "汉字医 · 更互动版", "prompt": "CURRENT FULL PROMPT 修订版：保持水墨，增加互动提问。", "scope": "partial",
        "scope_detail": "只增加互动提问，其他不变", "language": "zh-CN", "duration_sec": 180}}
    def fake(messages, **kw):
        captured.extend(messages); return _resp(reply)
    monkeypatch.setattr(vd, "_complete_checked", fake)
    out = vpc.message(c["id"], "【内容与结构】\n- 选择的方向：增加互动提问 / 思考停顿\n\n【人物角色与表演】\n- 我的补充说明：小岚保持齐肩黑发和浅米色风衣，不改角色。")
    ctx = captured[0]["content"]
    assert "CURRENT FULL PROMPT: 给大众讲汉字医" in ctx and "齐肩黑发" in ctx and "医学史研究生主角" in ctx
    assert "structured section notes" in ctx and "keep everything else unchanged" in ctx
    assert out["status"] == "ready" and "增加互动提问" in out["final_prompt"]["prompt"]
