# -*- coding: utf-8 -*-
"""Turn-39: H3 accepts a user-confirmed key picture OR key short video; characters are confirmed and consistent."""
from __future__ import annotations

import copy
import subprocess
from io import BytesIO

import pytest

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
    "action_beats": [{"at_sec": 0.0, "action": "小岚看向老医师"}, {"at_sec": 2.0, "action": "老医师指向药柜"}],
    "camera": {"shot_size": "medium", "movement": "one slow push-in", "lens": "50mm"},
    "lighting": "warm窗边柔光", "performance": "calm and curious", "style": "cinematic", "color_palette": "ink and warm paper",
    "avoid": ["text", "extra people"],
}


def _video(path, seconds=3.0):
    subprocess.run([video_media.ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                    f"color=c=0x285f78:s=320x180:r=24:d={seconds}", "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(path)], check=True, capture_output=True)


def _project(tmp_path):
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh")
    pid = p["id"]
    def seed(pr):
        pr["name"] = "角色一致性测试"
        pr["brief"]["prompt"] = "最终 Prompt：小岚与老医师在药庐里完成一段国风科普，全片角色设定一致。"
        pr["brief"]["language"] = "zh-CN"; pr["plan"]["language"] = "zh-CN"
        pr["plan"]["cast"] = [
            {"id": "narrator", "name": "旁白", "role": "解说者", "description": "沉稳的旁白声音，不出镜", "voice_id": "Chinese (Mandarin)_Warm_Girl"},
            {"id": "girl", "name": "小岚", "role": "穿越到古代的医学史研究生", "description": "28 岁女性，齐肩黑发，浅米色风衣，神情好奇沉稳", "voice_id": "Chinese (Mandarin)_Warm_Girl"},
            {"id": "elder", "name": "老医师", "role": "药庐导师", "description": "六十岁男性，白须，深青色长袍，眉目慈祥", "voice_id": "Chinese (Mandarin)_Warm_Girl"},
        ]
        for sc in pr["plan"]["scenes"]:
            sc["visual_mode"] = "generated"; sc["cast_ids"] = ["narrator", "girl", "elder"] if sc is pr["plan"]["scenes"][0] else ["narrator"]; sc["lines"] = []
        s0 = pr["plan"]["scenes"][0]
        s0["cast_ids"] = ["girl", "elder"]
        s0["h3_shot"] = copy.deepcopy(H3_SHOT); s0["image_prompt"] = "小岚与老医师在温暖药庐内交谈的电影感单帧，国风手绘"
        s0["duration_sec"] = 8
    vs._mutate_project(pid, seed)
    return pid, p["plan"]["scenes"][0]["id"]


def test_confirmed_key_short_video_is_a_valid_h3_reference_and_switching_back_to_picture_works(tmp_path):
    pid, sid = _project(tmp_path); p = vs.get_project(pid)
    scene = next(s for s in p["plan"]["scenes"] if s["id"] == sid)
    assert scene["cast_ids"] == ["girl", "elder"]
    # No reference confirmed yet: both the video-reference kind and no source are gated.
    p = vs.lookbook_action(pid, "set_reference_kind", {"scene_id": sid, "kind": "video"})
    with pytest.raises(vs.VideoStudioError) as gate:
        vs.create_proposal(pid, "video", {"scene_id": sid, "model": "MiniMax-H3-Lite", "resolution": "480P", "duration": 4, "ratio": "16:9"})
    assert gate.value.kind == "lookbook"
    # Upload a real 3s MP4, explicitly choose it as the key short video reference.
    clip = tmp_path / "key.mp4"; _video(clip, 3.0)
    up = vs.add_uploaded_asset(pid, kind="video", name="key.mp4", data=clip.read_bytes(), mime="video/mp4")
    vid = up["asset"]["id"]; assert up["asset"]["kind"] == "video" and float(up["asset"].get("duration") or 0) >= 2
    p = vs.lookbook_action(pid, "set_video_reference", {"scene_id": sid, "asset_id": vid})
    row = next(x for x in vs.lookbook_payload(p)["scenes"] if x["scene_id"] == sid)
    assert row["reference_kind"] == "video" and row["video_approved_asset_id"] == vid and row["status"] == "approved"
    assert row["video_url"] and any(v["asset_id"] == vid and v["eligible"] for v in row["video_assets"])
    # Both characters' canonical descriptions are in prompt previews (narrator is not rendered as a person).
    assert "小岚" in row["h3_prompt_preview"] and "齐肩黑发" in row["h3_prompt_preview"]
    assert "老医师" in row["h3_prompt_preview"] and "白须" in row["h3_prompt_preview"] and "旁白声音" not in row["h3_prompt_preview"]
    assert "关键短视频参考" in row["h3_prompt_preview"] and "首帧" not in row["h3_prompt_preview"].split("关键短视频参考")[0][-40:]
    prop = vs.create_proposal(pid, "video", {"scene_id": sid, "model": "MiniMax-H3-Lite", "resolution": "480P", "duration": 4, "ratio": "16:9", "use_continuity": False})
    params = prop["params"]
    assert params["reference_kind"] == "video" and params["video_reference_asset_id"] == vid and params["keyframe_asset_id"] is None
    assert "KEY SHORT VIDEO REFERENCE" not in params["prompt"] and "已确认关键短视频参考" in params["prompt"]
    assert "小岚" in params["prompt"] and "老医师" in params["prompt"] and "全片人物一致性" in params["prompt"]
    payload = vs._build_video_payload(vs.get_project(pid), params)
    roles = [c.get("role") for c in payload["content"][1:]]
    assert "reference_video" in roles and "first_frame" not in roles
    vitem = next(c for c in payload["content"] if c.get("type") == "video_url")
    assert vitem["role"] == "reference_video" and vitem["video_url"]["url"].startswith("data:video/mp4;base64,")
    # Batch-item payload builder handles the same video-reference item.
    bitem = {"scene_id": sid, "prompt": params["prompt"], "model": "MiniMax-H3-Lite", "resolution": "480P", "duration": 4, "ratio": "16:9",
             "anchor_mode": "first_frame", "reference_kind": "video", "video_reference_asset_id": vid, "generate_audio": False}
    bpayload = vs._build_batch_video_item_payload(vs.get_project(pid), bitem)
    assert any(c.get("role") == "reference_video" for c in bpayload["content"][1:])
    # Too-long short video is rejected rather than sent to the provider.
    def set_long(pr):
        next(a for a in pr["assets"] if a["id"] == vid)["duration"] = 16.0
    vs._mutate_project(pid, set_long)
    with pytest.raises(vs.VideoStudioError) as bad:
        vs.lookbook_action(pid, "set_video_reference", {"scene_id": sid, "asset_id": vid})
    assert "2–15" in bad.value.message
    vs._mutate_project(pid, lambda pr: next(a for a in pr["assets"] if a["id"] == vid).update({"duration": 3.0}))
    # Flexibility: switch back to a picture and confirm a still — it becomes first_frame again.
    p = vs.lookbook_action(pid, "set_reference_kind", {"scene_id": sid, "kind": "picture"})
    img = BytesIO(); from PIL import Image; Image.new("RGB", (320, 180), (95, 125, 155)).save(img, format="JPEG")
    aid = vs.add_uploaded_asset(pid, kind="image", name="hero.jpg", data=img.getvalue(), mime="image/jpeg")["asset"]["id"]
    vs.lookbook_action(pid, "select", {"scene_id": sid, "asset_id": aid})
    p = vs.lookbook_action(pid, "approve", {"scene_id": sid, "h3_anchor_mode": "first_frame"})
    row2 = next(x for x in vs.lookbook_payload(p)["scenes"] if x["scene_id"] == sid)
    assert row2["reference_kind"] == "picture" and row2["status"] == "approved" and row2["approved_asset_id"] == aid
    prop2 = vs.create_proposal(pid, "video", {"scene_id": sid, "model": "MiniMax-H3-Lite", "resolution": "480P", "duration": 4, "ratio": "16:9", "use_continuity": False})
    assert prop2["params"]["reference_kind"] == "picture" and prop2["params"]["keyframe_asset_id"] == aid
    payload2 = vs._build_video_payload(vs.get_project(pid), prop2["params"])
    assert [c.get("role") for c in payload2["content"][1:]] == ["first_frame"]


def test_cast_voices_can_add_new_character_assign_scenes_and_reconfirm_consistency():
    p = vs.create_project(name="", template_id="", brief={"topic": "新增角色测试", "language": "zh-CN", "duration_sec": 40,
                                                          "prompt": "最终 Prompt：穿越者探索古代药庐。"}, region="cn", lang="zh")
    pid = p["id"]
    def seed(pr):
        pr["plan"]["cast"] = [{"id": "narrator", "name": "旁白", "role": "解说", "description": "旁白声音，不出镜", "voice_id": "Chinese (Mandarin)_Warm_Girl"}]
        sc = pr["plan"]["scenes"][0]; sc["cast_ids"] = []; sc["h3_shot"] = copy.deepcopy(H3_SHOT); sc["visual_mode"] = "generated"
    vs._mutate_project(pid, seed)
    assert vs.get_project(pid)["production_review"]["confirmed"] is False
    vs.confirm_production_prompt(pid)
    out = vs.add_cast_member(pid, {"name": "小岚", "role": "医学史研究生主角", "description": "28 岁女性，齐肩黑发，浅米色风衣，神情好奇沉稳",
                                    "voice_id": "Chinese (Mandarin)_Warm_Girl", "voice_style": "温暖清晰", "scene_ids": [p["plan"]["scenes"][0]["id"]]})
    new = next(c for c in out["plan"]["cast"] if c["name"] == "小岚")
    assert new["id"].startswith("character_") and new["description"].startswith("28 岁女性") and new["voice_label"]
    sc = out["plan"]["scenes"][0]
    assert new["id"] in sc["cast_ids"]
    note = vs._cast_consistency_addendum(out, sc, "zh")
    assert "小岚" in note and "齐肩黑发" in note and "旁白声音" not in note and "全片人物一致性" in note
    assert out["production_review"]["confirmed"] is False  # new cast invalidates prior prompt/cast confirmation
    vs.confirm_production_prompt(pid)
    edited = vs.update_cast(pid, new["id"], {"description": "30 岁女性，黑色短发，靛蓝长衫，带着医书"})
    assert edited["production_review"]["confirmed"] is False
    assert "黑色短发" in vs._cast_consistency_addendum(edited, edited["plan"]["scenes"][0], "zh")
    vs.confirm_production_prompt(pid)
    def exception(pr):
        next(s for s in pr["plan"]["scenes"] if s["id"] == sc["id"])["cast_consistency_exception"] = "本镜头只展示十年后的她：短发、靛蓝长衫，其他镜头仍用标准造型。"
    vs._mutate_project(pid, exception)
    p2 = vs.get_project(pid)
    en = vs._cast_consistency_addendum(p2, p2["plan"]["scenes"][0], "en")
    assert en.startswith("CAST CONSISTENCY EXCEPTION — THIS SHOT ONLY:") and "十年后的她" in en and "小岚" in en


def test_planner_guide_requires_reference_flexibility_and_global_character_consistency():
    assert "cast_consistency_exception" in vd.SCENE_JSON_GUIDE
    assert "Character consistency is mandatory" in vd.SCENE_JSON_GUIDE
    assert "reference_video" in vp.PLANNER_GUIDE and "Character consistency is mandatory" in vp.PLANNER_GUIDE
    prompt = vd._chat_system_prompt()
    assert "key picture OR key short video reference" in prompt and "explicitly confirmed" in prompt
    assert "cast_consistency_exception" in prompt
    ref = vp.compose_h3_prompt({"title": "药庐", "duration_sec": 8, "h3_shot": H3_SHOT}, mode="reference_video", language="en")
    assert "CONFIRMED KEY SHORT VIDEO REFERENCE" in ref and "not a locked opening frame" in ref
    assert "FIRST-FRAME" not in ref
