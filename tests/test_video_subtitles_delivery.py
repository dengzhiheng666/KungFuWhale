# -*- coding: utf-8 -*-
"""Tests for right-click rename, subtitle generation/styling and platform delivery."""
from __future__ import annotations

import copy
import json
import shutil
import tempfile
import wave
from pathlib import Path
from types import SimpleNamespace

import pytest

import video_delivery as vdel
import video_director as vd
import video_manim
import video_media
import video_minimax as mm
import video_studio as vs
import video_subtitles as vsub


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


def _wav(path: Path, seconds: float = 1.2, rate: int = 16000):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes(b"\x00\x00" * int(seconds * rate))


def test_rename_project_keeps_media_chats_and_versions():
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh")
    old_versions = len(p["versions"])
    renamed = vs.rename_project(p["id"], "医 · 新名字（120秒）")
    assert renamed["name"] == "医 · 新名字（120秒）" and renamed["id"] == p["id"]
    assert len(renamed["versions"]) == old_versions + 1
    assert vs.get_project(p["id"])["name"] == "医 · 新名字（120秒）"
    assert next(x for x in vs.list_projects() if x["id"] == p["id"])["name"] == "医 · 新名字（120秒）"
    with pytest.raises(vs.VideoStudioError):
        vs.rename_project("prj_missing", "Nope")


def test_script_subtitles_split_cues_use_timeline_and_are_free(monkeypatch):
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh"); pid = p["id"]
    tts_calls = []
    def fake_translate(texts, target="en"):
        tts_calls.append(list(texts))
        return ["EN: " + x for x in texts]
    monkeypatch.setattr(vd, "translate_subtitles", fake_translate)
    out = vs.subtitles_action(pid, "generate", {"source": "script", "language": "bilingual"})
    sub = out["subtitles"]
    assert sub["enabled"] is True and sub["burn_in"] is True and sub["source"] == "script"
    assert sub["cues"] and all(c["texts"].get("zh") and c["texts"].get("en", "").startswith("EN: ") for c in sub["cues"])
    assert all(0 <= c["start"] < c["end"] <= out["plan"]["duration_sec"] + 0.01 for c in sub["cues"])
    assert all(c["end"] > c["start"] for c in sub["cues"])
    assert all(len(c["texts"]["zh"]) <= vsub.MAX_ZH_CHUNK + 20 for c in sub["cues"])
    assert sub["translation_cache"] and tts_calls
    # Cached translations mean a second language switch makes no new DeepSeek call.
    before = len(tts_calls)
    out2 = vs.subtitles_action(pid, "language", {"language": "en"})
    assert out2["subtitles"]["language"] == "en"
    assert len(tts_calls) == before
    # Style, visibility and manual cue edits persist and are versioned.
    preset = vsub.presets()["boxed"]
    styled = vs.subtitles_action(pid, "style", {"style": preset})
    assert styled["subtitles"]["style"]["bg_opacity"] == 0.72
    hidden = vs.subtitles_action(pid, "toggle", {"enabled": False, "burn_in": False})
    assert hidden["subtitles"]["enabled"] is False and hidden["subtitles"]["burn_in"] is False
    cues = copy.deepcopy(styled["subtitles"]["cues"])
    cues[0]["texts"]["zh"] = "手动修改的字幕。"
    cues[0]["start"] = 0.2; cues[0]["end"] = 0.9
    edited = vs.subtitles_action(pid, "cues", {"cues": cues, "language": "bilingual"})
    assert edited["subtitles"]["cues"][0]["texts"]["zh"] == "手动修改的字幕。"
    assert abs(edited["subtitles"]["cues"][0]["start"] - 0.2) < 1e-6
    cleared = vs.subtitles_action(pid, "clear", {})
    assert cleared["subtitles"]["cues"] == [] and cleared["subtitles"]["enabled"] is False


