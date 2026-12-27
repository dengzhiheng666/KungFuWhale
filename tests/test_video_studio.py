# -*- coding: utf-8 -*-
"""Offline tests for Video Studio: plans, templates, versioning, proposals, jobs and export."""
from __future__ import annotations

import json
import subprocess
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

import video_director
import video_continuity
import video_media
import video_minimax as mm
import video_studio as vs


@pytest.fixture(autouse=True)
def _isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("KFW_VIDEO_DIR", str(tmp_path / "video"))
    monkeypatch.setenv("MINIMAX_API_KEY_CN", "test-cn-key")
    monkeypatch.setenv("MINIMAX_API_KEY_US", "test-us-key")
    monkeypatch.delenv("MINIMAX_ADMIN_KEY_CN", raising=False)
    monkeypatch.delenv("MINIMAX_ADMIN_KEY_US", raising=False)
    monkeypatch.setattr(vs, "VIDEO_POLL_SECONDS", 0.03)
    monkeypatch.setattr(vs, "VIDEO_POLL_TIMEOUT_SECONDS", 8)
    for region in ("cn", "us"):
        for kind in ("api", "admin"):
            mm.set_credential(region, kind, use_env=True)
    yield
    for region in ("cn", "us"):
        for kind in ("api", "admin"):
            mm.set_credential(region, kind, use_env=True)


def _wait_for(predicate, timeout=8.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.04)
    raise AssertionError("condition was not met before timeout")


