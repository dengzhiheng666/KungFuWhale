# -*- coding: utf-8 -*-
"""Offline tests for the local Manim vector-animation tool in Video Studio."""
from __future__ import annotations

import copy
import json
import subprocess
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

import video_director
import video_manim
import video_media
import video_minimax as mm
import video_studio as vs


FORMULA_SPEC = {
    "title": "Derivative · vector note",
    "theme": "midnight",
    "beats": [
        {"kind": "title", "text": "Seeing the derivative", "subtitle": "From secant to tangent", "kicker": "CALCULUS", "weight": 0.8},
        {"kind": "formula", "heading": "The derivative", "label": "DEFINITION",
         "tex": r"f'(x)=\lim_{h\to 0}\frac{f(x+h)-f(x)}{h}",
         "note": "The slope of the tangent at x.", "weight": 1.2},
    ],
}

FAKE_RUNTIME = {
    "available": True, "engine": "Manim Community", "manim_installed": True, "manim_version": "test",
    "font": "Test Font", "missing": [], "install_hint": "", "free": True, "max_beats": video_manim.MAX_BEATS,
    "draft_long_edge": video_manim.DRAFT_LONG_EDGE,
    "themes": [{"id": k, "label": v["label"]} for k, v in video_manim.THEMES.items()],
    "kinds": [{"id": k, "label": v} for k, v in video_manim.KINDS.items()],
}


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


def _wait_for(predicate, timeout=10.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.04)
    raise AssertionError("condition was not met before timeout")


def _tiny_jpg(path: Path) -> None:
    from PIL import Image
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (320, 180), (95, 125, 155)).save(path, format="JPEG")


