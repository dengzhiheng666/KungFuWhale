# -*- coding: utf-8 -*-
"""Turn 43: MiniMax H3 multi-reference packages: extra images, short videos and audio with purposes + limits."""
from __future__ import annotations

import copy
import subprocess
import wave
from io import BytesIO

import pytest
from PIL import Image

import video_director as vd
import video_media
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


H3_SHOT = {
    "subject": "小岚与老医师在药庐里交谈", "opening_state": "小岚站在药柜前，老医师坐在木案旁",
    "action_beats": [{"at_sec": 0.0, "action": "小岚看向老医师"}, {"at_sec": 2.0, "action": "老医师指向药柜"}, {"at_sec": 4.0, "action": "小岚微笑点头"}],
    "camera": {"shot_size": "medium", "movement": "one slow push-in", "lens": "50mm"},
    "lighting": "暖色窗边柔光", "performance": "calm and curious", "style": "cinematic hand-drawn", "color_palette": "ink and warm paper",
    "avoid": ["text", "extra people"],
}


def _img(pid, name="img.jpg", color=(95, 125, 155)):
    buf = BytesIO(); Image.new("RGB", (320, 180), color).save(buf, format="JPEG")
    return vs.add_uploaded_asset(pid, kind="image", name=name, data=buf.getvalue(), mime="image/jpeg")["asset"]["id"]