def _tiny_video(path: Path, seconds: float = 2.0) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [video_media.ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y",
           "-f", "lavfi", "-i", f"color=c=0x285f78:s=320x180:r=30:d={seconds}",
           "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(path)]
    subprocess.run(cmd, check=True, capture_output=True)


def _tiny_audio(path: Path, seconds: float = 1.4) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [video_media.ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y",
           "-f", "lavfi", "-i", f"sine=frequency=660:duration={seconds}",
           "-c:a", "pcm_s16le", str(path)]
    subprocess.run(cmd, check=True, capture_output=True)


def _approve_still(pid: str, scene_ids=None, mode: str = "first_frame") -> str:
    """Seed an uploaded hero picture and explicitly confirm it through the Still Lookbook."""
    from io import BytesIO
    from PIL import Image
    buf = BytesIO(); Image.new("RGB", (320, 180), (95, 125, 155)).save(buf, format="JPEG")
    up = vs.add_uploaded_asset(pid, kind="image", name="approved hero.jpg", data=buf.getvalue(), mime="image/jpeg")
    aid = up["asset"]["id"]
    for sid in (scene_ids if scene_ids is not None else [s["id"] for s in vs.get_project(pid)["plan"]["scenes"] if not vs._scene_uses_free(s)]):
        vs.lookbook_action(pid, "select", {"scene_id": sid, "asset_id": aid})
        vs.lookbook_action(pid, "approve", {"scene_id": sid, "h3_anchor_mode": mode})
    return aid


def test_region_capabilities_and_prices():
    cn = mm.get_capabilities("cn")
    us = mm.get_capabilities("us")
    assert cn["currency"] == "CNY" and us["currency"] == "USD"
    assert set(cn["video"]["MiniMax-H3"]["resolutions"]) == {"768P", "2K"}
    assert "480P" not in cn["video"]["MiniMax-H3"]["resolutions"]
    assert "2K" not in cn["video"]["MiniMax-H3-Max"]["resolutions"]
    assert "2K" in us["video"]["MiniMax-H3"]["resolutions"]
    assert "MiniMax-H3-MG" in us["video"] and "MiniMax-H3-MG" not in cn["video"]
    assert mm.estimate_video_cost("cn", "MiniMax-H3-Lite", "480P", 4)["amount"] == 0.64
    assert mm.estimate_video_cost("us", "MiniMax-H3-Lite", "480P", 4)["amount"] == 0.1
    with pytest.raises(mm.MinimaxError):
        mm.validate_video_request("cn", "MiniMax-H3", "480P", 4, "16:9")
    with pytest.raises(mm.MinimaxError):
        mm.validate_video_request("cn", "MiniMax-H3-Lite", "480P", 3, "16:9")
    with pytest.raises(mm.MinimaxError):
        mm.validate_video_request("cn", "MiniMax-H3-Lite", "480P", 4, "not-a-ratio")
    assert mm.billable_chars("你好") == 4
    assert mm.billable_chars("a你") == 3


def test_region_credentials_are_separate_and_status_never_returns_secret():
    assert mm.get_credential("cn", "api") == "test-cn-key"
    assert mm.get_credential("us", "api") == "test-us-key"
    mm.set_credential("cn", "api", "runtime-cn-secret")
    assert mm.get_credential("cn", "api") == "runtime-cn-secret"
    assert mm.get_credential("us", "api") == "test-us-key"
    status = mm.region_status("cn")
    raw = json.dumps(status)
    assert "runtime-cn-secret" not in raw and "test-us-key" not in raw
    assert status["api_key"]["source"] == "runtime" and status["api_key"]["configured"]
    # Admin keys are separate and do not appear in inference credentials.
    mm.set_credential("cn", "admin", "admin-secret")
    assert mm.get_credential("cn", "api") == "runtime-cn-secret"
    assert mm.get_credential("cn", "admin") == "admin-secret"
    mm.set_credential("cn", "api", use_env=True)
    assert mm.get_credential("cn", "api") == "test-cn-key"


def test_builtin_templates_are_rich_and_custom_versions_restore():
    templates = vs.list_templates()
    assert {t["subject"] for t in templates} >= {"chinese", "english", "math", "science"}
    chinese = vs.get_template("builtin-edu-chinese")
    spec = chinese["spec"]
    assert spec["defaults"]["topic"] == "医"
    assert len(spec["outline"]) == 8
    assert sum(o["duration"] for o in spec["outline"]) == 90
    assert spec["outline"][0]["duration"] == 9
    assert "marker_scribble" in [o.get("sfx") for o in spec["outline"]]
    assert "酉" in json.dumps(spec, ensure_ascii=False)
    assert "one common explanation" in json.dumps(spec["accuracy_checklist"]).lower()

    copy = vs.create_template({"from_template": "builtin-edu-chinese",
                               "title": {"en": "My character story", "zh": "我的汉字故事"},
                               "description": "Reusable character-history lesson."})
    assert not copy["builtin"] and copy["selected_version"] == 1
    spec2 = copy["spec"]
    spec2["outline"][0]["title"]["en"] = "Better opening"
    v2 = vs.update_template(copy["id"], spec=spec2, note="Better opening", title={"en": "My better story", "zh": "我的汉字故事"})
    assert v2["latest_version"] == 2 and v2["title"]["en"] == "My better story"
    assert v2["spec"]["outline"][0]["title"]["en"] == "Better opening"
    v3 = vs.restore_template(copy["id"], 1)
    assert v3["latest_version"] == 3
    assert v3["spec"]["outline"][0]["title"]["en"] == spec["outline"][0]["title"]["en"]
    assert [v["version"] for v in v3["all_versions"]] == [3, 2, 1]
    with pytest.raises(vs.VideoStudioError) as e:
        vs.update_template("builtin-edu-math", spec=spec)
    assert e.value.kind == "readonly"
    with pytest.raises(vs.VideoStudioError):
        vs.delete_template("builtin-edu-math")


def test_create_med_character_project_seed_and_quote():
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh")
    assert p["region"] == "cn" and p["plan_status"] == "draft"
    assert p["format"]["width"] == 1920 and p["format"]["height"] == 1080 and p["format"]["fps"] == 30
    assert (p["plan"]["cast"][0]["name"], p["plan"]["cast"][1]["name"], p["plan"]["cast"][2]["name"]) == ("爸爸", "女儿", "儿子")
    assert len({c["voice_id"] for c in p["plan"]["cast"]}) == 3
    assert round(p["plan"]["duration_sec"], 1) == 90
    assert len(p["plan"]["scenes"]) == 8
    all_text = json.dumps(p["plan"], ensure_ascii=False)
    for needle in ("医", "酉", "矢", "白板"):
        assert needle in all_text
    # The draft carries a careful accuracy checklist and a costed quote.
    assert p["quote"]["currency"] == "CNY" and p["quote"]["total_amount"] > 20
    assert p["plan"]["accuracy_checklist"] and "one common explanation" in " ".join(p["plan"]["accuracy_checklist"]).lower()
    assert len(p["versions"]) == 1
    # Approving the plan creates a distinct version and keeps the timeline untouched.
    approved = vs.approve_plan(p["id"])
    assert approved["plan_status"] == "approved"
    assert len(approved["versions"]) == 2


def test_plan_edit_normalizes_scene_timings_and_blocks_unresolved_approval():
    p = vs.create_project(template_id="builtin-edu-math", region="us", lang="en")
    plan = p["plan"]
    plan["title"] = "Edited derivatives plan"
    plan["scenes"][0]["duration_sec"] = 12
    plan["unresolved_questions"] = ["Which grade band?"]
    saved = vs.save_plan(p["id"], plan, "Edited plan")
    assert saved["plan"]["title"] == "Edited derivatives plan"
    assert saved["plan"]["scenes"][0]["duration_sec"] == 12
    assert round(saved["plan"]["scenes"][1]["start_sec"], 2) == 12
    assert saved["plan_status"] == "draft"
    with pytest.raises(vs.VideoStudioError):
        vs.approve_plan(p["id"])
    q = saved["plan"]["unresolved_questions"] = []
    saved = vs.save_plan(p["id"], saved["plan"], "Resolved questions")
    assert vs.approve_plan(p["id"])["plan_status"] == "approved"


def test_manual_edit_operations_undo_and_restore_are_nondestructive():
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh")
    pid = p["id"]
    p = vs.edit_project(pid, [{"op": "add_title", "start": 1.0, "duration": 3.0, "text": "医"}], label="Add title")
    titles = vs._find_track(p, "titles")["clips"]
    assert len(titles) == 1 and titles[0]["text"] == "医"
    cid = titles[0]["id"]
    p = vs.edit_project(pid, [{"op": "split", "clip_id": cid, "at": 2.5}], label="Split title")
    clips = vs._find_track(p, "titles")["clips"]
    assert len(clips) == 2
    assert abs(clips[0]["duration"] - 1.5) < 1e-5 and abs(clips[1]["duration"] - 1.5) < 1e-5
    p = vs.edit_project(pid, [{"op": "move", "clip_id": clips[1]["id"], "start": 7.0},
                              {"op": "set_props", "clip_id": clips[1]["id"], "props": {"opacity": 0.5, "text": "醫"}}], label="Move & style")
    moved = next(c for c in vs._find_track(p, "titles")["clips"] if c["id"] == clips[1]["id"])
    assert moved["start"] == 7.0 and moved["text"] == "醫" and moved["opacity"] == 0.5
    versions_before = len(p["versions"])
    p = vs.undo_last(pid)
    assert len(p["versions"]) == versions_before + 1
    assert len(vs._find_track(p, "titles")["clips"]) == 2
    restored = next(c for c in vs._find_track(p, "titles")["clips"] if c["id"] == clips[1]["id"])
    assert restored["start"] == 2.5 and restored["text"] == "医"  # state before move & style
    target = p["versions"][1]["id"]  # "Add title" version
    p = vs.restore_version(pid, target)
    assert len(vs._find_track(p, "titles")["clips"]) == 1
    assert p["versions"][-1]["kind"] == "restore"
    # All snapshots remain available.
    assert len(p["versions"]) >= 5
    # Invalid operations fail without changing the active version.
    with pytest.raises(vs.VideoStudioError):
        vs.edit_project(pid, [{"op": "split", "clip_id": cid, "at": 100}])


def test_proposals_validate_warn_and_price_before_any_charge():
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh")
    scene = p["plan"]["scenes"][0]
    _approve_still(p["id"], [scene["id"]])
    prop = vs.create_proposal(p["id"], "video", {"scene_id": scene["id"], "model": "MiniMax-H3-Lite",
                                                 "resolution": "480P", "duration": 8, "ratio": "16:9"})
    assert prop["status"] == "pending" and prop["cost"]["amount"] == 1.28 and prop["cost"]["currency"] == "CNY"
    text = " ".join(prop["warnings"]).lower()
    assert "lower than" in text and "scene" in text
    # Global model availability is not silently used in CN.
    with pytest.raises(vs.VideoStudioError):
        vs.create_proposal(p["id"], "video", {"scene_id": scene["id"], "model": "MiniMax-H3-MG",
                                               "resolution": "768P", "duration": 4, "ratio": "16:9"})
    # Rerun target only, copies the previous settings and warns that the old take is kept.
    vs._mutate_project(p["id"], lambda q: q["plan"]["scenes"][0].__setitem__("generation", {
        "model": "MiniMax-H3-Lite", "resolution": "480P", "duration": 8, "ratio": "16:9",
        "prompt": "previous prompt", "include_cast_refs": True, "prompt_expansion": "balanced", "generate_audio": False,
        "scene_id": scene["id"], "region": "cn"}))
    rerun = vs.create_proposal(p["id"], "rerun", {"scene_id": scene["id"], "prompt_override": "calmer room"})
    assert rerun["kind"] == "rerun" and rerun["params"]["duration"] == 8 and rerun["params"]["prompt"].startswith("calmer room")
    assert "首帧" in rerun["params"]["prompt"] and rerun["params"]["anchor_mode"] == "first_frame"
    assert rerun["params"]["keyframe_asset_id"] and rerun["params"]["keyframe_approved"] is True
    assert "scene 1 only" in " ".join(rerun["warnings"]).lower()
    # TTS uses the cast voice, exact text and currency of the selected region.
    line = scene["lines"][0]
    tts = vs.create_proposal(p["id"], "tts", {"scene_id": scene["id"], "line_id": line["id"]})
    assert tts["params"]["voice_id"] == "Chinese (Mandarin)_Warm_Girl"
    assert tts["cost"]["currency"] == "CNY" and tts["cost"]["amount"] > 0
    # Region override uses a different currency and warns.
    us_tts = vs.create_proposal(p["id"], "tts", {"scene_id": scene["id"], "line_id": line["id"], "region": "us"})
    assert us_tts["cost"]["currency"] == "USD" and any("account" in w.lower() for w in us_tts["warnings"])
    # Nothing was submitted when proposals were created.
    assert not any(j.get("task_id") for j in vs.get_project(p["id"])["jobs"])


def test_tts_and_video_jobs_with_mocked_provider_and_rerun_accept(monkeypatch, tmp_path):
    source_video = tmp_path / "source.mp4"
    source_audio = tmp_path / "voice.wav"
    _tiny_video(source_video, 3.0)
    _tiny_audio(source_audio, 2.0)
    audio_bytes = source_audio.read_bytes()
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh")
    pid = p["id"]; scene = p["plan"]["scenes"][0]

    monkeypatch.setattr(mm, "synthesize_speech", lambda *a, **k: {
        "audio": audio_bytes, "format": "mp3", "duration_ms": 2000, "usage_characters": 12, "trace_id": "t"})
    tp = vs.create_proposal(pid, "tts", {"scene_id": scene["id"], "line_id": scene["lines"][0]["id"]})
    vs.approve_proposal(pid, tp["id"])
    _wait_for(lambda: vs.get_project(pid)["proposals"][-1]["status"] in ("succeeded", "failed"))
    tdone = vs.get_project(pid)
    assert tdone["proposals"][-1]["status"] == "succeeded", tdone["proposals"][-1].get("result")
    voice_clips = vs._find_track(tdone, "voice")["clips"]
    assert len(voice_clips) == 1 and voice_clips[0]["scene_id"] == scene["id"]
    assert tdone["plan"]["scenes"][0]["lines"][0]["audio_asset_id"]
    assert tdone["accounting"]

    # First video generation runs one mocked task and auto-places a take.
    created = {"n": 0}
    def fake_create(region, payload):
        created["n"] += 1
        assert region == "cn" and payload["model"] == "MiniMax-H3-Lite" and payload["resolution"] == "480P"
        return "task_mock_%d" % created["n"]
    def fake_query(region, task_id):
        return {"id": task_id, "status": "succeeded", "duration": 3, "model": "MiniMax-H3-Lite",
                "content": {"url": "https://example.test/mock.mp4"}, "usage": {"total_seconds": 3, "output_seconds": 3}}
    def fake_download(url, dest, **kwargs):
        import shutil; shutil.copyfile(source_video, dest); return dest.stat().st_size
    monkeypatch.setattr(mm, "create_video_task", fake_create)
    monkeypatch.setattr(mm, "query_video_task", fake_query)
    monkeypatch.setattr(mm, "download_url", fake_download)
    _approve_still(pid, [scene["id"]])

    vp = vs.create_proposal(pid, "video", {"scene_id": scene["id"], "model": "MiniMax-H3-Lite", "resolution": "480P", "duration": 8, "ratio": "16:9"})
    vs.approve_proposal(pid, vp["id"])
    _wait_for(lambda: vs.get_project(pid)["proposals"][-1]["status"] in ("succeeded", "failed"))
    vdone = vs.get_project(pid)
    vprop = vdone["proposals"][-1]
    assert vprop["status"] == "succeeded", vprop.get("result")
    assert vprop["result"]["placed"] is True and vprop["result"]["asset_id"]
    vclips = [c for c in vs._find_track(vdone, "video")["clips"] if c.get("scene_id") == scene["id"]]
    assert len(vclips) == 1 and vclips[0]["asset_id"] == vprop["result"]["asset_id"]
    assert vdone["plan"]["scenes"][0]["status"] == "video_ready"
    old_clip_id = vclips[0]["id"]

    # Rerun with a changed prompt: previous take stays on the timeline, new one becomes a candidate.
    rp = vs.create_proposal(pid, "rerun", {"scene_id": scene["id"], "prompt_override": "A calmer family room, same people and light."})
    assert rp["derived_from"]["model"] == "MiniMax-H3-Lite"
    vs.approve_proposal(pid, rp["id"])
    _wait_for(lambda: vs.get_project(pid)["proposals"][-1]["status"] in ("succeeded", "failed"))
    rdone = vs.get_project(pid); rprop = rdone["proposals"][-1]
    assert rprop["status"] == "succeeded", rprop.get("result")
    assert rprop["result"]["pending_take"] is True and rprop["result"]["placed"] is False
    assert [c["id"] for c in vs._find_track(rdone, "video")["clips"] if c.get("scene_id") == scene["id"]] == [old_clip_id]
    assert created["n"] == 2
    accepted = vs.accept_take(pid, rprop["id"])
    new_clips = [c for c in vs._find_track(accepted, "video")["clips"] if c.get("scene_id") == scene["id"]]
    assert len(new_clips) == 1 and new_clips[0]["id"] != old_clip_id
    assert new_clips[0]["asset_id"] == rprop["result"]["asset_id"]
    assert accepted["proposals"][-1]["result"]["pending_take"] is False


def test_export_renders_video_titles_and_audio(tmp_path, monkeypatch):
    source_video = tmp_path / "clip.mp4"; source_audio = tmp_path / "voice.wav"; source_image = tmp_path / "poster.png"
    _tiny_video(source_video, 2.0); _tiny_audio(source_audio, 1.2)
    from PIL import Image
    Image.new("RGB", (640, 360), (35, 90, 120)).save(source_image)
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh")
    pid = p["id"]
    upv = vs.add_uploaded_asset(pid, kind="video", name="clip.mp4", data=source_video.read_bytes(), mime="video/mp4")
    upa = vs.add_uploaded_asset(pid, kind="audio", name="voice.wav", data=source_audio.read_bytes(), mime="audio/wav")
    upi = vs.add_uploaded_asset(pid, kind="image", name="poster.png", data=source_image.read_bytes(), mime="image/png")
    p = vs.edit_project(pid, [
        {"op": "add_clip", "track_id": "video", "asset_id": upv["asset"]["id"], "start": 0.0, "duration": 2.0},
        {"op": "add_clip", "track_id": "video", "asset_id": upi["asset"]["id"], "start": 2.0, "duration": 1.0},
        {"op": "add_clip", "track_id": "voice", "asset_id": upa["asset"]["id"], "start": 0.1, "duration": 1.2},
        {"op": "add_title", "start": 0.2, "duration": 1.5, "text": "医 · 汉字里的故事"},
    ], label="Build export test")
    result = vs.export_project(pid)
    export = result["export"]
    assert export and export["kind"] == "export" and export["bytes"] > 2000
    info = video_media.probe_media(vs.resolve_asset_path(pid, export["id"]))
    assert info["has_video"] and info["has_audio"] and abs(info["duration"] - 3.0) < 0.25
    assert info["width"] == 1920 and info["height"] == 1080
    assert any(v["kind"] == "export" for v in result["project"]["versions"])


def test_director_tools_only_propose_and_ask_multiple_choice(monkeypatch):
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh")
    pid = p["id"]; scene = p["plan"]["scenes"][0]
    calls = {"n": 0}
    def fake_complete(messages, **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            tc = SimpleNamespace(id="call_1", function=SimpleNamespace(name="ask_user",
                arguments=json.dumps({"question": "Which tone should the narrator use?",
                    "options": [{"label": "Warm parent", "description": "Conversational"}, {"label": "Formal teacher", "description": "Structured"}]}, ensure_ascii=False)))
            msg = SimpleNamespace(content="", tool_calls=[tc])
            return SimpleNamespace(choices=[SimpleNamespace(message=msg)], usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5, total_tokens=15))
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="Which tone would you like?", tool_calls=None))], usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5, total_tokens=15))
    monkeypatch.setattr(video_director, "_complete_checked", fake_complete)
    data = video_director.chat(pid, "The daughter sounds a bit too old. Can you fix her voice?")
    last = data["chat"][-1]
    assert last["meta"]["kind"] == "questions" and len(last["meta"]["questions"][0]["options"]) == 2
    assert not data["proposals"]  # ambiguous request never created a paid proposal
    # A direct proposal tool creates only a pending card; MiniMax creation is never called.
    _approve_still(pid, [scene["id"]])
    called = {"create": 0}
    monkeypatch.setattr(mm, "create_video_task", lambda *a, **k: called.__setitem__("create", called["create"] + 1))
    tc = SimpleNamespace(id="call_2", function=SimpleNamespace(name="propose_video",
        arguments=json.dumps({"scene_id": scene["id"], "model": "MiniMax-H3-Lite", "resolution": "480P", "duration": 8, "ratio": "16:9", "prompt": "Same family room, exact same framing.", "rerun": True})))
    monkeypatch.setattr(video_director, "_complete_checked", lambda messages, **kw: (
        SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="Please approve the rerun card.", tool_calls=None))], usage=None)
        if "tool" in [m.get("role") for m in messages] else
        SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="", tool_calls=[tc]))], usage=None)))
    data = video_director.chat(pid, "Rerun scene 1 with the same framing; keep everything else unchanged.")
    assert data["proposals"] and data["proposals"][-1]["kind"] == "rerun"
    assert data["proposals"][-1]["status"] == "pending"
    assert called["create"] == 0