def _fake_render(spec, out_path, *, duration_sec, width, height, fps, scene_title="", timeout=None):
    """Fast real MP4 with the same output contract as video_manim.render_scene."""
    out_path = Path(out_path); out_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [video_media.ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y",
           "-f", "lavfi", "-i", "color=c=0x285f78:s=%dx%d:r=%d:d=%.3f" % (width, height, fps, duration_sec),
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-an", str(out_path)]
    subprocess.run(cmd, check=True, capture_output=True)
    return {"path": str(out_path), "width": width, "height": height, "fps": fps, "duration": float(duration_sec),
            "bytes": out_path.stat().st_size, "render_seconds": 0.05, "engine": "manim",
            "manim_version": "test", "theme": "midnight", "font": "Test Font",
            "beats": len(spec.get("beats") or [])}


def test_validator_is_declarative_and_rejects_code_and_bad_plots():
    assert video_manim.validate_spec(FORMULA_SPEC, 10) == []
    normalized = video_manim.normalize_spec({
        **FORMULA_SPEC, "theme": "does-not-exist", "python": "import os; os.system('bad')",
        "beats": [{**FORMULA_SPEC["beats"][0], "code": "print('bad')"}, FORMULA_SPEC["beats"][1]],
    })
    assert normalized["theme"] == "midnight"
    assert "python" not in normalized and "code" not in normalized["beats"][0]
    assert "code" not in video_manim._scene_source(normalized, width=640, height=360, fps=24, duration=5.0, font="Test")
    tricky = video_manim.normalize_spec({
        "title": "tokens stay literal", "theme": "midnight",
        "beats": [{"kind": "title", "text": "__FONT_FAMILY__ and __WIDTH__ and __SPEC_JSON__"}],
    })
    source = video_manim._scene_source(tricky, width=640, height=360, fps=24, duration=4.0, font="Test")
    assert '"__FONT_FAMILY__ and __WIDTH__ and __SPEC_JSON__"' in source
    assert source.count("__FONT_FAMILY__") == 1

    bad_fn = {"beats": [{"kind": "plot", "function": "__import__('os').system('whoami')"}]}
    errors = video_manim.validate_spec(bad_fn)
    assert errors and "function can use only" in errors[0].lower()
    assert video_manim.validate_spec({"beats": [{"kind": "run_python", "code": "1+1"}]})
    assert video_manim.validate_spec({"beats": [{"kind": "formula", "tex": ""}]})
    assert video_manim.validate_spec({"beats": [{"kind": "title", "text": "x"}] * 9})
    dense = {"beats": [{"kind": "title", "text": "x"}] * 3}
    assert any("too dense" in e.lower() for e in video_manim.validate_spec(dense, 1.5))
    good_plot = {"beats": [{"kind": "plot", "function": "x**2", "x_min": -2, "x_max": 2}]}
    assert video_manim.validate_spec(good_plot, 5) == []
    p = video_manim.normalize_spec(good_plot)["beats"][0]
    assert p["x_min"] == -2 and p["x_max"] == 2 and p["y_max"] > p["y_min"]
    assert video_manim._check_expression("sin(x)+sqrt(1-x**2)")[0]
    assert not video_manim._check_expression("__import__('os')")[0]
    glyph_spec = {"title": "字形演变", "theme": "paper", "beats": [{"kind": "glyph_evolution", "heading": "一路走来", "stages": [
        {"image": "oracle-yi", "label": "甲骨文 · 医", "note": "箭与容器"}, {"image": "seal-yi", "label": "小篆 · 医"},
        {"glyph": "医", "label": "今 · 医"}]}]}
    assert video_manim.validate_spec(glyph_spec, 10) == []
    bad_image = copy.deepcopy(glyph_spec); bad_image["beats"][0]["stages"][0]["image"] = "C:/Windows/win.ini"
    assert any("unknown image" in e for e in video_manim.validate_spec(bad_image))
    missing = copy.deepcopy(glyph_spec); missing["beats"][0]["stages"][0].pop("image")
    assert any("needs `glyph` or a bundled `image`" in e for e in video_manim.validate_spec(missing))


def test_math_template_is_manim_native_and_quote_excludes_paid_batches():
    p = vs.create_project(template_id="builtin-edu-math", region="cn", lang="zh")
    pid = p["id"]; scenes = p["plan"]["scenes"]
    assert len(scenes) == 6 and all(vs._scene_uses_manim(s) for s in scenes)
    for s in scenes:
        assert s["visual_mode"] == "manim" and s["manim"].get("beats")
        assert video_manim.validate_spec(s["manim"], s["duration_sec"]) == []
    q = p["quote"]
    assert q["manim_scene_count"] == len(scenes)
    items = {it["id"]: it for it in q["items"]}
    assert items["video-full"]["amount"] == 0 and items["video-preview"]["amount"] == 0
    assert items["images"]["amount"] == 0 and items["manim-free"]["amount"] == 0
    assert q["total_amount"] > 0 and q["manim_savings"]["amount"] > 0
    assert all(s.get("visual_mode") == "manim" for s in p["plan"]["scenes"])
    with pytest.raises(vs.VideoStudioError) as e1:
        vs.create_proposal(pid, "batch_keyframes", {})
    assert "manim" in e1.value.message.lower() or "paid key images" in e1.value.message.lower()
    with pytest.raises(vs.VideoStudioError) as e2:
        vs.create_proposal(pid, "batch_video_preview", {})
    assert "manim" in e2.value.message.lower()
    if video_manim.runtime_info().get("available"):
        bm = vs.create_proposal(pid, "batch_manim", {})
        assert bm["kind"] == "batch_manim" and bm["cost"]["amount"] == 0
        assert len(bm["params"]["items"]) == len(scenes) and bm["status"] == "pending"
    else:
        with pytest.raises(vs.VideoStudioError) as e3:
            vs.create_proposal(pid, "batch_manim", {})
        assert e3.value.kind == "manim_unavailable"


def test_manim_proposal_is_free_and_renders_onto_timeline(monkeypatch):
    monkeypatch.setattr(video_manim, "runtime_info", lambda: FAKE_RUNTIME)
    monkeypatch.setattr(video_manim, "render_scene", _fake_render)
    called = {"video": 0, "image": 0}
    monkeypatch.setattr(mm, "create_video_task", lambda *a, **k: called.__setitem__("video", called["video"] + 1))
    monkeypatch.setattr(mm, "generate_image", lambda *a, **k: called.__setitem__("image", called["image"] + 1))
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh"); pid = p["id"]
    scene = p["plan"]["scenes"][0]

    def attach(project):
        scene["visual_mode"] = "manim"; scene["manim"] = copy.deepcopy(FORMULA_SPEC)
        project["plan"]["scenes"][0].update({"visual_mode": "manim", "manim": copy.deepcopy(FORMULA_SPEC)})
    vs._mutate_project(pid, attach)
    prop = vs.create_proposal(pid, "manim", {"scene_id": scene["id"], "quality": "draft", "source": "test"})
    assert prop["kind"] == "manim" and prop["status"] == "pending"
    assert prop["cost"]["amount"] == 0 and prop["params"]["width"] == 1280 and prop["params"]["height"] == 576
    assert prop["params"]["fps"] == 30 and prop["params"]["duration_sec"] == scene["duration_sec"]
    assert not vs.get_project(pid)["assets"] and not vs.get_project(pid)["jobs"]
    vs.approve_proposal(pid, prop["id"])
    _wait_for(lambda: vs.get_project(pid)["proposals"][-1]["status"] in ("succeeded", "failed"))
    done = vs.get_project(pid)
    pr = next(x for x in done["proposals"] if x["id"] == prop["id"])
    assert pr["status"] == "succeeded", pr.get("result")
    assert pr["result"]["free"] is True and pr["result"]["placed"] is True
    sdone = done["plan"]["scenes"][0]
    assert sdone["visual_mode"] == "manim" and sdone["manim_render"]["asset_id"] == sdone["active_video_asset_id"]
    assert sdone["quality_tier"] == "manim" and sdone["manim_render"]["quality"] == "draft"
    asset = next(a for a in done["assets"] if a["id"] == sdone["manim_render"]["asset_id"])
    assert asset["provenance"]["source"] == "manim-local" and asset["provenance"]["free"] is True
    assert asset["kind"] == "video" and asset["width"] == 1280 and asset["height"] == 576
    vtrack = next(t for t in done["timeline"]["tracks"] if t["type"] == "video")
    clips = [c for c in vtrack["clips"] if c.get("scene_id") == scene["id"]]
    assert len(clips) == 1 and clips[0]["asset_id"] == asset["id"] and clips[0]["start"] == 0.0
    assert done["accounting"] == [] and called == {"video": 0, "image": 0}
    assert any(v["label"].startswith("Rendered Manim") for v in done["versions"])
    assert "Manim" in done["chat"][-1]["content"] and "费用" in done["chat"][-1]["content"]
    # A second render replaces the same scene clip instead of stacking duplicates.
    prop2 = vs.create_proposal(pid, "manim", {"scene_id": scene["id"], "quality": "standard"})
    assert prop2["params"]["width"] == 1920 and prop2["params"]["height"] == 864
    vs.approve_proposal(pid, prop2["id"])
    _wait_for(lambda: vs.get_project(pid)["proposals"][-1]["status"] in ("succeeded", "failed"))
    done2 = vs.get_project(pid)
    vtrack2 = next(t for t in done2["timeline"]["tracks"] if t["type"] == "video")
    assert len([c for c in vtrack2["clips"] if c.get("scene_id") == scene["id"]]) == 1
    assert len(done2["assets"]) == 2 and done2["accounting"] == [] and called == {"video": 0, "image": 0}


def test_batch_manim_renders_only_selected_scenes_and_excludes_them_from_paid_batches(monkeypatch, tmp_path):
    monkeypatch.setattr(video_manim, "runtime_info", lambda: FAKE_RUNTIME)
    monkeypatch.setattr(video_manim, "render_scene", _fake_render)
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh"); pid = p["id"]
    p = vs.set_project_format(pid, {"width": 640, "height": 360, "fps": 24})
    scenes = p["plan"]["scenes"]
    for s in scenes[:2]:
        s["visual_mode"] = "manim"; s["manim"] = copy.deepcopy(FORMULA_SPEC)
        s["manim"]["beats"] = s["manim"]["beats"][:1]
    p = vs.save_plan(pid, p["plan"], "Attach Manim beats")
    scenes = p["plan"]["scenes"]; n = len(scenes)
    assert p["quote"]["manim_scene_count"] == 2
    prop = vs.create_proposal(pid, "batch_keyframes", {})
    assert len(prop["params"]["items"]) == n - 2 and all(it["scene_id"] not in {s["id"] for s in scenes[:2]} for it in prop["params"]["items"])
    with pytest.raises(vs.VideoStudioError) as e:
        vs.create_proposal(pid, "batch_keyframes", {"scene_ids": [scenes[0]["id"]]})
    assert "manim" in e.value.message.lower()
    # Seed image assets for the generated scenes so the paid video batch can be prepared.
    img_path = tmp_path / "kf.jpg"; _tiny_jpg(img_path)
    up = vs.add_uploaded_asset(pid, kind="image", name="kf.jpg", data=img_path.read_bytes(), mime="image/jpeg")
    img_id = up["asset"]["id"]
    def seed(project):
        for s in project["plan"]["scenes"][2:]:
            s["keyframe_asset_id"] = img_id; s["keyframe_approved_asset_id"] = img_id
            s["keyframe_status"] = "approved"; s["keyframe_candidates"] = [img_id]
    vs._mutate_project(pid, seed)
    paid = vs.create_proposal(pid, "batch_video_preview", {})
    assert len(paid["params"]["items"]) == n - 2 and all(it["scene_id"] not in {s["id"] for s in scenes[:2]} for it in paid["params"]["items"])
    bm = vs.create_proposal(pid, "batch_manim", {"scene_ids": [scenes[0]["id"], scenes[1]["id"]], "quality": "standard"})
    assert bm["kind"] == "batch_manim" and bm["status"] == "pending" and bm["cost"]["amount"] == 0
    assert len(bm["params"]["items"]) == 2 and all(it["width"] == 640 and it["height"] == 288 for it in bm["params"]["items"])
    assert not vs.get_project(pid)["accounting"]
    vs.approve_proposal(pid, bm["id"])
    _wait_for(lambda: vs.get_project(pid)["proposals"][-1]["status"] in ("succeeded", "failed"))
    done = vs.get_project(pid); bpr = next(x for x in done["proposals"] if x["id"] == bm["id"])
    assert bpr["status"] == "succeeded", bpr.get("result")
    assert bpr["result"]["succeeded"] == 2 and bpr["result"]["failed"] == 0
    assert [s.get("manim_render") is not None for s in done["plan"]["scenes"][:2]] == [True, True]
    vtrack = next(t for t in done["timeline"]["tracks"] if t["type"] == "video")
    assert len([c for c in vtrack["clips"] if c.get("scene_id") in {scenes[0]["id"], scenes[1]["id"]}]) == 2
    assert not [a for a in done["assets"] if a["provenance"].get("source") == "minimax"]
    assert done["accounting"] == []
    # Once all non-Manim scenes are final, only the Manim scenes remain excluded.
    q = done["quote"]; assert q["manim_scene_count"] == 2 and q["manim_savings"]["amount"] > 0


def test_director_planner_uses_manim_and_director_tool_only_proposes(monkeypatch):
    monkeypatch.setattr(video_manim, "runtime_info", lambda: FAKE_RUNTIME)
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh"); pid = p["id"]
    original = copy.deepcopy(p["plan"])
    captured = {}

    def fake_complete(messages, **kwargs):
        captured["messages"] = copy.deepcopy(messages)
        scenes = copy.deepcopy(original["scenes"])
        scenes[0]["visual_mode"] = "manim"; scenes[0]["manim"] = copy.deepcopy(FORMULA_SPEC)
        scenes[1]["visual_mode"] = "generated"
        data = {"title": "Derivative and character story", "logline": "Mixed Manim + live scene lesson.",
                "language": "zh-CN", "duration_sec": original["duration_sec"], "assumptions": [],
                "unresolved_questions": [], "fact_check_notes": [], "cast": copy.deepcopy(original["cast"]),
                "scenes": scenes, "music": copy.deepcopy(original["music"]), "accuracy_checklist": ["verify"]}
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(data, ensure_ascii=False)))])
    monkeypatch.setattr(video_director, "_complete_checked", fake_complete)
    saved = video_director.generate_plan(pid, "Use Manim for the formula and etymology beats.")
    system = captured["messages"][0]["content"]; user = captured["messages"][1]["content"]
    assert "MANIM SCOREBOARD" in system and "Local Manim is installed and ready" in system
    for phrase in ("Chinese character history", "English word history", "formula", "visual_mode"):
        assert phrase.lower() in system.lower()
    assert '"available": true' in user and '"kinds"' in user and '"themes"' in user
    assert saved["plan"]["scenes"][0]["visual_mode"] == "manim"
    assert saved["plan"]["scenes"][0]["manim"]["beats"][-1]["kind"] == "formula"
    assert saved["plan"]["scenes"][1]["visual_mode"] == "generated"
    assert saved["quote"]["manim_scene_count"] == 1
    assert "Manim" in saved["chat"][-1]["content"] and "免费" in saved["chat"][-1]["content"]

    # The project-scoped Director tool creates a pending zero-cost card, never a render or a MiniMax job.
    target = saved["plan"]["scenes"][1]["id"]
    before = vs.get_project(pid)
    result = video_director._tool_result(pid, "propose_manim", {
        "scene_id": target, "manim": copy.deepcopy(FORMULA_SPEC), "quality": "draft"}, [])
    assert result["ok"] is True and result["kind"] == "manim" and result["cost"]["amount"] == 0
    after = vs.get_project(pid)
    assert len(after["proposals"]) == len(before["proposals"]) + 1
    assert after["proposals"][-1]["status"] == "pending" and after["proposals"][-1]["params"]["scene_id"] == target
    assert len(after["jobs"]) == len(before["jobs"]) and len(after["assets"]) == len(before["assets"])
    batch = video_director._tool_result(pid, "propose_manim_batch", {"quality": "draft"}, [])
    assert batch["ok"] is True and batch["kind"] == "batch_manim" and batch["cost"]["amount"] == 0
    assert vs.get_project(pid)["proposals"][-1]["kind"] == "batch_manim"