def test_script_cues_use_voice_clip_timing_and_split_long_text():
    project = {"brief": {"language": "zh-CN"}, "plan": {"duration_sec": 9.0, "scenes": [
        {"id": "s1", "start_sec": 0, "duration_sec": 5, "lines": [{"id": "l1", "text": "先看这个字。它有两个部件，一起构成一个字，藏着古人的生活。"}]},
        {"id": "s2", "start_sec": 5, "duration_sec": 4, "lines": [{"id": "l2", "text": "从甲骨文到今天的写法。"}]},
    ]}, "timeline": {"tracks": [{"id": "voice", "type": "audio", "clips": [{"id": "c1", "asset_id": "a1", "start": 1.0, "duration": 3.2, "scene_id": "s1"}]}]}, "assets": []}
    cues = vsub.generate_script_cues(project)
    assert [c["line_id"] for c in cues[:3]] == ["l1", "l1", "l1"] or cues[0]["line_id"] == "l1"
    line1 = [c for c in cues if c["line_id"] == "l1"]
    assert line1 and abs(line1[0]["start"] - 1.06) < 0.08 and abs(line1[-1]["end"] - 4.14) < 0.08
    assert all(c["end"] > c["start"] for c in cues)
    assert len([c for c in cues if c["line_id"] == "l1"]) >= 2


def test_asr_subtitle_source_is_explicit_and_uses_existing_voice_track(monkeypatch, tmp_path):
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh"); pid = p["id"]
    wav = tmp_path / "voice.wav"; _wav(wav)
    up = vs.add_uploaded_asset(pid, kind="audio", name="voice.wav", data=wav.read_bytes(), mime="audio/wav")
    vs.edit_project(pid, [{"op": "add_clip", "track_id": "voice", "asset_id": up["asset"]["id"], "start": 0.5, "duration": 1.2}], label="voice")
    calls = []
    def fake_transcribe(path, **kwargs):
        calls.append((str(path), kwargs)); return {"plain_text": "转写文本，验证语音字幕。", "text": "转写文本，验证语音字幕。", "cost_usd": 0.0012, "duration_seconds": 1.2}
    monkeypatch.setattr(vd, "translate_subtitles", lambda texts, target="en": ["ASR: " + x for x in texts])
    monkeypatch.setattr("tools.asr_tools.transcribe_path", fake_transcribe)
    out = vs.subtitles_action(pid, "generate", {"source": "asr", "language": "en"})
    sub = out["subtitles"]
    assert calls and sub["source"] == "asr" and sub["asr_cost_usd"] == pytest.approx(0.0012)
    assert sub["cues"] and sub["cues"][0]["texts"]["zh"] == "转写文本，验证语音字幕。"
    assert sub["cues"][0]["texts"]["en"].startswith("ASR: ") and sub["cues"][0]["kind"] == "asr"


def test_sidecars_and_pillow_caption_overlay(tmp_path):
    cues = [{"id": "c1", "start": 0.0, "end": 2.0, "texts": {"zh": "先看这个字。", "en": "Look at this character."}},
            {"id": "c2", "start": 2.0, "end": 4.0, "texts": {"zh": "一起拆开它。", "en": "Let's take it apart."}}]
    srt = vsub.build_sidecar(cues, "zh", "zh", "srt")
    assert "00:00:00,000 --> 00:00:02,000" in srt and "先看这个字。" in srt and "Look at this" not in srt
    both = vsub.build_sidecar(cues, "bilingual", "zh", "vtt")
    assert both.startswith("WEBVTT") and "Look at this character." in both and "一起拆开它。" in both
    png = tmp_path / "cap.png"
    ok = vsub.render_overlay_png(cues[0], vsub.presets()["boxed"], "bilingual", "zh", 1920, 1080, png)
    assert ok and png.stat().st_size > 1000
    from PIL import Image
    im = Image.open(png); assert im.size == (1920, 1080) and im.getbbox() is not None
    # Out-of-range style values are clamped and invalid colours fall back safely.
    st = vsub.normalize_style({"font_size": 999, "bg_opacity": 9, "color": "bad", "position": "sideways"})
    assert st["font_size"] == 96 and st["bg_opacity"] == 1 and st["color"] == "#FFFFFF" and st["position"] == "bottom"


