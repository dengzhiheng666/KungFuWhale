# -*- coding: utf-8 -*-
"""Scene-level linked time-scale sync: video edge resize drives voice, subtitles, scene timing and ripple."""
from __future__ import annotations

import copy
import io
import subprocess
import wave
from pathlib import Path

import pytest

import video_media
import video_studio as vs


@pytest.fixture(autouse=True)
def _isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("KFW_VIDEO_DIR", str(tmp_path / "video"))


def _video(path: Path, seconds=4.0):
    subprocess.run([video_media.ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                    f"color=c=0x285f78:s=160x90:r=30:d={seconds}", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)], check=True, capture_output=True)
    return path.read_bytes()


def _wav(seconds=4.0):
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(b"\x00\x00" * int(16000 * seconds))
    return b.getvalue()


def _make_project(tmp_path):
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh"); pid = p["id"]
    p = vs.set_project_format(pid, {"width": 1920, "height": 1080, "fps": 24})
    plan = copy.deepcopy(p["plan"]); s0, s1 = copy.deepcopy(plan["scenes"][:2])
    for s in (s0, s1):
        s["duration_sec"] = 4.0; s["visual_mode"] = "generated"; s.pop("manim", None); s.pop("html", None)
        s["lines"] = [{"id": s["lines"][0]["id"], "cast_id": s["lines"][0]["cast_id"], "text": "Scene narration."}]
    plan["scenes"] = [s0, s1]; plan["duration_sec"] = 8.0; plan["unresolved_questions"] = []
    p = vs.save_plan(pid, plan, "two 4s scenes"); p = vs.approve_plan(pid)
    s0, s1 = p["plan"]["scenes"][0], p["plan"]["scenes"][1]
    va = vs.add_uploaded_asset(pid, kind="video", name="v.mp4", data=_video(tmp_path / "v.mp4", 4.0), mime="video/mp4")["asset"]["id"]
    aa = vs.add_uploaded_asset(pid, kind="audio", name="a.wav", data=_wav(4.0), mime="audio/wav")["asset"]["id"]
    p = vs.edit_project(pid, [
        {"op": "add_clip", "track_id": "video", "asset_id": va, "start": 0.0, "duration": 4.0, "scene_id": s0["id"], "name": "Scene1 video"},
        {"op": "add_clip", "track_id": "video", "asset_id": va, "start": 4.0, "duration": 4.0, "scene_id": s1["id"], "name": "Scene2 video"},
        {"op": "add_clip", "track_id": "voice", "asset_id": aa, "start": 0.0, "duration": 1.0, "scene_id": s0["id"], "name": "Voice1a"},
        {"op": "add_clip", "track_id": "voice", "asset_id": aa, "start": 1.5, "duration": 2.0, "scene_id": s0["id"], "name": "Voice1b"},
        {"op": "add_clip", "track_id": "voice", "asset_id": aa, "start": 4.0, "duration": 2.0, "scene_id": s1["id"], "name": "Voice2"},
        {"op": "add_clip", "track_id": "music", "asset_id": aa, "start": 0.0, "duration": 8.0, "name": "Music long"},
        {"op": "add_title", "start": 5.5, "duration": 1.0, "text": "Later title"},
    ], label="linked scene setup")
    def attach_subs(pr):
        pr["subtitles"] = {"enabled": True, "burn_in": True, "language": "zh", "original_language": "zh", "source": "script", "style": {"preset": "clean"},
            "cues": [
                {"id": "c1", "start": 0.5, "end": 1.5, "texts": {"zh": "一"}},
                {"id": "c2", "start": 1.5, "end": 3.5, "texts": {"zh": "二"}},
                {"id": "c3", "start": 4.2, "end": 5.2, "texts": {"zh": "三"}},
                {"id": "c4", "start": 5.5, "end": 7.5, "texts": {"zh": "四"}},
            ]}
    vs._mutate_project(pid, attach_subs)
    vs._mutate_project(pid, lambda pr: vs._create_version_in(pr, "Attach test subtitles", "test setup", "edit"))
    return vs.get_project(pid)