def test_planner_disables_thinking_and_retries_invalid_json(monkeypatch):
    monkeypatch.setattr(video_manim, "runtime_info", lambda: FAKE_RUNTIME)
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh"); pid = p["id"]
    original = copy.deepcopy(p["plan"])
    calls = []

    def fake_complete(messages, **kwargs):
        calls.append((copy.deepcopy(messages), copy.deepcopy(kwargs)))
        if len(calls) == 1:
            # Simulates a cut-off reply; without thinking-off / retry this used to end planning.
            return SimpleNamespace(choices=[SimpleNamespace(finish_reason="length",
                message=SimpleNamespace(content='{"title": "cut off before the plan was complete'))])
        data = {"title": "Recovered plan", "logline": "Valid second attempt", "language": "zh-CN",
                "duration_sec": original["duration_sec"], "assumptions": [], "unresolved_questions": [],
                "fact_check_notes": [], "cast": copy.deepcopy(original["cast"]),
                "scenes": copy.deepcopy(original["scenes"]), "music": copy.deepcopy(original["music"]),
                "accuracy_checklist": []}
        return SimpleNamespace(choices=[SimpleNamespace(finish_reason="stop",
            message=SimpleNamespace(content=json.dumps(data, ensure_ascii=False)))])
    monkeypatch.setattr(video_director, "_complete_checked", fake_complete)
    saved = video_director.generate_plan(pid, "Draft the plan")
    assert saved["plan"]["title"] == "Recovered plan"
    assert len(calls) == 2
    assert calls[0][1].get("thinking") is False and calls[1][1].get("thinking") is False
    assert calls[0][1].get("max_tokens", 0) >= 9000
    assert calls[1][0][-1]["role"] == "user" and "not a complete, valid JSON object" in calls[1][0][-1]["content"]
    assert calls[1][0][-2]["role"] == "assistant"