def test_format_preview_warns_and_marks_pending_cards_stale():
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh")
    pid = p["id"]
    vs.create_proposal(pid, "tts", {"scene_id": p["plan"]["scenes"][0]["id"], "line_id": p["plan"]["scenes"][0]["lines"][0]["id"]})
    preview = vs.preview_format_change(vs.get_project(pid), {"width": 1280, "height": 720, "fps": 24})
    assert preview["format"] == {"width": 1280, "height": 720, "fps": 24}
    text = " ".join(preview["warnings"]).lower()
    assert "shrinks" in text and "frame rate" in text and "pending" in text
    updated = vs.set_project_format(pid, {"width": 1280, "height": 720, "fps": 24})
    assert updated["format"]["width"] == 1280 and updated["format"]["fps"] == 24
    assert all(x["status"] != "pending" for x in updated["proposals"])
    assert updated["versions"][-1]["label"].startswith("Changed format")


def test_voice_clone_job_and_expiry_tracking(monkeypatch, tmp_path):
    sample = tmp_path / "sample.wav"; _tiny_audio(sample, 12.0)  # duration > 10s for cloning validation
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh"); pid = p["id"]
    up = vs.add_uploaded_asset(pid, kind="voice_sample", name="sample.wav", data=sample.read_bytes(), mime="audio/wav")
    monkeypatch.setattr(mm, "upload_file", lambda region, path, **kw: {"file_id": 123, "purpose": kw.get("purpose", "voice_clone")})
    monkeypatch.setattr(mm, "clone_voice", lambda region, **kw: {"demo_audio": "", "extra_info": {}, "voice_id": kw["voice_id"]})
    with pytest.raises(vs.VideoStudioError):
        vs.create_proposal(pid, "clone_voice", {"sample_asset_id": up["asset"]["id"], "name": "Dad", "consent": False})
    prop = vs.create_proposal(pid, "clone_voice", {"sample_asset_id": up["asset"]["id"], "name": "Dad clone", "consent": True, "cast_id": "father"})
    assert prop["kind"] == "clone_voice" and prop["params"]["consent"] is True
    vs.approve_proposal(pid, prop["id"])
    _wait_for(lambda: vs.get_project(pid)["proposals"][-1]["status"] in ("succeeded", "failed"))
    done = vs.get_project(pid)
    assert done["proposals"][-1]["status"] == "succeeded", done["proposals"][-1].get("result")
    clone = [v for v in vs.list_voices("cn")["cloned"] if v["name"] == "Dad clone"][0]
    assert clone["provider_voice_id"].startswith("KFW_") and clone["expires_at"]
    assert vs._cast_for(done, "father")["voice_id"] == clone["provider_voice_id"]


