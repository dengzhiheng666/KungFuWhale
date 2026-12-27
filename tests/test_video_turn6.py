# -*- coding: utf-8 -*-
"""Turn-6 coverage: structured H3 planning, Still Lookbook gate and candidate regeneration."""
from __future__ import annotations

import copy
import json
import time
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

import pytest

import video_director
import video_minimax as mm
import video_prompting as vp
import video_studio as vs


@pytest.fixture(autouse=True)
def _isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("KFW_VIDEO_DIR", str(tmp_path / "video"))
    monkeypatch.setenv("MINIMAX_API_KEY_CN", "test-cn-key")
    monkeypatch.setenv("MINIMAX_API_KEY_US", "test-us-key")
    for region in ("cn", "us"):
        mm.set_credential(region, "api", use_env=True)
    yield


def _wait_for(predicate, timeout=8.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate(): return
        time.sleep(0.04)
    raise AssertionError("condition was not met before timeout")


def _jpg(color=(95, 125, 155)) -> bytes:
    from PIL import Image
    buf = BytesIO(); Image.new("RGB", (320, 180), color).save(buf, format="JPEG"); return buf.getvalue()


def _upload_img(pid: str, name="hero.jpg", color=(95, 125, 155)) -> str:
    return vs.add_uploaded_asset(pid, kind="image", name=name, data=_jpg(color), mime="image/jpeg")["asset"]["id"]


def _approve(pid: str, sid: str, aid: str, mode: str = "first_frame"):
    vs.lookbook_action(pid, "select", {"scene_id": sid, "asset_id": aid})
    return vs.lookbook_action(pid, "approve", {"scene_id": sid, "h3_anchor_mode": mode})


H3_SHOT = {
    "subject": "年轻的修复师坐在木案前，穿靛蓝工作衫",
    "opening_state": "双手轻扶一张破损的竹简，目光落在简面",
    "action_beats": [{"at_sec": 0.0, "action": "缓缓呼吸，目光从竹简抬向镜头"},
                     {"at_sec": 2.5, "action": "用右手将竹简轻轻展开半寸"},
                     {"at_sec": 5.0, "action": "嘴角微扬，保持视线稳定"}],
    "camera": {"shot_size": "medium close-up", "lens": "50mm", "movement": "one slow push-in", "speed": "gentle"},
    "lighting": "warm morning window side light", "environment_motion": "dust motes drifting in the light",
    "performance": "calm, precise hands, subtle smile", "style": "photorealistic cinematic", "color_palette": "ink blue and warm paper",
    "continuity": "same wardrobe, table and window as the confirmed still", "avoid": ["text overlays", "extra hands"],
}


def test_h3_prompt_builder_is_structured_and_anchor_aware():
    scene = {"title": "修复", "duration_sec": 8, "h3_shot": copy.deepcopy(H3_SHOT)}
    desc = vp.shot_description(scene, language="en")
    assert "ACTION BEATS" in desc and "0.0s —" in desc and "one slow push-in" in desc and "dust motes" in desc
    first = vp.compose_h3_prompt(scene, mode="first_frame", language="en")
    assert first.startswith(desc) and "CONFIRMED FIRST-FRAME ANCHOR" in first and "Avoid on-screen text" in first
    ref = vp.compose_h3_prompt(scene, mode="reference", language="en", reference_index=3)
    assert "CONFIRMED REFERENCE PICTURE" in ref and "reference image 3" in ref and "not a locked opening frame" in ref
    zh = vp.compose_h3_prompt(scene, mode="first_frame", language="zh")
    assert "已确认首帧" in zh and "0.0 秒" in zh and "单镜头连续拍摄" in zh
    assert vp.normalize_h3_shot({"action_beats": [{"at_sec": 99, "action": "late"}, {"at_sec": -4, "action": "early"}]})["action_beats"][0]["action"] == "early"
    assert vp.normalize_h3_shot({"action_beats": [{"at_sec": 99, "action": "late"}]})["action_beats"][0]["at_sec"] == 15.0
    assert vp.normalize_h3_shot({}) is None
    refined = vp.normalize_refine_prompt({"image_prompt": "A warm study"}, "make the window rainy; keep the face and pose")
    assert "Refine the attached picture" in refined and "make the window rainy" in refined and "A warm study" in refined


def test_strict_lookbook_gate_first_frame_reference_and_remake_invalidation(monkeypatch):
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh"); pid = p["id"]
    scene = p["plan"]["scenes"][0]; sid = scene["id"]
    def seed(pr):
        s = pr["plan"]["scenes"][0]; s["h3_shot"] = copy.deepcopy(H3_SHOT); s["h3_anchor_mode"] = "first_frame"
    vs._mutate_project(pid, seed)
    # No still -> no paid video card.
    with pytest.raises(vs.VideoStudioError) as gate:
        vs.create_proposal(pid, "video", {"scene_id": sid, "model": "MiniMax-H3-Lite", "resolution": "480P", "duration": 5, "ratio": "16:9"})
    assert gate.value.kind == "lookbook" and "no paid video card" in gate.value.message.lower()
    a1 = _upload_img(pid, "hero one.jpg")
    p = vs.lookbook_action(pid, "select", {"scene_id": sid, "asset_id": a1})
    lk = vs.lookbook_payload(p); row = next(x for x in lk["scenes"] if x["scene_id"] == sid)
    assert row["status"] == "awaiting_review" and not row["approved_asset_id"]
    with pytest.raises(vs.VideoStudioError): vs.create_proposal(pid, "video", {"scene_id": sid})
    p = vs.lookbook_action(pid, "approve", {"scene_id": sid}); assert vs.lookbook_payload(p)["approved"] >= 1
    prop = vs.create_proposal(pid, "video", {"scene_id": sid, "model": "MiniMax-H3-Lite", "resolution": "480P", "duration": 5, "ratio": "16:9"})
    params = prop["params"]
    assert params["anchor_mode"] == "first_frame" and params["keyframe_asset_id"] == a1
    assert "0.0 秒" in params["prompt"] and "已确认首帧" in params["prompt"]
    assert "缓缓呼吸" in params["prompt"] and "dust motes drifting" in params["prompt"]
    first_payload = vs._build_video_payload(vs.get_project(pid), params)
    assert [c.get("role") for c in first_payload["content"][1:]] == ["first_frame"]
    # Existing video makes a newly generated candidate invalidate the old confirmation and mark remake.
    def fake_edit(region, **kwargs):
        return {"url": "https://cdn.example/refined.jpg", "size": "320x180", "usage": {"generated_images": 1}, "request_id": "refine1", "revised_prompt": kwargs.get("prompt")}
    seen = {}
    def fake_edit_capture(region, **kwargs):
        seen.update(kwargs); return fake_edit(region, **kwargs)
    monkeypatch.setattr(mm, "edit_image", fake_edit_capture)
    monkeypatch.setattr(mm, "download_url", lambda url, dest, **kw: (Path(dest).write_bytes(_jpg((120, 90, 70))), 1000)[1])
    def mark_video(pr):
        s = pr["plan"]["scenes"][0]; s["generation"] = {"model": "MiniMax-H3-Lite", "resolution": "480P", "duration": 5, "prompt": "old"}; s["video_asset_ids"] = ["ast_old"]; s["active_video_asset_id"] = "ast_old"; s["quality_tier"] = "preview"
    vs._mutate_project(pid, mark_video)
    with pytest.raises(vs.VideoStudioError):
        vs.create_proposal(pid, "image", {"scene_id": sid, "regen_mode": "refine_current", "refine_instruction": ""})
    rp = vs.create_proposal(pid, "image", {"scene_id": sid, "regen_mode": "refine_current", "refine_instruction": "把窗外的光调成雨天，保持人物、姿态与构图", "source_asset_id": a1})
    assert rp["params"]["regen_mode"] == "refine_current" and rp["params"]["source_asset_id"] == a1
    assert "Requested refinement" in rp["params"]["prompt"] and rp["cost"]["amount"] > 0
    vs.approve_proposal(pid, rp["id"]); _wait_for(lambda: next(x for x in vs.get_project(pid)["proposals"] if x["id"] == rp["id"])["status"] in ("succeeded", "failed"))
    done = vs.get_project(pid); s = done["plan"]["scenes"][0]
    assert next(x for x in done["proposals"] if x["id"] == rp["id"])["status"] == "succeeded"
    assert seen.get("images") and seen["images"][0].startswith("data:image/jpeg;base64,")
    assert s["keyframe_asset_id"] != a1 and a1 in s["keyframe_candidates"] and not s["keyframe_approved_asset_id"]
    assert s["keyframe_status"] == "awaiting_review" and s["video_needs_remake"] is True
    with pytest.raises(vs.VideoStudioError) as gate2: vs.create_proposal(pid, "video", {"scene_id": sid})
    assert gate2.value.kind == "lookbook"
    # Selecting and confirming an earlier candidate can restore it; anchor switch to reference changes payload roles.
    p = vs.lookbook_action(pid, "select", {"scene_id": sid, "asset_id": a1}); p = vs.lookbook_action(pid, "approve", {"scene_id": sid, "h3_anchor_mode": "reference"})
    lk2 = vs.lookbook_payload(p); row2 = next(x for x in lk2["scenes"] if x["scene_id"] == sid)
    assert row2["status"] == "approved" and row2["h3_anchor_mode"] == "reference" and row2["needs_remake"] is True
    ref_prop = vs.create_proposal(pid, "video", {"scene_id": sid, "model": "MiniMax-H3-Lite", "resolution": "480P", "duration": 5, "ratio": "16:9", "use_continuity": False})
    assert ref_prop["params"]["anchor_mode"] == "reference" and ref_prop["params"]["keyframe_asset_id"] == a1
    assert "已确认参考图" in ref_prop["params"]["prompt"]
    ref_payload = vs._build_video_payload(vs.get_project(pid), ref_prop["params"])
    assert [c.get("role") for c in ref_payload["content"][1:]][0] == "reference_image"


def test_html_and_manim_are_excluded_from_paid_still_lookbook():
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh"); pid = p["id"]
    def seed(pr):
        s0, s1 = pr["plan"]["scenes"][:2]
        s0["visual_mode"] = "html"; s0["html"] = {"beats": [{"kind": "kinetic", "text": "HTML scene"}]}
        s1["visual_mode"] = "manim"; s1["manim"] = {"title": "Manim scene", "theme": "paper", "beats": [{"kind": "title", "text": "Manim scene"}]}
    vs._mutate_project(pid, seed); p = vs.get_project(pid)
    ids = {x["scene_id"] for x in vs.lookbook_payload(p)["scenes"]}
    assert p["plan"]["scenes"][0]["id"] not in ids and p["plan"]["scenes"][1]["id"] not in ids
    for sid in (p["plan"]["scenes"][0]["id"], p["plan"]["scenes"][1]["id"]):
        with pytest.raises(vs.VideoStudioError):
            vs.create_proposal(pid, "batch_keyframes", {"scene_ids": [sid]})
    prop = vs.create_proposal(pid, "batch_keyframes", {})
    item_scenes = {it["scene_id"] for it in prop["params"]["items"]}
    assert prop["kind"] == "batch_keyframes" and len(item_scenes) == len(p["plan"]["scenes"]) - 2
    assert p["plan"]["scenes"][0]["id"] not in item_scenes and p["plan"]["scenes"][1]["id"] not in item_scenes


def test_planner_prompt_and_plan_normalization_carry_structured_h3_shot(monkeypatch):
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh"); pid = p["id"]
    plan = copy.deepcopy(p["plan"]); plan["scenes"][0]["h3_shot"] = copy.deepcopy(H3_SHOT); plan["scenes"][0]["image_prompt"] = "A single cinematic hero still of a restorer in a warm study."
    p = vs.save_plan(pid, plan, "H3 structured draft")
    assert p["plan"]["scenes"][0]["h3_shot"]["action_beats"][1]["action"].startswith("用右手")
    row = vs.lookbook_payload(p)["scenes"][0]
    assert row["h3_shot_present"] and "缓缓呼吸" in row["h3_prompt_preview"] and "已确认首帧" in row["h3_prompt_preview"]
    seen = {}
    def fake_complete(messages, **kwargs):
        seen["system"] = messages[0]["content"]; seen["user"] = messages[1]["content"]
        reply = copy.deepcopy(plan); reply["scenes"][0]["video_prompt"] = "legacy"
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(reply, ensure_ascii=False), tool_calls=None))], usage=None)
    monkeypatch.setattr(video_director, "_complete_checked", fake_complete)
    out = video_director.generate_plan(pid, "Make the H3 shots more cinematic and cheap to iterate.")
    assert "H3 STILL-FIRST SHOT PLANNING" in seen["system"] and "h3_shot" in seen["system"] and "Still Lookbook" in seen["system"]
    assert out["plan"]["scenes"][0]["h3_shot"]["camera"]["movement"] == "one slow push-in"
    assert out["plan"]["scenes"][0]["image_prompt"].startswith("A single cinematic hero still")
    guide = video_director.SCENE_JSON_GUIDE
    assert "h3_shot" in guide and "h3_anchor_mode" in guide and "image_prompt" in guide