@pytest.mark.skipif(not video_manim.runtime_info().get("available"), reason="local Manim + LaTeX runtime is not installed")
def test_real_manim_renderer_produces_exact_canvas_duration_and_silent_mp4(tmp_path):
    out = tmp_path / "manim_smoke.mp4"
    info = video_manim.render_scene(FORMULA_SPEC, out, duration_sec=7.5, width=640, height=360, fps=24,
                                    scene_title="Derivative", timeout=180)
    assert out.is_file() and out.stat().st_size > 2000
    probe = video_media.probe_media(out)
    assert probe["width"] == 640 and probe["height"] == 360
    assert abs(float(probe["fps"]) - 24.0) < 0.05
    assert abs(float(probe["duration"]) - 7.5) < 0.2
    assert probe["has_video"] and not probe["has_audio"]
    assert info["engine"] == "manim" and info["width"] == 640 and info["height"] == 360
    assert isinstance(info["render_seconds"], (int, float)) and info["render_seconds"] >= 0


@pytest.mark.skipif(not video_manim.runtime_info().get("available"), reason="local Manim + LaTeX runtime is not installed")
def test_real_manim_renders_glyph_evolution_with_bundled_assets(tmp_path):
    spec = {"title": "字形演变", "theme": "paper", "beats": [{"kind": "glyph_evolution", "heading": "一路走来", "stages": [
        {"image": "oracle-yi", "label": "甲骨文 · 医", "note": "箭与容器"}, {"image": "seal-yi", "label": "小篆 · 医"},
        {"glyph": "医", "label": "今 · 医"}], "note": "每个字形独立显现。"}]}
    out = tmp_path / "glyph_evolution.mp4"
    info = video_manim.render_scene(spec, out, duration_sec=4.0, width=640, height=360, fps=24, scene_title="字形演变", timeout=180)
    assert out.is_file() and out.stat().st_size > 2000
    probe = video_media.probe_media(out)
    assert probe["has_video"] and not probe["has_audio"] and probe["width"] == 640 and probe["height"] == 360
    assert abs(float(probe["duration"]) - 4.0) < 0.2 and info["theme"] == "paper"