def test_vertical_variant_uses_native_manim_and_blurs_framed_footage(monkeypatch):
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh"); pid = p["id"]
    calls = []
    def fake_render(spec, out_path, **kwargs):
        calls.append((spec, Path(out_path), kwargs)); Path(out_path).write_bytes(b"fake-vertical-manim" * 100)
        return {"engine": "test"}
    def fake_run(cmd, **kwargs):
        Path(cmd[-1]).write_bytes(b"fake-padded-vertical" * 100)
        return SimpleNamespace(returncode=0, stderr="", stdout="")
    monkeypatch.setattr(video_manim, "render_scene", fake_render)
    monkeypatch.setattr(vdel.subprocess, "run", fake_run)
    project = {"format": {"width": 1920, "height": 1080, "fps": 30}, "layout": {"caption_band_pct": 20, "band_background": "#000000"}, "assets": [
        {"id": "ast_m", "kind": "video", "name": "Manim", "file": "assets/m.mp4", "width": 1920, "height": 1080, "provenance": {"source": "manim-local"}},
        {"id": "ast_h", "kind": "video", "name": "H3", "file": "assets/h.mp4", "width": 1344, "height": 768, "provenance": {"source": "minimax"}},
    ], "plan": {"scenes": [{"id": "sce_01", "title": "字形", "visual_mode": "manim", "duration_sec": 2.0, "manim": {"title": "X", "theme": "paper", "beats": [{"kind": "title", "text": "X"}]}}]},
        "timeline": {"tracks": [{"id": "video", "type": "video", "clips": [
            {"id": "c1", "asset_id": "ast_m", "scene_id": "sce_01", "start": 0, "duration": 2.0, "fit": "cover"},
            {"id": "c2", "asset_id": "ast_h", "scene_id": "sce_h", "start": 2, "duration": 2.0, "fit": "cover"}]}]}}
    out, info = vdel._vertical_variant(pid, project)
    assert out["format"]["width"] == 1080 and out["format"]["height"] == 1920 and out["format"]["fps"] == 30
    clips = out["timeline"]["tracks"][0]["clips"]
    assert clips[0]["asset_id"].startswith("ast_v_") and clips[0]["fit"] == "cover"
    va = next(a for a in out["assets"] if a["id"] == clips[0]["asset_id"])
    assert va["width"] == 1080 and va["height"] == 1536 and va["provenance"]["native_vertical"] is True
    assert clips[1]["asset_id"] == "ast_h" and clips[1]["fit"] == "blur"
    assert info["native_manim_scenes"] and info["framed_footage"]
    # Manim lays out the portrait content natively above the reserved 20% black caption band (1080×1536).
    assert len(calls) == 1 and calls[0][2]["width"] == 1080 and calls[0][2]["height"] == 1536
    out2, _ = vdel._vertical_variant(pid, project)
    assert len(calls) == 1  # cached, no repeat paid/free render


