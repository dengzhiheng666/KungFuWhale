# -*- coding: utf-8 -*-
"""Uncapped meaningful-frame review, local repair application, and review status persistence."""
from __future__ import annotations

import io
import wave
from pathlib import Path

import pytest

import video_review as vr
import video_studio as vs


@pytest.fixture(autouse=True)
def _isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("KFW_VIDEO_DIR", str(tmp_path / "video"))


def test_sample_times_are_dense_meaningful_and_not_hard_capped():
    p = {"plan": {"scenes": [{"id": "s1", "start_sec": 0, "end_sec": 60, "duration_sec": 60}, {"id": "s2", "start_sec": 60, "end_sec": 120, "duration_sec": 60}]}}
    a = vr._sample_times(p, 60)
    b = vr._sample_times(p, 120)
    assert len(a) > 40 and len(b) > len(a) * 1.7  # density grows with actual film length; no fixed max screenshot cap
    assert min(b) >= 0 and max(b) <= 120 and len(b) == len(set(b))
    assert any(20 <= t <= 25 for t in b) and any(t > 110 for t in b)
    with_cues = dict(p); with_cues["subtitles"] = {"cues": [{"id": "c1", "start": 31.0, "end": 33.0, "texts": {"zh": "测试字幕"}}]}
    c = vr._sample_times(with_cues, 120)
    assert any(abs(t - 32.0) < 0.2 for t in c)  # caption midpoints are included


def test_apply_local_repairs_updates_script_subtitles_style_and_band(tmp_path):
    p = vs.create_project(name="", template_id="", brief={"topic": "自动修复检查", "language": "zh-CN", "duration_sec": 30}, region="cn", lang="zh")
    pid = p["id"]
    line = p["plan"]["scenes"][0]["lines"][0]; lid = line["id"]; old = line["text"]
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(b"\x00\x00" * 16000)
    aid = vs.add_uploaded_asset(pid, kind="audio", name="old voice.wav", data=buf.getvalue(), mime="audio/wav")["asset"]["id"]
    def setup(pr):
        sc = pr["plan"]["scenes"][0]; ln = sc["lines"][0]; ln["audio_asset_id"] = aid
        pr["subtitles"] = {"enabled": True, "cues": [{"id": "cue1", "start": 0.2, "end": 2.5, "texts": {"zh": old, "en": "old line"}}], "style": {"font_size": 44}}
        pr["layout"] = {"caption_band_pct": 0}
        vt = next(t for t in pr["timeline"]["tracks"] if t["id"] == "voice")
        vt["clips"] = [{"id": "clp_old", "name": "old", "asset_id": aid, "start": 0, "duration": 1.0, "scene_id": sc["id"]}]
    vs._mutate_project(pid, setup)
    issues = [
        {"severity": "warning", "category": "script", "problem": "typo", "fix": {"type": "line_text", "line_id": lid, "text": "修正后的台词。"}},
        {"severity": "warning", "category": "subtitle", "problem": "subtitle typo", "fix": {"type": "subtitle_text", "cue_id": "cue1", "language": "zh", "text": "修正后的字幕。"}},
        {"severity": "warning", "category": "visual", "problem": "hard to read", "fix": {"type": "subtitle_style", "patch": {"font_size": 60, "outline_width": 4}}},
        {"severity": "warning", "category": "visual", "problem": "caption collides", "fix": {"type": "caption_band", "percent": 20}},
        {"severity": "blocker", "category": "visual", "problem": "needs new footage", "fix": {"type": "report_only"}},
    ]
    fixed, log, open_count = vr._apply_repairs(pid, issues)
    p2 = vs.get_project(pid); ln2 = p2["plan"]["scenes"][0]["lines"][0]; voice = next(t for t in p2["timeline"]["tracks"] if t["id"] == "voice")
    assert fixed == 4 and open_count == 1 and len(log) == 4
    assert ln2["text"] == "修正后的台词。" and not ln2.get("audio_asset_id")  # old voice detached so free Edge TTS re-voices
    assert not voice["clips"] and p2.get("_needs_auto_reexport") is True
    cue = p2["subtitles"]["cues"][0]
    assert cue["texts"]["zh"] == "修正后的字幕。"
    assert p2["subtitles"]["style"]["font_size"] == 60 and p2["subtitles"]["style"]["outline_width"] == 4
    assert p2["layout"]["caption_band_pct"] == 20
    assert issues[0]["status"] == "fixed" and issues[4]["status"] == "open"
    assert any(v["label"] == "Quality review auto-repair" for v in p2["versions"])


def test_review_marks_passed_and_stores_screenshot_progress(monkeypatch):
    p = vs.create_project(name="", template_id="", brief={"topic": "检查状态测试", "language": "zh-CN", "duration_sec": 20}, region="cn", lang="zh")
    pid = p["id"]
    monkeypatch.setattr(vr, "_save_screenshots", lambda project, project_id, asset_id, review_id: (
        [{"at": 0.5, "scene_id": "sce_01", "file": "rv_test_0000.jpg"}, {"at": 9.5, "scene_id": "sce_02", "file": "rv_test_0001.jpg"}],
        ["data:image/jpeg;base64,AA==", "data:image/jpeg;base64,AA=="]))
    monkeypatch.setattr(vr, "_audio_timing_audit", lambda project: [])
    monkeypatch.setattr(vr, "_script_review", lambda project: {"summary": "Script is consistent.", "issues": []})
    monkeypatch.setattr(vr, "_vision_review", lambda project_id, project, asset_id, frames, data_urls: {"summary": "Frames look clean.", "issues": [], "verdict": "pass"})
    vr._run_review(pid, "ast_test_export", "rv_test_000001")
    q = vs.get_project(pid)["quality_review"]
    assert q["status"] == "passed" and q["frames_checked"] == 2 and q["frames_total"] == 2
    assert q["screenshots"][0]["file"] == "rv_test_0000.jpg" and q["issues"] == [] and q["verdict"] == "pass"
    assert q["reviewer"] == "DeepSeek Flash vision"


