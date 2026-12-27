# -*- coding: utf-8 -*-
"""Asset preview/edit backend coverage: metadata, safe delete, in-place file replacement."""
from __future__ import annotations

from io import BytesIO
import wave

import pytest

import video_studio as vs


@pytest.fixture(autouse=True)
def _isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("KFW_VIDEO_DIR", str(tmp_path / "video"))


def _img(color=(90, 130, 170), size=(320, 180)) -> bytes:
    from PIL import Image
    buf = BytesIO(); Image.new("RGB", size, color).save(buf, format="JPEG"); return buf.getvalue()


def _wav(seconds=1.0, rate=16000) -> bytes:
    buf = BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(b"\x00\x00" * int(rate * seconds))
    return buf.getvalue()


def test_asset_rename_notes_usage_and_safe_delete(tmp_path):
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh"); pid = p["id"]
    used = vs.add_uploaded_asset(pid, kind="image", name="used.jpg", data=_img(), mime="image/jpeg")["asset"]["id"]
    spare = vs.add_uploaded_asset(pid, kind="image", name="spare.jpg", data=_img((130, 80, 70)), mime="image/jpeg")["asset"]["id"]
    p = vs.edit_project(pid, [{"op": "add_title", "start": 0, "duration": 1.0, "text": "x"}], label="setup")
    p = vs.edit_project(pid, [{"op": "add_clip", "track_id": "video", "asset_id": used, "start": 0, "duration": 1.0}], label="use asset")
    p = vs.update_asset(pid, used, {"name": "Hero still · approved look", "notes": "Keep this shot for the opening."})
    a = vs._asset_by_id(p, used)
    assert a["name"] == "Hero still · approved look" and a["notes"].startswith("Keep this shot")
    assert any("Edited asset" in v["label"] for v in p["versions"])
    rows = p["asset_usage"][used]
    assert rows and any(r["kind"] == "timeline" for r in rows)
    with pytest.raises(vs.VideoStudioError) as err:
        vs.delete_asset(pid, used)
    assert err.value.kind == "conflict" and "in use" in err.value.message
    assert vs._asset_by_id(vs.get_project(pid), used)["name"].startswith("Hero still")
    # An asset that was never referenced can be renamed and deleted after the edit version (no History snapshot refers to it).
    p = vs.update_asset(pid, spare, {"name": "Unused spare"});
    p = vs.delete_asset(pid, spare)
    assert all(a["id"] != spare for a in p["assets"]) and not (vs._project_dir(pid) / "assets").glob(spare + ".*") or not any((vs._project_dir(pid) / "assets").glob(spare + ".*"))
    assert any("Deleted unused asset" in v["label"] for v in p["versions"])
    # A used asset cannot be removed even after the clip is deleted, because History snapshots reference it.
    p = vs.edit_project(pid, [{"op": "delete", "clip_id": p["timeline"]["tracks"][0]["clips"][0]["id"]}], label="remove clip")
    with pytest.raises(vs.VideoStudioError) as err2:
        vs.delete_asset(pid, used)
    assert "History" in err2.value.message or "history" in err2.value.message.lower()


def test_replace_image_file_in_place_invalidates_still_approval_and_keeps_id(tmp_path):
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh"); pid = p["id"]; sid = p["plan"]["scenes"][0]["id"]
    target = vs.add_uploaded_asset(pid, kind="image", name="hero.jpg", data=_img((20, 80, 140)), mime="image/jpeg")["asset"]["id"]
    new = vs.add_uploaded_asset(pid, kind="image", name="new.jpg", data=_img((210, 100, 50)), mime="image/jpeg")["asset"]["id"]
    vs.lookbook_action(pid, "select", {"scene_id": sid, "asset_id": target}); vs.lookbook_action(pid, "approve", {"scene_id": sid})
    def mark_video(pr):
        s = pr["plan"]["scenes"][0]; s["generation"] = {"model": "MiniMax-H3-Lite", "resolution": "480P", "duration": 4}; s["video_asset_ids"] = ["ast_video_old"]; s["active_video_asset_id"] = "ast_video_old"
    vs._mutate_project(pid, mark_video)
    before_name = vs._asset_by_id(vs.get_project(pid), target)["name"]
    p = vs.replace_asset_file(pid, target, new)
    a = vs._asset_by_id(p, target); s = p["plan"]["scenes"][0]
    assert a["id"] == target and a["name"] == before_name and a["bytes"] == len(_img((210, 100, 50)))
    assert a["provenance"].get("edited", {}).get("kind") == "file_replacement"
    assert all(x["id"] != new for x in p["assets"])
    assert s["keyframe_approved_asset_id"] is None and s["keyframe_status"] == "awaiting_review" and s["video_needs_remake"] is True
    with pytest.raises(vs.VideoStudioError) as gate: vs.create_proposal(pid, "video", {"scene_id": sid})
    assert gate.value.kind == "lookbook"
    resolved = vs.resolve_asset_path(pid, target)
    assert resolved.read_bytes() == _img((210, 100, 50))
    assert any("Replaced asset file" in v["label"] for v in p["versions"])


def test_replace_audio_file_keeps_clip_asset_reference_and_rejects_wrong_type(tmp_path):
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh"); pid = p["id"]
    target = vs.add_uploaded_asset(pid, kind="audio", name="voice.wav", data=_wav(1.0), mime="audio/wav")["asset"]["id"]
    new = vs.add_uploaded_asset(pid, kind="audio", name="new.wav", data=_wav(2.0), mime="audio/wav")["asset"]["id"]
    p = vs.edit_project(pid, [{"op": "add_clip", "track_id": "voice", "asset_id": target, "start": 0, "duration": 1.0}], label="add voice")
    clip = p["timeline"]["tracks"][2]["clips"][0]
    p = vs.replace_asset_file(pid, target, new)
    clip2 = p["timeline"]["tracks"][2]["clips"][0]
    assert clip2["asset_id"] == target and clip2["id"] == clip["id"]
    a = vs._asset_by_id(p, target); assert abs(float(a["duration"]) - 2.0) < 0.1 and all(x["id"] != new for x in p["assets"])
    wrong = vs.add_uploaded_asset(pid, kind="image", name="wrong.jpg", data=_img(), mime="image/jpeg")["asset"]["id"]
    with pytest.raises(vs.VideoStudioError): vs.replace_asset_file(pid, target, wrong)