def _project_with_previous_clip(tmp_path):
    source = tmp_path / "previous.mp4"
    _tiny_video(source, 3.0)
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh")
    pid = p["id"]
    up = vs.add_uploaded_asset(pid, kind="video", name="previous.mp4", data=source.read_bytes(), mime="video/mp4")
    aid = up["asset"]["id"]
    vs.edit_project(pid, [{"op": "add_clip", "track_id": "video", "asset_id": aid, "start": 0.0,
                           "duration": 3.0, "scene_id": "sce_01"}], label="Seed previous scene clip")
    def mark(project):
        scene = vs._scene_for(project, "sce_01")
        scene["video_asset_ids"] = [aid]
        scene["active_video_asset_id"] = aid
        scene["status"] = "video_ready"
        scene["generation"] = {"model": "MiniMax-H3-Lite", "resolution": "480P", "duration": 3,
                               "ratio": "16:9", "prompt": "previous shot", "base_prompt": "previous shot",
                               "scene_id": "sce_01"}
    vs._mutate_project(pid, mark)
    return pid, aid


def test_continuity_flash_selects_previous_frames_and_attaches_them(monkeypatch, tmp_path):
    pid, previous_asset_id = _project_with_previous_clip(tmp_path)
    seen = {"calls": 0, "image_blocks": 0, "minimax_calls": 0}
    def fake_create(client, kwargs, max_attempts=1):
        seen["calls"] += 1
        content = kwargs["messages"][1]["content"]
        seen["image_blocks"] = sum(1 for block in content if block.get("type") == "image_url")
        reply = {"selected": [{"id": "c1", "reason": "clearest latest view of the room", "covers": ["daughter", "living room"]},
                              {"id": "c0", "reason": "clear face and clothing", "covers": ["daughter"]}],
                 "prompt_addendum": "Keep the same daughter, father, blue romper, cream sweater and warm living room as shown in reference images 1-2.",
                 "notes": ["Use the ending arrangement of Scene 1."]}
        msg = SimpleNamespace(content=json.dumps(reply, ensure_ascii=False), tool_calls=None)
        return SimpleNamespace(choices=[SimpleNamespace(message=msg)], usage=None)
    monkeypatch.setattr(video_continuity, "_create_compatible", fake_create)
    monkeypatch.setattr(mm, "create_video_task", lambda *a, **k: seen.__setitem__("minimax_calls", seen["minimax_calls"] + 1))
    base = "The daughter nods beside her little brother in the warm living room."
    still_id = _approve_still(pid, ["sce_02"], mode="reference")
    prop = vs.create_proposal(pid, "video", {"scene_id": "sce_02", "model": "MiniMax-H3-Lite", "resolution": "480P",
                                             "duration": 8, "ratio": "16:9", "prompt": base, "use_continuity": True})
    assert seen["calls"] == 1 and seen["image_blocks"] == 2 and seen["minimax_calls"] == 0
    params = prop["params"]
    assert params["base_prompt"] == base and params["prompt"].startswith(base)
    assert "reference images 1-2" in params["prompt"]
    assert len(params["continuity_refs"]) == 2
    assert [r["source_scene_index"] for r in params["continuity_refs"]] == [1, 1]
    assert "结尾参考帧" in params["continuity_refs"][0]["label"]
    assert "中段参考帧" in params["continuity_refs"][1]["label"]
    assert prop["notes"] and any("DeepSeek Flash" in n for n in prop["notes"])
    assert params["continuity_review"]["mode"] == "flash"
    # The selected frames are stored as reusable reference images, from the previous clip.
    project = vs.get_project(pid)
    cont_assets = [a for a in project["assets"] if a.get("role") == "continuity_ref"]
    assert len(cont_assets) == 2
    assert all(a["provenance"]["source_asset_id"] == previous_asset_id for a in cont_assets)
    assert all(vs.resolve_asset_path(pid, a["id"]).is_file() for a in cont_assets)
    # Building the actual MiniMax request places continuity frames first as reference images.
    payload = vs._build_video_payload(project, params)
    content = payload["content"]
    assert content[0]["type"] == "text" and content[0]["text"] == params["prompt"]
    assert [c["type"] for c in content[1:]] == ["image_url", "image_url", "image_url"]
    assert [c["role"] for c in content[1:]] == ["reference_image", "reference_image", "reference_image"]
    assert content[1]["image_url"]["url"].startswith("data:image/jpeg;base64,")
    assert params["keyframe_asset_id"] == still_id and ("reference image 3" in params["prompt"].lower() or "第 3 张参考图" in params["prompt"])
    assert len(content) - 1 <= 9


