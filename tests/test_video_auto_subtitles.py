# -*- coding: utf-8 -*-
"""Mandatory auto-generated subtitles before export + planned subtitle preferences."""
from __future__ import annotations

import pytest

import video_studio as vs
import video_subtitles as vsub


@pytest.fixture(autouse=True)
def _isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("KFW_VIDEO_DIR", str(tmp_path / "video"))


def _project():
    p = vs.create_project(name="", template_id="", brief={"topic": "自动字幕测试", "language": "zh-CN", "duration_sec": 30}, region="cn", lang="zh")
    def prep(pr):
        pr["plan"]["subtitle_plan"] = {"language": "zh", "burn_in": True, "style_preset": "boxed", "notes": "原文字幕，烧录"}
    vs._mutate_project(p["id"], prep)
    return p["id"]


def test_subtitles_are_generated_enabled_and_burned_in_before_export():
    pid = _project(); p = vs.get_project(pid)
    assert p["plan"]["subtitle_plan"]["burn_in"] is True  # new plan defaults include subtitle planning
    assert not (p.get("subtitles") or {}).get("enabled")
    out = vs.ensure_subtitles_for_export(pid); sub = vsub.get_subtitles(out)
    assert sub["cues"] and sub["enabled"] is True and sub["burn_in"] is True and sub["source"] == "script"
    assert sub["auto_generated"] is True and len(sub["auto_signature"]) >= 16
    assert any("自动字幕测试" in "".join(c["texts"].values()) for c in sub["cues"])
    assert sub["language"] == "zh"
    # Staleness by script/voice change refreshes the automatically generated cues.
    old_texts = " ".join("".join(c["texts"].values()) for c in sub["cues"])
    def edit_line(pr):
        pr["plan"]["scenes"][0]["lines"][0]["text"] = "这是更新后的第一句自动字幕。"
    vs._mutate_project(pid, edit_line)
    out2 = vs.ensure_subtitles_for_export(pid); sub2 = vsub.get_subtitles(out2)
    new_texts = " ".join("".join(c["texts"].values()) for c in sub2["cues"])
    assert "这是更新后的第一句自动字幕" in new_texts and new_texts != old_texts
    assert sub2["auto_signature"] != sub["auto_signature"] and sub2["enabled"] and sub2["burn_in"]


def test_manually_edited_cues_are_preserved_on_export_while_still_enabled():
    pid = _project(); out = vs.ensure_subtitles_for_export(pid); sub = vsub.get_subtitles(out)
    cues = [dict(c) for c in sub["cues"][:2]]
    cues[0]["texts"] = {"zh": "我手动改过的字幕。"}
    cues[0]["start"] = 0.2; cues[0]["end"] = 2.8
    edited = vs.subtitles_action(pid, "cues", {"cues": cues, "language": "zh"})
    assert vsub.get_subtitles(edited)["auto_generated"] is False
    def edit_line(pr):
        pr["plan"]["scenes"][0]["lines"][0]["text"] = "脚本改动了但不应覆盖手动字幕。"
    vs._mutate_project(pid, edit_line)
    out2 = vs.ensure_subtitles_for_export(pid); sub2 = vsub.get_subtitles(out2)
    assert any(c["texts"].get("zh") == "我手动改过的字幕。" for c in sub2["cues"])
    assert sub2["enabled"] and sub2["burn_in"]


def test_plan_normalizes_subtitle_preferences_and_defaults():
    p = vs.create_project(name="", template_id="", brief={"topic": "字幕偏好", "language": "zh-CN", "duration_sec": 20}, region="cn", lang="zh")
    assert p["plan"]["subtitle_plan"]["burn_in"] is True and p["plan"]["subtitle_plan"]["style_preset"] == "clean"
    plan = dict(p["plan"]); plan["subtitle_plan"] = {"language": "bilingual", "burn_in": False, "style_preset": "not-a-preset", "notes": "双语"}
    out = vs.save_plan(p["id"], plan, "subtitle prefs")
    sp = out["plan"]["subtitle_plan"]
    assert sp["language"] == "bilingual" and sp["burn_in"] is False and sp["style_preset"] == "clean" and sp["notes"] == "双语"
    # Export still enforces visible captions for autos: a fresh ensure turns enable/burn-in on.
    out2 = vs.ensure_subtitles_for_export(p["id"]); sub = vsub.get_subtitles(out2)
    assert sub["enabled"] is True and sub["burn_in"] is True and sub["cues"]


def test_caption_generation_strips_spoken_pause_markers():
    pid = _project()
    def prep(pr):
        pr["plan"]["scenes"][0]["lines"][0]["text"] = "⏸ 先停一停：想一想再继续。"
    vs._mutate_project(pid, prep)
    out = vs.ensure_subtitles_for_export(pid); sub = vsub.get_subtitles(out)
    joined = " ".join((c.get("texts") or {}).get("zh", "") for c in sub["cues"])
    assert "先停一停" in joined and "⏸" not in joined