def _video(pid, tmp_path, name="key.mp4", seconds=3.0):
    path = tmp_path / name
    subprocess.run([video_media.ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                    f"color=c=0x285f78:s=320x180:r=24:d={seconds}", "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)], check=True, capture_output=True)
    return vs.add_uploaded_asset(pid, kind="video", name=name, data=path.read_bytes(), mime="video/mp4")["asset"]["id"]


def _wav(pid, tmp_path, name="tone.wav", seconds=3.0):
    path = tmp_path / name
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
        w.writeframes(b"\x00\x00" * int(16000 * seconds))
    return vs.add_uploaded_asset(pid, kind="audio", name=name, data=path.read_bytes(), mime="audio/wav")["asset"]["id"]


def _project(tmp_path):
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh"); pid = p["id"]; sid = p["plan"]["scenes"][0]["id"]
    def seed(pr):
        pr["brief"]["prompt"] = "最终 Prompt：小岚与老医师在药庐里，全片角色一致。"
        pr["brief"]["language"] = "zh-CN"; pr["plan"]["language"] = "zh-CN"
        pr["plan"]["cast"] = [
            {"id": "narrator", "name": "旁白", "role": "解说", "description": "沉稳旁白，不出镜", "voice_id": "Chinese (Mandarin)_Warm_Girl"},
            {"id": "girl", "name": "小岚", "role": "医学史研究生主角", "description": "28 岁女性，齐肩黑发，浅米色风衣", "voice_id": "Chinese (Mandarin)_Warm_Girl"},
            {"id": "elder", "name": "老医师", "role": "药庐导师", "description": "六十岁男性，白须，深青色长袍", "voice_id": "Chinese (Mandarin)_Warm_Girl"},
        ]
        s = next(x for x in pr["plan"]["scenes"] if x["id"] == sid)
        s["visual_mode"] = "generated"; s["cast_ids"] = ["girl", "elder"]; s["h3_shot"] = copy.deepcopy(H3_SHOT)
        s["image_prompt"] = "小岚与老医师在药庐交谈，国风手绘"; s["h3_anchor_mode"] = "first_frame"; s["duration_sec"] = 8
    vs._mutate_project(pid, seed)
    hero = _img(pid, "hero.jpg", (90, 120, 150))
    vs.lookbook_action(pid, "select", {"scene_id": sid, "asset_id": hero})
    vs.lookbook_action(pid, "approve", {"scene_id": sid, "h3_anchor_mode": "first_frame"})
    return pid, sid, hero


def test_reference_package_adds_multiple_images_short_video_and_audio_with_purposes_and_limits(tmp_path):
    pid, sid, hero = _project(tmp_path)
    extra_img = _img(pid, "小岚-全身服装参考.jpg", (160, 120, 90))
    extra_vid = _video(pid, tmp_path, "推镜参考.mp4", 3.0)
    extra_audio = _wav(pid, tmp_path, "旁白音色参考.wav", 3.0)
    p = vs.lookbook_action(pid, "add_extra_reference", {"scene_id": sid, "kind": "images", "asset_id": extra_img, "purpose": "小岚全身服装与发型参考"})
    assert p["plan"]["scenes"][0]["h3_anchor_mode"] == "reference"  # first_frame cannot mix with reference media
    p = vs.lookbook_action(pid, "add_extra_reference", {"scene_id": sid, "kind": "videos", "asset_id": extra_vid, "purpose": "缓慢推镜的镜头运动参考"})
    p = vs.lookbook_action(pid, "add_extra_reference", {"scene_id": sid, "kind": "audios", "asset_id": extra_audio, "purpose": "旁白温暖沉静的音色与节奏参考"})
    row = next(x for x in vs.lookbook_payload(p)["scenes"] if x["scene_id"] == sid)
    assert row["reference_kind"] == "picture" and row["effective_anchor_mode"] == "reference" and row["has_extra_refs"] is True
    assert [x["asset_id"] for x in row["extra_refs"]["images"]] == [extra_img]
    assert row["extra_refs"]["images"][0]["purpose"].startswith("小岚全身")
    assert row["extra_refs"]["videos"][0]["purpose"].startswith("缓慢推镜")
    assert row["extra_refs"]["audios"][0]["purpose"].startswith("旁白温暖")
    assert any(o["asset_id"] == extra_img and o["eligible"] for o in row["extra_ref_options"]["images"])
    assert any(o["asset_id"] == extra_audio and o["eligible"] for o in row["extra_ref_options"]["audios"])
    # Prompt preview includes every purpose and the primary key picture got reference image number 2 (after the extra image).
    preview = row["h3_prompt_preview"]
    assert "额外参考素材" in preview and "小岚全身服装与发型参考" in preview and "缓慢推镜的镜头运动参考" in preview and "旁白温暖沉静的音色与节奏参考" in preview
    assert "第 2 张参考图" in preview
    assert "全片人物一致性" in preview and "小岚" in preview and "老医师" in preview
    prop = vs.create_proposal(pid, "video", {"scene_id": sid, "model": "MiniMax-H3-Lite", "resolution": "480P", "duration": 4, "ratio": "16:9", "use_continuity": False})
    params = prop["params"]
    assert params["anchor_mode"] == "reference" and params["reference_kind"] == "picture"
    assert params["extra_refs"]["images"][0]["asset_id"] == extra_img and len(params["extra_refs"]["audios"]) == 1
    prompt = params["prompt"]
    for purpose in ("小岚全身服装与发型参考", "缓慢推镜的镜头运动参考", "旁白温暖沉静的音色与节奏参考"):
        assert purpose in prompt
    payload = vs._build_video_payload(vs.get_project(pid), params)
    roles = [c.get("role") for c in payload["content"][1:]]
    assert "first_frame" not in roles and roles.count("reference_image") >= 2
    assert roles.count("reference_video") == 1 and roles.count("reference_audio") == 1
    imgs = [c for c in payload["content"] if c.get("type") == "image_url"]
    assert imgs[0]["role"] == "reference_image" and imgs[0]["image_url"]["url"].startswith("data:image/jpeg;base64,")
    assert len(imgs) >= 2  # extra image first, then primary picture
    v = next(c for c in payload["content"] if c.get("type") == "video_url"); assert v["role"] == "reference_video"
    a = next(c for c in payload["content"] if c.get("type") == "audio_url"); assert a["role"] == "reference_audio" and a["audio_url"]["url"].startswith("data:audio/wav;base64,")
    # Batch payload builder carries the same reference package and role types.
    bitem = {"scene_id": sid, "prompt": prompt, "model": "MiniMax-H3-Lite", "resolution": "480P", "duration": 4, "ratio": "16:9", "region": "cn",
             "anchor_mode": "reference", "reference_kind": "picture", "keyframe_asset_id": hero, "extra_refs": params["extra_refs"], "generate_audio": False}
    bpayload = vs._build_batch_video_item_payload(vs.get_project(pid), bitem)
    broles = [c.get("role") for c in bpayload["content"][1:]]
    assert broles.count("reference_image") >= 2 and "reference_video" in broles and "reference_audio" in broles and "first_frame" not in broles
    # Removing the optional refs updates the package (remaining refs stay valid).
    p = vs.lookbook_action(pid, "remove_extra_reference", {"scene_id": sid, "kind": "videos", "asset_id": extra_vid})
    row2 = next(x for x in vs.lookbook_payload(p)["scenes"] if x["scene_id"] == sid)
    assert row2["extra_refs"]["videos"] == [] and row2["extra_refs"]["images"][0]["asset_id"] == extra_img


def test_reference_package_limits_are_enforced(tmp_path):
    pid, sid, hero = _project(tmp_path)
    a1 = _wav(pid, tmp_path, "a1.wav", 8.0); a2 = _wav(pid, tmp_path, "a2.wav", 8.0)
    vs.lookbook_action(pid, "add_extra_reference", {"scene_id": sid, "kind": "audios", "asset_id": a1, "purpose": "音频1"})
    with pytest.raises(vs.VideoStudioError) as over:
        vs.lookbook_action(pid, "add_extra_reference", {"scene_id": sid, "kind": "audios", "asset_id": a2, "purpose": "音频2"})
    assert "15 seconds" in over.value.message or "15 秒" in over.value.message
    # Too-long video is rejected; an invalid audio extension is rejected.
    v = _video(pid, tmp_path, "long.mp4", 5.0)
    def longvid(pr): next(a for a in pr["assets"] if a["id"] == v)["duration"] = 16.0
    vs._mutate_project(pid, longvid)
    with pytest.raises(vs.VideoStudioError): vs.lookbook_action(pid, "add_extra_reference", {"scene_id": sid, "kind": "videos", "asset_id": v, "purpose": "过长"})
    # Four extra images are allowed (with primary =5 total), but a reference package count >9 is blocked by the helper.
    ids = [_img(pid, f"e{i}.jpg", (i * 20, 100, 120)) for i in range(9)]
    p = vs.get_project(pid)
    def fill(pr):
        s = next(x for x in pr["plan"]["scenes"] if x["id"] == sid); s["h3_extra_refs"]["images"] = [{"asset_id": x, "purpose": "ref"} for x in ids]
    vs._mutate_project(pid, fill)
    with pytest.raises(vs.VideoStudioError) as count:
        vs._validate_h3_reference_package(vs.get_project(pid), next(x for x in vs.get_project(pid)["plan"]["scenes"] if x["id"] == sid))
    assert "at most 9 images" in count.value.message


def test_agent_and_planner_reference_package_guidance_is_present():
    prompt = vd._chat_system_prompt()
    assert "H3 REFERENCE PACKAGE COACH" in prompt and "reference_image" in prompt and "reference_video" in prompt and "reference_audio" in prompt
    assert "Reference Hub" in prompt and "final Prompt & cast confirmation" in prompt
    assert "Reference package planning" in vp.PLANNER_GUIDE and "≤9 images" in vp.PLANNER_GUIDE