def test_continuity_falls_back_when_flash_is_unavailable_and_can_be_opted_out(monkeypatch, tmp_path):
    pid, _aid = _project_with_previous_clip(tmp_path)
    def broken_flash(*args, **kwargs):
        raise RuntimeError("Flash temporarily unavailable")
    monkeypatch.setattr(video_continuity, "_call_flash", broken_flash)
    base = "Dad sits down beside the daughter."
    _approve_still(pid, ["sce_02"], mode="reference")
    prop = vs.create_proposal(pid, "video", {"scene_id": "sce_02", "model": "MiniMax-H3-Lite", "resolution": "480P",
                                             "duration": 8, "ratio": "16:9", "prompt": base, "use_continuity": True})
    params = prop["params"]
    assert len(params["continuity_refs"]) == 2
    assert params["continuity_review"]["mode"] == "fallback"
    assert "结尾参考帧" in params["continuity_refs"][0]["label"]  # ending frame comes first in fallback order
    assert "中段参考帧" in params["continuity_refs"][1]["label"]
    assert any("Flash continuity review was unavailable" in w for w in prop["warnings"])
    assert any("fallback" in n.lower() or "回退" in n for n in prop["notes"])
    assert params["prompt"].startswith(base) and ("Reference images 1 onward" in params["prompt"] or "参考图 1 起" in params["prompt"])
    # Opting out must not call continuity preparation or attach previous-scene frames.
    def should_not_run(*args, **kwargs):
        raise AssertionError("prepare_continuity should not run when use_continuity is false")
    monkeypatch.setattr(video_continuity, "prepare_continuity", should_not_run)
    plain = vs.create_proposal(pid, "video", {"scene_id": "sce_02", "model": "MiniMax-H3-Lite", "resolution": "480P",
                                               "duration": 8, "ratio": "16:9", "prompt": "Plain scene 2 prompt.",
                                               "use_continuity": False})
    assert plain["params"]["continuity_refs"] == []
    assert plain["params"]["prompt"].startswith("Plain scene 2 prompt.")
    assert "已确认参考图" in plain["params"]["prompt"] or "CONFIRMED REFERENCE PICTURE" in plain["params"]["prompt"]
    assert plain["params"]["use_continuity"] is False