def test_scene_time_scale_syncs_video_voice_subtitles_and_ripple_free(tmp_path):
    p = _make_project(tmp_path); pid = p["id"]; s0 = p["plan"]["scenes"][0]
    v1 = p["timeline"]["tracks"][0]["clips"][0]  # scene1 video start0 dur4
    # Right-edge inward: 4s -> 2s at 2x.
    p = vs.edit_project(pid, [{"op": "time_scale_scene", "clip_id": v1["id"], "duration": 2.0, "speed": 2.0}], label="Scene sync 2x")
    vc1, vc2 = sorted(p["timeline"]["tracks"][0]["clips"], key=lambda c: c["start"])
    assert vc1["duration"] == 2.0 and vc1["speed"] == 2.0 and vc1["source_start"] == 0.0
    assert vc2["start"] == 2.0 and vc2["duration"] == 4.0
    voice = p["timeline"]["tracks"][2]["clips"]
    v1a = next(c for c in voice if c["name"] == "Voice1a"); v1b = next(c for c in voice if c["name"] == "Voice1b"); v2 = next(c for c in voice if c["name"] == "Voice2")
    assert v1a["start"] == 0.0 and v1a["duration"] == 0.5 and v1a["speed"] == 2.0 and v1a["source_start"] == 0.0
    assert v1b["start"] == 0.75 and v1b["duration"] == 1.0 and v1b["speed"] == 2.0
    assert v2["start"] == 2.0 and v2["duration"] == 2.0 and v2["speed"] == 1.0
    music = p["timeline"]["tracks"][3]["clips"][0]; assert music["start"] == 0.0 and music["duration"] == 8.0 and music["speed"] == 1.0
    title = p["timeline"]["tracks"][1]["clips"][0]; assert title["start"] == 3.5 and title["duration"] == 1.0
    s0n, s1n = p["plan"]["scenes"]
    assert s0n["start_sec"] == 0.0 and s0n["duration_sec"] == 2.0 and s0n["end_sec"] == 2.0
    assert s1n["start_sec"] == 2.0 and s1n["duration_sec"] == 4.0 and s1n["end_sec"] == 6.0
    assert p["plan"]["duration_sec"] == 6.0
    cues = {c["id"]: c for c in p["subtitles"]["cues"]}
    assert cues["c1"]["start"] == 0.25 and cues["c1"]["end"] == 0.75
    assert cues["c2"]["start"] == 0.75 and cues["c2"]["end"] == 1.75
    assert cues["c3"]["start"] == 2.2 and cues["c3"]["end"] == 3.2
    assert cues["c4"]["start"] == 3.5 and cues["c4"]["end"] == 5.5
    assert len(p["versions"]) > 1 and p["versions"][-1]["label"] == "Scene sync 2x"
    # Undo restores all components atomically.
    undone = vs.undo_last(pid)
    uvc = sorted(undone["timeline"]["tracks"][0]["clips"], key=lambda c: c["start"])[0]
    uvoice = undone["timeline"]["tracks"][2]["clips"]
    assert uvc["duration"] == 4.0 and uvc["speed"] == 1.0
    assert next(c for c in uvoice if c["name"] == "Voice1b")["duration"] == 2.0
    assert next(c for c in undone["subtitles"]["cues"] if c["id"] == "c2")["end"] == 3.5


def test_scene_sync_reports_unscalable_voice_without_paid_call_and_blocks_locked_track(tmp_path, monkeypatch):
    p = _make_project(tmp_path); pid = p["id"]
    v1 = p["timeline"]["tracks"][0]["clips"][0]; v1b = next(c for c in p["timeline"]["tracks"][2]["clips"] if c["name"] == "Voice1b")
    p = vs.edit_project(pid, [{"op": "set_props", "clip_id": v1b["id"], "props": {"speed": 1.25}}], label="voice already fast")
    # Free local scaling can reach 4x; the already-1.25x voice would need 5x -> leave it untouched and report paid need.
    probe = copy.deepcopy(vs.get_project(pid))
    warnings = vs._apply_ops_to_timeline(probe, [{"op": "time_scale_scene", "clip_id": v1["id"], "duration": 1.0, "speed": 4.0}])
    vv = sorted(probe["timeline"]["tracks"][0]["clips"], key=lambda c: c["start"])[0]
    vb = next(c for c in probe["timeline"]["tracks"][2]["clips"] if c["name"] == "Voice1b")
    va = next(c for c in probe["timeline"]["tracks"][2]["clips"] if c["name"] == "Voice1a")
    assert vv["duration"] == 1.0 and vv["speed"] == 4.0
    assert any("paid" in w.lower() and "voice1b" in w.lower() for w in warnings)
    assert vb["duration"] == 2.0 and vb["speed"] == 1.25  # unchanged, not silently clamped
    assert va["duration"] == 0.25 and va["speed"] == 4.0
    assert probe["subtitles"]["cues"][0]["start"] == 0.125
    # A locked Voice track aborts the whole scene sync atomically; no partial video/subtitle change is written.
    p = vs.edit_project(pid, [{"op": "set_track", "track_id": "voice", "locked": True}], label="lock voice")
    before = copy.deepcopy(vs.get_project(pid))
    with pytest.raises(vs.VideoStudioError) as err:
        vs.edit_project(pid, [{"op": "time_scale_scene", "clip_id": v1["id"], "duration": 2.0, "speed": 2.0}], label="blocked sync")
    assert err.value.kind == "conflict" and "locked" in err.value.message.lower()
    after = vs.get_project(pid)
    assert after["timeline"]["tracks"][0]["clips"][0]["duration"] == before["timeline"]["tracks"][0]["clips"][0]["duration"] == 4.0
    assert after["subtitles"]["cues"][0]["start"] == before["subtitles"]["cues"][0]["start"] == 0.5