def test_info_only_review_findings_are_passed_with_notes(monkeypatch):
    p = vs.create_project(name="", template_id="", brief={"topic": "提示项检查测试", "language": "zh-CN", "duration_sec": 20}, region="cn", lang="zh")
    pid = p["id"]
    monkeypatch.setattr(vr, "_save_screenshots", lambda project, project_id, asset_id, review_id: (
        [{"at": 0.5, "scene_id": "sce_01", "file": "rv_info_0000.jpg"}], ["data:image/jpeg;base64,AA=="]))
    monkeypatch.setattr(vr, "_audio_timing_audit", lambda project: [])
    monkeypatch.setattr(vr, "_script_review", lambda project: {"summary": "Script is fine.", "issues": []})
    monkeypatch.setattr(vr, "_vision_review", lambda project_id, project, asset_id, frames, data_urls: {
        "summary": "All warnings fixed; only advisory transition notes remain.", "issues": [
            {"severity": "info", "category": "timing", "problem": "Scene opens with a brief fade-in before the title.", "fix": {"type": "report_only"}}], "verdict": "pass"})
    vr._run_review(pid, "ast_info_export", "rv_info_000001")
    q = vs.get_project(pid)["quality_review"]
    assert q["status"] == "passed_with_notes" and q["verdict"] == "pass_with_notes"
    assert q["issues"][0]["severity"] == "info" and q["issues"][0]["status"] == "open"


def test_audio_audit_detects_stale_overlap_and_sync_repairs_scene(monkeypatch):
    p = vs.create_project(name="", template_id="", brief={"topic": "语音对位检查", "language": "zh-CN", "duration_sec": 30}, region="cn", lang="zh")
    pid = p["id"]
    def setup(pr):
        sc = pr["plan"]["scenes"][0]; sid = sc["id"]; sc["start_sec"] = 0.0; sc["end_sec"] = 10.0; sc["duration_sec"] = 10.0
        sc["lines"] = [
            {"id": "al_1", "cast_id": "narrator", "cast_name": "旁白", "text": "第一句旁白。", "audio_asset_id": "ast_new_a"},
            {"id": "al_2", "cast_id": "narrator", "cast_name": "旁白", "text": "第二句旁白。", "audio_asset_id": "ast_new_b"},
        ]
        for other in pr["plan"]["scenes"][1:]:
            other["lines"] = []
        def asset(aid, dur, src="edge-tts"):
            return {"id": aid, "kind": "audio", "role": "voice", "name": aid + ".mp3", "duration": dur, "url": "/x", "provenance": {"kind": "speech", "source": src}}
        pr["assets"] = [a for a in pr.get("assets") or [] if a.get("kind") != "audio"] + [asset("ast_old", 10.0), asset("ast_new_a", 8.0), asset("ast_new_b", 4.0)]
        vt = next(t for t in pr["timeline"]["tracks"] if t["id"] == "voice"); vt["clips"] = [
            {"id": "clp_stale", "asset_id": "ast_old", "asset_kind": "audio", "start": 0.0, "duration": 10.0, "speed": 1.0, "volume": 1.0, "scene_id": sid, "name": "old take", "muted": False},
            {"id": "clp_misaligned", "asset_id": "ast_new_a", "asset_kind": "audio", "start": 10.0, "duration": 8.0, "speed": 1.0, "volume": 1.0, "scene_id": sid, "name": "misaligned new take", "muted": False},
        ]
    vs._mutate_project(pid, setup)
    p = vs.get_project(pid); sid = p["plan"]["scenes"][0]["id"]
    issues = vr._audio_timing_audit(p)
    text = " ".join(str(i.get("problem") or "") for i in issues if i.get("scene_id") == sid)
    assert "stale/duplicate" in text and "misaligned" in text and "No Voice clip matches line al_2" in text
    assert any((i.get("fix") or {}).get("type") == "sync_voice_timeline" for i in issues if i.get("scene_id") == sid)
    def run(pr):
        info = vs._sync_scene_voice_clips(pr, next(sc for sc in pr["plan"]["scenes"] if sc["id"] == sid))
        assert info["clips"] == 2 and info["speed"] > 1.15  # 12s of raw speech fitted into 10s with atempo
    vs._mutate_project(pid, run)
    p2 = vs.get_project(pid); vt = next(t for t in p2["timeline"]["tracks"] if t["id"] == "voice"); clips = sorted(vt["clips"], key=lambda c: c["start"])
    assert len(clips) == 2 and [c["asset_id"] for c in clips] == ["ast_new_a", "ast_new_b"] and [c["line_id"] for c in clips] == ["al_1", "al_2"]
    assert abs(clips[0]["start"]) < 0.001 and clips[1]["start"] >= clips[0]["duration"] - 0.001 and abs(clips[-1]["start"] + clips[-1]["duration"] - 10.0) < 0.08
    assert all(c.get("speed", 1.0) > 1.15 for c in clips)
    remaining = [i for i in vr._audio_timing_audit(p2) if i.get("scene_id") == sid]
    assert remaining == []
