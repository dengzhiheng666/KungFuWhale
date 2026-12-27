# -*- coding: utf-8 -*-
"""Video Agent follow-up prompts: Flash-generated, three per reply, cached, with safe fallback."""
from __future__ import annotations

import json

import pytest

import video_director as vd
import video_studio as vs


@pytest.fixture(autouse=True)
def _isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("KFW_VIDEO_DIR", str(tmp_path / "video"))


class _Resp:
    def __init__(self, text):
        self.choices = [type("C", (), {"message": type("M", (), {"content": text, "tool_calls": []})()})()]
        self.usage = None


def _new():
    return vs.create_project(name="", template_id="", brief={"topic": "后续提示测试", "language": "zh-CN", "duration_sec": 30}, region="cn", lang="zh")


def test_ensure_followups_generates_three_flash_prompts_and_caches(monkeypatch):
    p = _new(); pid = p["id"]
    def prep(pr):
        pr["quality_review"] = {"status": "needs_attention", "round": 2, "issues": [{"severity": "warning", "problem": "The frame at 20.00s is almost entirely blank.", "status": "open"}]}
    vs._mutate_project(pid, prep)
    turn = vs.agent_begin_turn(pid, "请帮我检查成片的质量。")
    vs.agent_finish_turn(pid, turn["run_id"], content="质量检查发现第 20 秒画面几乎空白，其余基本正常。")
    calls = []
    def fake_complete(messages, **kwargs):
        calls.append((messages, kwargs))
        return _Resp(json.dumps({"followups": ["请修复第 20 秒的空白画面并重新导出。", "请把剩余检查问题按优先级整理成修复清单。", "请检查成片还有哪些地方可以更清晰。"]}, ensure_ascii=False))
    monkeypatch.setattr(vd, "_complete_checked", fake_complete)
    out = vd.ensure_followups(pid)
    msg = [m for m in out["agent"]["sessions"][0]["messages"] if m.get("role") == "assistant"][-1]
    assert msg["meta"]["followups"] == ["请修复第 20 秒的空白画面并重新导出。", "请把剩余检查问题按优先级整理成修复清单。", "请检查成片还有哪些地方可以更清晰。"]
    assert msg["meta"]["followups_model"] == "DeepSeek Flash"
    assert len(calls) == 1
    sent = calls[0][0]
    assert "exactly three" in sent[0]["content"]
    payload = json.loads(sent[1]["content"])
    assert payload["latest_user_message"] == "请帮我检查成片的质量。"
    assert "第 20 秒画面几乎空白" in payload["assistant_reply"]
    assert payload["project_state"]["quality_review"]["open_issues"] == 1
    assert calls[0][1].get("thinking") is False and calls[0][1].get("which") == "flash"
    # Cached: a second ensure call must not invoke Flash again.
    vd.ensure_followups(pid)
    assert len(calls) == 1


def test_chat_reply_automatically_gets_three_followups(monkeypatch):
    p = _new(); pid = p["id"]
    calls = []
    def fake_complete(messages, **kwargs):
        calls.append(messages)
        if len(calls) == 1:
            return _Resp("已检查，当前方案有一条建议：先补全开场。")
        return _Resp(json.dumps({"followups": ["请补全开场并说明改动。", "请检查剩余未完成步骤并继续免费部分。", "请为成片准备发布文案。"]}, ensure_ascii=False))
    monkeypatch.setattr(vd, "_complete_checked", fake_complete)
    out = vd.chat(pid, "请检查现在缺少什么。")
    msgs = out["agent"]["sessions"][0]["messages"]
    assistant = [m for m in msgs if m.get("role") == "assistant"][-1]
    assert len(calls) == 2
    assert assistant["meta"]["followups"] == ["请补全开场并说明改动。", "请检查剩余未完成步骤并继续免费部分。", "请为成片准备发布文案。"]


def test_followups_fall_back_to_three_when_flash_fails(monkeypatch):
    p = _new(); pid = p["id"]
    turn = vs.agent_begin_turn(pid, "请继续。")
    vs.agent_finish_turn(pid, turn["run_id"], content="我会继续处理。")
    def broken(*a, **k):
        raise RuntimeError("temporary flash failure")
    monkeypatch.setattr(vd, "_complete_checked", broken)
    out = vd.ensure_followups(pid)
    msg = [m for m in out["agent"]["sessions"][0]["messages"] if m.get("role") == "assistant"][-1]
    assert len(msg["meta"]["followups"]) == 3 and all(isinstance(x, str) and x for x in msg["meta"]["followups"])
    assert msg["meta"]["followups_model"] == "DeepSeek Flash"
