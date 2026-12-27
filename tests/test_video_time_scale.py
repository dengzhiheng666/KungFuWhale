# -*- coding: utf-8 -*-
"""Turn 11: dragging clip edges resizes duration as fast-forward / slow-motion, not trimming."""
from __future__ import annotations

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
                    f"color=c=0x285f78:s=160x90:r=24:d={seconds}", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)], check=True, capture_output=True)
    return path.read_bytes()


def _wav(seconds=4.0):
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(b"\x00\x00" * int(16000 * seconds))
    return b.getvalue()


def _jpg():
    from PIL import Image
    b = io.BytesIO(); Image.new("RGB", (160, 90), (80, 120, 160)).save(b, format="JPEG"); return b.getvalue()


def test_scale_clip_changes_speed_and_preserves_whole_source_span(tmp_path):
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh"); pid = p["id"]
    va = vs.add_uploaded_asset(pid, kind="video", name="v.mp4", data=_video(tmp_path / "v.mp4"), mime="video/mp4")["asset"]["id"]
    aa = vs.add_uploaded_asset(pid, kind="audio", name="a.wav", data=_wav(), mime="audio/wav")["asset"]["id"]
    ia = vs.add_uploaded_asset(pid, kind="image", name="still.jpg", data=_jpg(), mime="image/jpeg")["asset"]["id"]
    p = vs.edit_project(pid, [{"op": "add_clip", "track_id": "video", "asset_id": va, "start": 2.0, "duration": 2.0},
                              {"op": "add_clip", "track_id": "voice", "asset_id": aa, "start": 0.0, "duration": 2.0},
                              {"op": "add_clip", "track_id": "video", "asset_id": ia, "start": 6.0, "duration": 2.0}], label="setup")
    vc = next(c for c in p["timeline"]["tracks"][0]["clips"] if c["asset_id"] == va)
    ac = p["timeline"]["tracks"][2]["clips"][0]
    ic = next(c for c in p["timeline"]["tracks"][0]["clips"] if c["asset_id"] == ia)
    # Right-edge drag inward: same retained source span (2s) now plays in 1s -> 2x fast-forward.
    p = vs.edit_project(pid, [{"op": "scale_clip", "clip_id": vc["id"], "duration": 1.0, "speed": 2.0},
                              {"op": "scale_clip", "clip_id": ac["id"], "duration": 4.0, "speed": 0.5}], label="speed scale")
    v2 = next(c for c in p["timeline"]["tracks"][0]["clips"] if c["id"] == vc["id"]); a2 = p["timeline"]["tracks"][2]["clips"][0]
    assert v2["source_start"] == 0.0 and v2["source_duration"] == 1.0 and v2["duration"] == 1.0 and v2["speed"] == 2.0
    assert a2["source_start"] == 0.0 and a2["duration"] == 4.0 and a2["speed"] == 0.5 and a2["source_duration"] == 4.0
    # Left-edge drag inward: right edge pinned, full content scaled into a shorter span at faster speed.
    p = vs.edit_project(pid, [{"op": "scale_clip", "clip_id": v2["id"], "start": 2.5, "duration": 0.5, "speed": 4.0}], label="left edge speed")
    v3 = next(c for c in p["timeline"]["tracks"][0]["clips"] if c["id"] == vc["id"])
    assert v3["start"] == 2.5 and v3["duration"] + v3["start"] == 3.0 and v3["speed"] == 4.0 and v3["source_start"] == 0.0
    # Left-edge drag outward: earlier start, slower speed, same end and no source trimming.
    p = vs.edit_project(pid, [{"op": "scale_clip", "clip_id": v3["id"], "start": 0.0, "duration": 3.0, "speed": 0.333}], label="slow edge")
    v4 = next(c for c in p["timeline"]["tracks"][0]["clips"] if c["id"] == vc["id"])
    assert v4["start"] == 0.0 and v4["duration"] == 3.0 and v4["speed"] == 0.333 and v4["source_start"] == 0.0 and v4["source_duration"] == 3.0
    # Speed is clamped to the supported FFmpeg range; image clips keep speed (duration resize only).
    p = vs.edit_project(pid, [{"op": "scale_clip", "clip_id": v4["id"], "duration": 3.0, "speed": 99.0},
                              {"op": "scale_clip", "clip_id": ic["id"], "duration": 4.0, "speed": 2.0}], label="clamps and static")
    v5 = next(c for c in p["timeline"]["tracks"][0]["clips"] if c["id"] == vc["id"]); i2 = next(c for c in p["timeline"]["tracks"][0]["clips"] if c["id"] == ic["id"])
    assert v5["speed"] == 4.0 and i2["duration"] == 4.0 and i2["speed"] == 1.0
    # Frozen video and title clips are duration-only too.
    p = vs.edit_project(pid, [{"op": "freeze_frame", "clip_id": v4["id"], "at": 0.5},
                              {"op": "scale_clip", "clip_id": v4["id"], "duration": 5.0, "speed": 0.5},
                              {"op": "add_title", "start": 1.0, "duration": 1.0, "text": "x"}], label="freeze & title")
    v6 = next(c for c in p["timeline"]["tracks"][0]["clips"] if c["id"] == vc["id"])
    title = next(c for c in p["timeline"]["tracks"][1]["clips"] if c.get("text") == "x")
    p = vs.edit_project(pid, [{"op": "scale_clip", "clip_id": v6["id"], "duration": 5.0, "speed": 0.5},
                              {"op": "scale_clip", "clip_id": title["id"], "duration": 2.0}], label="duration resize only")
    v7 = next(c for c in p["timeline"]["tracks"][0]["clips"] if c["id"] == vc["id"]); t2 = next(c for c in p["timeline"]["tracks"][1]["clips"] if c["id"] == title["id"])
    assert v7["duration"] == 5.0 and v7["speed"] == 4.0 and v7["freeze_at"] == 0.5
    assert t2["duration"] == 2.0


def test_split_and_trim_use_time_scaled_source_mapping(tmp_path):
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh"); pid = p["id"]
    va = vs.add_uploaded_asset(pid, kind="video", name="v.mp4", data=_video(tmp_path / "v.mp4", 6.0), mime="video/mp4")["asset"]["id"]
    p = vs.edit_project(pid, [{"op": "add_clip", "track_id": "video", "asset_id": va, "start": 0, "duration": 2.0}], label="add clip")
    cid = p["timeline"]["tracks"][0]["clips"][0]["id"]
    p = vs.edit_project(pid, [{"op": "set_props", "clip_id": cid, "props": {"speed": 2.0}}], label="2x clip")
    p = vs.edit_project(pid, [{"op": "split", "clip_id": cid, "at": 1.0}], label="split fast clip")
    clips = sorted(p["timeline"]["tracks"][0]["clips"], key=lambda c: c["start"])
    assert len(clips) == 2
    left, right = clips
    assert left["duration"] == 1.0 and left["speed"] == 2.0 and left["source_start"] == 0.0
    assert right["start"] == 1.0 and right["duration"] == 1.0 and right["speed"] == 2.0 and right["source_start"] == 2.0
    # Explicit trim at the head advances source by timeline delta × speed (not just the timeline delta).
    p = vs.edit_project(pid, [{"op": "trim", "clip_id": right["id"], "edge": "start", "delta": 0.25}], label="trim fast start")
    r2 = next(c for c in p["timeline"]["tracks"][0]["clips"] if c["id"] == right["id"])
    assert abs(r2["start"] - 1.266667) < 0.001 and abs(r2["duration"] - 0.733333) < 0.001
    assert r2["speed"] == 2.0 and abs(r2["source_start"] - 2.533333) < 0.001