def test_download_url_retries_transient_504_but_not_403(monkeypatch, tmp_path):
    class FakeResponse:
        def __init__(self, status, payload=b""):
            self.status_code = status; self._payload = payload; self.closed = False
        def iter_content(self, chunk_size=1024):
            if self._payload: yield self._payload
        def close(self): self.closed = True
    calls = {"n": 0}
    def fake_get(url, **kwargs):
        calls["n"] += 1
        return FakeResponse(504) if calls["n"] == 1 else FakeResponse(200, b"downloaded-image-bytes")
    monkeypatch.setattr(mm.requests, "get", fake_get)
    monkeypatch.setattr(mm.time, "sleep", lambda _s: None)
    dest = tmp_path / "file.png"
    assert mm.download_url("https://cdn.example/file.png", dest, attempts=3, backoff_seconds=0.01) == len(b"downloaded-image-bytes")
    assert dest.read_bytes() == b"downloaded-image-bytes" and calls["n"] == 2
    # A 403 is not retried (no point hammering an expired/forbidden URL).
    calls["n"] = 0
    monkeypatch.setattr(mm.requests, "get", lambda url, **kw: (calls.__setitem__("n", calls["n"] + 1) or FakeResponse(403)))
    with pytest.raises(mm.MinimaxError) as exc:
        mm.download_url("https://cdn.example/forbidden.png", tmp_path / "x.png", attempts=3, backoff_seconds=0.01)
    assert exc.value.status == 403 and calls["n"] == 1


def test_image_download_failure_keeps_paid_url_and_retries_download_only(monkeypatch, tmp_path):
    from PIL import Image
    png_path = tmp_path / "tiny.png"; Image.new("RGB", (320, 180), (120, 80, 40)).save(png_path)
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh")
    pid = p["id"]; scene = p["plan"]["scenes"][0]
    counts = {"generate": 0, "download": 0}
    def fake_generate(region, **kw):
        counts["generate"] += 1
        return {"url": "https://cdn.example/generated.png", "size": "1024x1024", "revised_prompt": "revised",
                "usage": {"generated_images": 1, "total_tokens": 1234}, "request_id": "req_img_1",
                "model": "MiniMax-H3-Image", "region": region}
    def fake_download(url, dest, **kw):
        counts["download"] += 1
        assert url == "https://cdn.example/generated.png"
        if counts["download"] == 1:
            raise mm.MinimaxError("Generated file download failed (HTTP 504).", kind="provider", status=504)
        import shutil; shutil.copyfile(png_path, dest); return dest.stat().st_size
    monkeypatch.setattr(mm, "generate_image", fake_generate)
    monkeypatch.setattr(mm, "download_url", fake_download)
    prop = vs.create_proposal(pid, "image", {"scene_id": scene["id"], "prompt": "A warm living room keyframe.",
                                             "model": "MiniMax-H3-Image", "area": "1K", "aspect_ratio": "16:9"})
    vs.approve_proposal(pid, prop["id"])
    _wait_for(lambda: vs.get_project(pid)["proposals"][-1]["status"] in ("failed", "succeeded"))
    failed = vs.get_project(pid)
    fp = failed["proposals"][-1]; fj = failed["jobs"][-1]
    assert fp["status"] == "failed" and fp["result"]["retryable_download"] is True
    assert fp["result"]["provider_url"] == "https://cdn.example/generated.png"
    assert fj["provider_result"]["request_id"] == "req_img_1" and counts["generate"] == 1
    assert not any(a.get("kind") == "image" for a in failed["assets"])
    # The paid generation is recorded once, even while the file download is pending.
    assert sum(1 for a in failed["accounting"] if a.get("proposal_id") == prop["id"]) == 1
    # Retrying resolves the saved URL without invoking generate_image again.
    retried = vs.retry_image_download(pid, prop["id"])
    assert retried["proposals"][-1]["status"] == "running"
    _wait_for(lambda: vs.get_project(pid)["proposals"][-1]["status"] in ("succeeded", "failed"))
    done = vs.get_project(pid)
    dp = done["proposals"][-1]; dj = done["jobs"][-1]
    assert dp["status"] == "succeeded" and dj["status"] == "succeeded", dp.get("result")
    assert counts["generate"] == 1 and counts["download"] == 2
    assert dp["result"]["asset_id"]
    assert done["plan"]["scenes"][0]["keyframe_asset_id"] == dp["result"]["asset_id"]
    assert vs.resolve_asset_path(pid, dp["result"]["asset_id"]).is_file()
    assert sum(1 for a in done["accounting"] if a.get("proposal_id") == prop["id"]) == 1


def test_old_failed_image_without_saved_url_asks_for_fresh_card(monkeypatch):
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh"); pid = p["id"]
    prop = vs.create_proposal(pid, "image", {"scene_id": "sce_01", "prompt": "keyframe", "area": "1K"})
    def fail_download(url, dest, **kw):
        raise mm.MinimaxError("Generated file download failed (HTTP 504).", kind="provider", status=504)
    monkeypatch.setattr(mm, "generate_image", lambda *a, **k: {"url": "https://cdn.example/x.png", "usage": {}})
    monkeypatch.setattr(mm, "download_url", fail_download)
    vs.approve_proposal(pid, prop["id"])
    _wait_for(lambda: vs.get_project(pid)["proposals"][-1]["status"] == "failed")
    # Simulate an old failure record created before provider URLs were persisted.
    def erase_urls(project):
        job = next(j for j in project["jobs"] if j.get("proposal_id") == prop["id"])
        job.pop("provider_url", None); job.pop("provider_result", None)
    vs._mutate_project(pid, erase_urls)
    with pytest.raises(vs.VideoStudioError) as exc:
        vs.retry_image_download(pid, prop["id"])
    assert "download URL" in exc.value.message and "fresh keyframe" in exc.value.message


def _tiny_jpg(path: Path) -> None:
    from PIL import Image
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (320, 180), (95, 125, 155)).save(path, format="JPEG")