def test_platform_catalog_metadata_and_private_delivery_files():
    ids = [p["id"] for p in vdel.list_platforms()]
    assert ids == ["bilibili", "youtube", "tiktok", "youtube_shorts", "instagram_reels", "douyin", "xiaohongshu", "wechat_channels"]
    assert vdel.PLATFORMS["bilibili"]["orientation"] == "landscape" and vdel.PLATFORMS["tiktok"]["orientation"] == "vertical"
    assert all(vdel.PLATFORMS[i]["width"] == 1080 and vdel.PLATFORMS[i]["height"] == 1920 for i in ("tiktok", "douyin", "xiaohongshu", "wechat_channels"))
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh"); pid = p["id"]
    meta = vdel._metadata("tiktok", p)
    assert meta["title"] and meta["tags"] and "0:00" in meta["description"]
    # delivery_file_path only serves files listed in a saved delivery record.
    base = vs._project_dir(pid); rel = "deliveries/dlv_test/tiktok/note.txt"; target = base / rel; target.parent.mkdir(parents=True); target.write_text("ok", encoding="utf-8")
    vs._mutate_project(pid, lambda q: q.setdefault("deliveries", []).insert(0, {"id": "dlv_test_tiktok", "delivery_id": "dlv_test", "files": [{"name": "note.txt", "relpath": rel}]}))
    path, _mime = vdel.delivery_file_path(pid, "dlv_test_tiktok", "note.txt"); assert path == target.resolve()
    for bad in ("../project.json", "missing.txt"):
        with pytest.raises(vs.VideoStudioError): vdel.delivery_file_path(pid, "dlv_test_tiktok", bad)
    with pytest.raises(vs.VideoStudioError): vdel.delivery_file_path(pid, "dlv_missing", "note.txt")


def test_export_platforms_materialises_packages_and_validation(monkeypatch, tmp_path):
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh"); pid = p["id"]
    # A tiny real source clip for upload; the expensive renders are stubbed for this offline test.
    mp4 = tmp_path / "clip.mp4"; mp4.write_bytes(b"fake-source")
    up = vs.add_uploaded_asset(pid, kind="video", name="clip.mp4", data=mp4.read_bytes(), mime="video/mp4")
    vs.edit_project(pid, [{"op": "add_clip", "track_id": "video", "asset_id": up["asset"]["id"], "start": 0.0, "duration": 2.0}], label="clip")
    monkeypatch.setattr(vdel, "_vertical_variant", lambda project_id, project: ({**copy.deepcopy(project), "format": {"width": 1080, "height": 1920, "fps": 30, "audio_sample_rate": 48000, "audio_channels": 2}}, {"native_manim_scenes": [], "framed_footage": [{"scene_id": "x"}]}))
    def fake_render(project, project_dir, out_path, **kwargs):
        Path(out_path).write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"fake-render" * 100)
        w, h = project["format"]["width"], project["format"]["height"]
        return {"duration": 2.0, "width": w, "height": h, "render_seconds": 0.01}
    monkeypatch.setattr(video_media, "render_timeline", fake_render)
    def fake_tech(path):
        return {"duration": 2.0, "width": 1080 if "vertical" in str(path) else 1920, "height": 1920 if "vertical" in str(path) else 1080, "fps": 30.0, "video_codec": "h264", "audio_codec": "aac", "pix_fmt": "yuv420p", "audio_rate": 48000, "audio_layout": "stereo", "faststart": True, "bytes": 2000, "loudness": {"integrated_lufs": -14.0, "true_peak_dbtp": -1.0}}
    monkeypatch.setattr(vdel, "_tech_info", fake_tech)
    out = vdel.export_platforms(pid, ["bilibili", "tiktok"], "zh")
    assert len(out["deliveries"]) == 2
    by = {d["platform_id"]: d for d in out["deliveries"]}
    assert by["bilibili"]["orientation"] == "landscape" and by["tiktok"]["orientation"] == "vertical"
    assert by["tiktok"]["status"] == "ready" and by["tiktok"]["vertical_design"]["framed_footage"] == 1
    for d in out["deliveries"]:
        assert all(c["ok"] for c in d["checks"] if c["critical"])
        names = {f["name"] for f in d["files"]}
        assert d["mp4_name"] in names and "cover.jpg" in names and "metadata.json" in names and "validation.json" in names and "validation.md" in names
        assert any(n.startswith("captions.zh.") for n in names) is False  # no subtitle cues in this tiny project
        base = vs._project_dir(pid)
        for f in d["files"]:
            assert (base / f["relpath"]).is_file()
    # A second export adds a new group rather than overwriting the first.
    assert any(v["label"].startswith("Platform delivery") for v in out["versions"])