def test_quote_beat_is_first_class_and_requires_text_and_source():
    good = {"title": "《说文解字》怎么说", "theme": "paper", "beats": [
        {"kind": "quote", "heading": "《说文解字》怎么说", "text": "医，治病工也。从匚从矢。", "source": "《说文解字》", "note": "释义兼说字形"},
        {"kind": "bullets", "heading": "拆开理解", "items": [{"text": "匚：盛器、匣子"}, {"text": "矢：箭"}]}]}
    assert video_manim.validate_spec(good, 18) == []
    norm = video_manim.normalize_spec({"beats": [{"kind": "quote", "quote": "醫，治病工也。从殹从酉。", "cite": "《说文解字》"}]})
    assert norm["beats"][0]["kind"] == "quote" and norm["beats"][0]["text"].startswith("醫") and norm["beats"][0]["source"] == "《说文解字》"
    kind_only = {"beats": [{"kind": "quote", "weight": 1.0}]}
    errs = video_manim.validate_spec(kind_only, 18)
    assert any("quote needs `text`" in e for e in errs) and any("quote needs `source`" in e for e in errs)
    # quote is now a registered Manim builder in the generated program, separate from HTML-only kinds.
    script = video_manim._scene_source(video_manim.normalize_spec(good), width=640, height=360, fps=24, duration=6.0, font="Test")
    assert "def build_quote" in script and '"quote": build_quote' in script
    assert "quote" in video_manim.KINDS
    assert "quote" in video_manim.PLANNER_GUIDE and "HTML renderer kinds" in video_manim.PLANNER_GUIDE
    assert "kinetic" not in video_manim.KINDS


def test_invalid_manim_scoreboards_are_rejected_at_plan_save():
    p = vs.create_project(template_id="builtin-edu-math", region="cn", lang="zh"); pid = p["id"]
    plan = copy.deepcopy(p["plan"]); plan["scenes"][0]["manim"]["beats"][0] = {"kind": "kinetic", "text": "html-only kind in manim"}
    with pytest.raises(vs.VideoStudioError) as err:
        vs.save_plan(pid, plan, "should be rejected")
    assert "invalid Manim scoreboard" in err.value.message and "unknown kind" in err.value.message
    plan2 = copy.deepcopy(p["plan"]); plan2["scenes"][0]["manim"]["beats"][0] = {"kind": "quote", "weight": 1.0}
    with pytest.raises(vs.VideoStudioError) as err2:
        vs.save_plan(pid, plan2, "missing quote fields")
    assert "quote needs" in err2.value.message