def test_batch_keyframes_then_parallel_preview_then_upgrade(monkeypatch, tmp_path):
    work = tmp_path / "batch_media"; work.mkdir()
    jpg = work / "still.jpg"; _tiny_jpg(jpg)
    mp4 = work / "clip.mp4"; _tiny_video(mp4, 2.0)
    jpg_bytes = jpg.read_bytes(); mp4_bytes = mp4.read_bytes()
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh")
    pid = p["id"]; scenes = p["plan"]["scenes"]; n = len(scenes)
    assert n >= 3
    img = {"generate": 0, "edit": 0, "edit_refs": []}
    def fake_generate(region, **kw):
        img["generate"] += 1
        return {"url": "https://cdn.example/generated_%d.jpg" % img["generate"], "size": "1280x720",
                "revised_prompt": "key image", "usage": {"generated_images": 1}, "request_id": "img_%d" % img["generate"]}
    def fake_edit(region, **kw):
        img["edit"] += 1; img["edit_refs"].append(list(kw.get("images") or []))
        return {"url": "https://cdn.example/edited_%d.jpg" % img["edit"], "size": "1280x720",
                "revised_prompt": "key image edited", "usage": {"generated_images": 1}, "request_id": "edit_%d" % img["edit"]}
    def fake_download(url, dest, **kw):
        data = jpg_bytes if Path(dest).suffix.lower() in (".jpg", ".jpeg", ".png") else mp4_bytes
        Path(dest).write_bytes(data); return len(data)
    monkeypatch.setattr(mm, "generate_image", fake_generate)
    monkeypatch.setattr(mm, "edit_image", fake_edit)
    monkeypatch.setattr(mm, "download_url", fake_download)

    key_prop = vs.create_proposal(pid, "batch_keyframes", {"source": "ui"})
    assert key_prop["kind"] == "batch_keyframes" and len(key_prop["params"]["items"]) == n
    assert key_prop["cost"]["amount"] == pytest.approx(0.18 * n, abs=0.001)
    vs.approve_proposal(pid, key_prop["id"])
    _wait_for(lambda: vs.get_project(pid)["proposals"][-1]["status"] in ("succeeded", "failed"))
    done = vs.get_project(pid); kp = done["proposals"][-1]
    assert kp["status"] == "succeeded", kp.get("result")
    assert img["generate"] == 1 and img["edit"] == n - 1
    assert all(refs and refs[0].startswith("data:image/") for refs in img["edit_refs"])
    assert all(s.get("keyframe_asset_id") for s in done["plan"]["scenes"])
    assert len([a for a in done["assets"] if a.get("kind") == "image"]) == n
    assert len([a for a in done["accounting"] if a.get("kind") == "batch_keyframes"]) == 1

    seen = {"active": 0, "max_active": 0, "creates": 0, "payloads": []}
    lock = threading.Lock()
    def fake_create(region, payload):
        with lock:
            seen["creates"] += 1; seen["active"] += 1
            seen["max_active"] = max(seen["max_active"], seen["active"])
            tid = "batch_task_%d" % seen["creates"]
            seen["payloads"].append(copy.deepcopy(payload))
        time.sleep(0.08)
        with lock:
            seen["active"] -= 1
        return tid
    def fake_query(region, task_id):
        return {"status": "succeeded", "content": {"url": "https://cdn.example/%s.mp4" % task_id},
                "usage": {"total_seconds": 4}, "model": "test"}
    _approve_still(pid, [s["id"] for s in scenes])
    import copy
    monkeypatch.setattr(mm, "create_video_task", fake_create)
    monkeypatch.setattr(mm, "query_video_task", fake_query)
    monkeypatch.delenv("KFW_VIDEO_BATCH_CONCURRENCY", raising=False)

    prev_prop = vs.create_proposal(pid, "batch_video_preview", {"source": "ui"})
    assert prev_prop["kind"] == "batch_video_preview"
    assert prev_prop["params"]["model"] == "MiniMax-H3-Lite" and prev_prop["params"]["resolution"] == "480P"
    assert len(prev_prop["params"]["items"]) == n
    assert all(it["first_frame_asset_id"] for it in prev_prop["params"]["items"])
    assert all("首帧" in it["prompt"] or "first-frame" in it["prompt"] for it in prev_prop["params"]["items"])
    assert prev_prop["cost"]["amount"] > 0
    vs.approve_proposal(pid, prev_prop["id"])
    _wait_for(lambda: vs.get_project(pid)["proposals"][-1]["status"] in ("succeeded", "failed"), timeout=15)
    done = vs.get_project(pid); pp = done["proposals"][-1]
    assert pp["status"] == "succeeded", pp.get("result")
    assert seen["creates"] == n and seen["max_active"] >= 2
    assert all(p["model"] == "MiniMax-H3-Lite" and p["resolution"] == "480P" for p in seen["payloads"])
    assert all(p["content"][1]["role"] == "first_frame" for p in seen["payloads"])
    assert all(c["role"] == "first_frame" for p in seen["payloads"] for c in p["content"][1:])
    assert all(s.get("quality_tier") == "preview" for s in done["plan"]["scenes"])
    vtrack = next(t for t in done["timeline"]["tracks"] if t["type"] == "video")
    assert len([c for c in vtrack["clips"] if c.get("scene_id")]) == n
    assert len(done["accounting"]) == 2
    preview_assets = [a for a in done["assets"] if a.get("kind") == "video"]
    assert len(preview_assets) == n
    # Upgrade all clips with a better model.
    seen["active"] = 0; seen["max_active"] = 0; seen["creates"] = 0; seen["payloads"] = []
    up_prop = vs.create_proposal(pid, "batch_video_upgrade", {"model": "MiniMax-H3", "resolution": "768P", "source": "ui"})
    assert up_prop["kind"] == "batch_video_upgrade"
    assert all(it["model"] == "MiniMax-H3" and it["resolution"] == "768P" for it in up_prop["params"]["items"])
    assert all(it["base_prompt"] and "首帧" not in it["base_prompt"] for it in up_prop["params"]["items"])
    assert up_prop["cost"]["amount"] > prev_prop["cost"]["amount"]
    vs.approve_proposal(pid, up_prop["id"])
    _wait_for(lambda: vs.get_project(pid)["proposals"][-1]["status"] in ("succeeded", "failed"), timeout=15)
    done = vs.get_project(pid); up = done["proposals"][-1]
    assert up["status"] == "succeeded", up.get("result")
    assert seen["creates"] == n and seen["max_active"] >= 2
    assert all(s.get("quality_tier") == "final" for s in done["plan"]["scenes"])
    assert all(s["generation"]["model"] == "MiniMax-H3" and s["generation"]["resolution"] == "768P" for s in done["plan"]["scenes"])
    assert all(len(s["video_asset_ids"]) == 2 for s in done["plan"]["scenes"])
    vtrack = next(t for t in done["timeline"]["tracks"] if t["type"] == "video")
    active_ids = {c["scene_id"]: c["asset_id"] for c in vtrack["clips"] if c.get("scene_id")}
    assert all(active_ids[s["id"]] == s["active_video_asset_id"] for s in done["plan"]["scenes"])
    assert len(done["accounting"]) == 3 and len(done["versions"]) >= 4


def test_batch_video_requires_key_images_and_preview_before_upgrade(tmp_path):
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh"); pid = p["id"]
    with pytest.raises(vs.VideoStudioError) as e1:
        vs.create_proposal(pid, "batch_video_preview", {})
    assert "still lookbook" in e1.value.message.lower()


def test_batch_video_resume_polls_saved_task_and_does_not_resubmit_it(monkeypatch, tmp_path):
    jpg = tmp_path / "kf.jpg"; _tiny_jpg(jpg)
    mp4 = tmp_path / "clip.mp4"; _tiny_video(mp4, 2.0)
    mp4_bytes = mp4.read_bytes()
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh"); pid = p["id"]
    img = vs.add_uploaded_asset(pid, kind="image", name="key.jpg", data=jpg.read_bytes(), mime="image/jpeg")
    def seed(project):
        for s in project["plan"]["scenes"]:
            s["keyframe_asset_id"] = img["asset"]["id"]; s["keyframe_approved_asset_id"] = img["asset"]["id"]
            s["keyframe_status"] = "approved"; s["keyframe_candidates"] = [img["asset"]["id"]]
    vs._mutate_project(pid, seed)
    # Create the batch proposal and job without starting its normal worker thread.
    monkeypatch.setattr(vs, "_spawn_job_thread", lambda *a, **k: None)
    prop = vs.create_proposal(pid, "batch_video_preview", {})
    vs.approve_proposal(pid, prop["id"])
    project = vs.get_project(pid)
    job = next(j for j in project["jobs"] if j.get("proposal_id") == prop["id"])
    # Simulate a previous server process that persisted one task id and died;
    # the rest are still safely queued (no create POST was sent for them).
    def mark_one(project):
        j = next(x for x in project["jobs"] if x["id"] == job["id"])
        j["items"][0]["status"] = "running"; j["items"][0]["task_id"] = "already_submitted_1"
    vs._mutate_project(pid, mark_one)
    created = []
    def fake_create(region, payload):
        tid = "new_task_%d" % len(created); created.append(tid); return tid
    def fake_query(region, task_id):
        return {"status": "succeeded", "content": {"url": "https://cdn.example/%s.mp4" % task_id},
                "usage": {"total_seconds": 4}, "model": "test"}
    monkeypatch.setattr(mm, "create_video_task", fake_create)
    monkeypatch.setattr(mm, "query_video_task", fake_query)
    monkeypatch.setattr(mm, "download_url", lambda url, dest, **kw: (Path(dest).write_bytes(mp4_bytes), Path(dest).stat().st_size)[1])
    n = len(project["plan"]["scenes"])
    vs._run_batch_video_job(pid, job["id"], resume=True)
    done = vs.get_project(pid)
    jdone = next(j for j in done["jobs"] if j["id"] == job["id"])
    assert jdone["status"] == "succeeded" and done["proposals"][-1]["status"] == "succeeded"
    # The pre-existing task was polled and downloaded, never submitted again.
    assert len(created) == n - 1 and "already_submitted_1" not in created
    assert jdone["items"][0]["task_id"] == "already_submitted_1"
    assert all(it["status"] == "succeeded" for it in jdone["items"])
    assert all(s.get("quality_tier") == "preview" for s in done["plan"]["scenes"])


def test_batch_workflow_keeps_existing_final_clips(monkeypatch, tmp_path):
    jpg = tmp_path / "kf.jpg"; _tiny_jpg(jpg)
    mp4 = tmp_path / "clip.mp4"; _tiny_video(mp4, 2.0); mp4_bytes = mp4.read_bytes()
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh"); pid = p["id"]
    img = vs.add_uploaded_asset(pid, kind="image", name="key.jpg", data=jpg.read_bytes(), mime="image/jpeg")
    n = len(p["plan"]["scenes"])
    def seed(project):
        first = project["plan"]["scenes"][0]
        first["generation"] = {"model": "MiniMax-H3", "resolution": "768P", "duration": 9,
                               "base_prompt": "existing final shot", "prompt": "existing final shot"}
        first["video_asset_ids"] = ["ast_existing_final"]; first["active_video_asset_id"] = "ast_existing_final"
        for s in project["plan"]["scenes"][1:]:
            s["keyframe_asset_id"] = img["asset"]["id"]; s["keyframe_approved_asset_id"] = img["asset"]["id"]
            s["keyframe_status"] = "approved"; s["keyframe_candidates"] = [img["asset"]["id"]]
    vs._mutate_project(pid, seed)
    monkeypatch.setattr(mm, "generate_image", lambda *a, **k: {"url": "https://cdn.example/unused.jpg", "usage": {}})
    monkeypatch.setattr(mm, "edit_image", lambda *a, **k: {"url": "https://cdn.example/unused.jpg", "usage": {}})
    seen = []
    def fake_create(region, payload):
        seen.append(payload); return "task_%d" % len(seen)
    monkeypatch.setattr(mm, "create_video_task", fake_create)
    monkeypatch.setattr(mm, "query_video_task", lambda region, task_id: {"status": "succeeded", "content": {"url": "https://cdn.example/%s.mp4" % task_id}, "usage": {"total_seconds": 4}})
    monkeypatch.setattr(mm, "download_url", lambda url, dest, **kw: (Path(dest).write_bytes(mp4_bytes), Path(dest).stat().st_size)[1])
    prev = vs.create_proposal(pid, "batch_video_preview", {})
    assert len(prev["params"]["items"]) == n - 1
    assert all(it["scene_id"] != "sce_01" for it in prev["params"]["items"])
    assert not any("Existing clips for scene(s)" in w for w in prev["warnings"])
    vs.approve_proposal(pid, prev["id"])
    _wait_for(lambda: vs.get_project(pid)["proposals"][-1]["status"] in ("succeeded", "failed"), timeout=15)
    done = vs.get_project(pid)
    assert done["proposals"][-1]["status"] == "succeeded", done["proposals"][-1].get("result")
    first = done["plan"]["scenes"][0]
    assert first["video_asset_ids"] == ["ast_existing_final"] and first.get("quality_tier") is None
    assert all(s.get("quality_tier") == "preview" for s in done["plan"]["scenes"][1:])
    assert len(seen) == n - 1
    seen.clear()
    up = vs.create_proposal(pid, "batch_video_upgrade", {"model": "MiniMax-H3", "resolution": "768P"})
    assert len(up["params"]["items"]) == n - 1 and all(it["scene_id"] != "sce_01" for it in up["params"]["items"])
    assert up["cost"]["amount"] < 45.0
    vs.approve_proposal(pid, up["id"])
    _wait_for(lambda: vs.get_project(pid)["proposals"][-1]["status"] in ("succeeded", "failed"), timeout=15)
    done = vs.get_project(pid)
    assert done["proposals"][-1]["status"] == "succeeded", done["proposals"][-1].get("result")
    first = done["plan"]["scenes"][0]
    assert first["video_asset_ids"] == ["ast_existing_final"] and first.get("quality_tier") is None
    assert all(s.get("quality_tier") == "final" for s in done["plan"]["scenes"][1:])
    assert len(seen) == n - 1
