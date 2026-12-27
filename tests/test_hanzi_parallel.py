# -*- coding: utf-8 -*-
"""Single-Hanzi project isolation and parallel KFW / rendering checks."""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from tools import file_tools, visual_tools

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "builtin_skill_bundles" / "汉字视频制作"
PROJECT_TOOL = BUNDLE / "scripts" / "hanzi_project.py"


def _load_project_tool():
    spec = importlib.util.spec_from_file_location("kfw_test_hanzi_project", PROJECT_TOOL)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True  # never add __pycache__ to the shipped bundle during tests
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


hanzi_project = _load_project_tool()


def test_hanzi_project_accepts_exactly_one_hanzi():
    for good in ("医", "信", "茶", "𠀀"):
        assert hanzi_project.is_single_hanzi(good), good
    for bad in ("", "汉字", "a", "1", "，", "😀", "医信", "U+533B"):
        assert not hanzi_project.is_single_hanzi(bad), bad
    # Surrounding whitespace is allowed, inner whitespace is not a single code point.
    assert hanzi_project.is_single_hanzi("  医\n")
    with pytest.raises(hanzi_project.ProjectError):
        hanzi_project.init_project(".", "汉字")


def test_init_is_idempotent_isolated_and_records_stages(tmp_path):
    workspace = tmp_path / "W"
    workspace.mkdir()
    first = hanzi_project.init_project(workspace, "医")
    project = workspace / "医"
    assert first["ok"] and first["created"] and not first["reopened"]
    assert Path(first["project_root"]) == project.resolve()
    assert sorted(p.name for p in workspace.iterdir()) == ["医"]
    assert (project / "research" / "evidence-page" / "assets").is_dir()
    assert (project / "research" / "stroke-study").is_dir()
    assert (project / "video" / "stage").is_dir()
    assert (project / "deliverables").is_dir()
    assert (project / "research" / "claims.csv").read_text(encoding="utf-8").startswith("id,claim,type,evidence")
    assert (project / "research" / "sources.csv").read_text(encoding="utf-8").startswith("id,type,title")
    state_path = project / ".hanzi" / "project.json"
    state = json.loads(state_path.read_text(encoding="utf-8"))
    assert state["char"] == "医" and state["stage"] == "research"
    assert state["research"]["skill"] == "考据型资料页制作"
    assert state["defaults"]["minimax_opening"] is False

    marker = project / "script" / "script.json"
    marker.write_text('{"keep": true}\n', encoding="utf-8")
    claims = project / "research" / "claims.csv"
    claims.write_text(claims.read_text(encoding="utf-8") + "H01,已验证\n", encoding="utf-8")
    again = hanzi_project.init_project(workspace, "医")
    assert again["created"] is False and again["reopened"] is True
    assert again["run_id"] == first["run_id"]
    assert marker.read_text(encoding="utf-8") == '{"keep": true}\n'
    assert "H01,已验证" in claims.read_text(encoding="utf-8")
    assert sorted(p.name for p in workspace.iterdir()) == ["医"]

    staged = hanzi_project.set_stage(workspace, "医", "script")
    assert staged["stage"] == "script" and staged["status"] == "active"
    assert json.loads(state_path.read_text(encoding="utf-8"))["stage"] == "script"
    status = hanzi_project.project_status(workspace, "医")
    assert "research/evidence-dossier.html" in status["research_missing"]
    assert "research/claims.csv" not in status["research_missing"]
    delivered = hanzi_project.set_stage(workspace, "医", "delivered")
    assert delivered["status"] == "delivered"
    with pytest.raises(hanzi_project.ProjectError):
        hanzi_project.set_stage(workspace, "医", "not-a-stage")
    with pytest.raises(hanzi_project.ProjectError):
        hanzi_project.set_stage(workspace, "信", "script")


def test_init_cli_outputs_utf8_json_in_the_character_folder(tmp_path):
    workspace = tmp_path / "W"
    workspace.mkdir()
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
    proc = subprocess.run(
        [sys.executable, "-B", str(PROJECT_TOOL), "init", "--char", "信", "--workspace", str(workspace)],
        capture_output=True, text=True, encoding="utf-8", env=env, timeout=30,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    data = json.loads(proc.stdout)
    assert data["ok"] and data["char"] == "信" and data["stage"] == "research"
    assert Path(data["project_root"]) == (workspace / "信").resolve()
    assert sorted(p.name for p in workspace.iterdir()) == ["信"]


def test_init_can_run_for_multiple_characters_and_same_character_concurrently(tmp_path):
    workspace = tmp_path / "W"
    workspace.mkdir()
    chars = ["医", "信", "茶", "字"]
    barrier = threading.Barrier(len(chars))

    def create(char):
        barrier.wait(timeout=10)
        return hanzi_project.init_project(workspace, char)

    with ThreadPoolExecutor(max_workers=len(chars)) as pool:
        results = list(pool.map(create, chars))
    assert all(item["ok"] and item["created"] for item in results)
    assert sorted(p.name for p in workspace.iterdir()) == sorted(chars)
    for char in chars:
        state = json.loads((workspace / char / ".hanzi" / "project.json").read_text(encoding="utf-8"))
        assert state["char"] == char
        assert state["project_root"] == str((workspace / char).resolve())
        assert not any(p.name == ".hanzi" for p in (workspace / char / "research").iterdir())

    same = threading.Barrier(2)

    def reinit(_):
        same.wait(timeout=10)
        return hanzi_project.init_project(workspace, "月")

    with ThreadPoolExecutor(max_workers=2) as pool:
        one, two = list(pool.map(reinit, (1, 2)))
    assert sorted((one["created"], two["created"])) == [False, True]
    assert one["run_id"] == two["run_id"]
    assert one["created"] != two["created"]
    state = json.loads((workspace / "月" / ".hanzi" / "project.json").read_text(encoding="utf-8"))
    assert state["char"] == "月"
    assert sorted(p.name for p in workspace.iterdir()) == sorted(chars + ["月"])


def test_file_change_capture_is_context_local_across_agent_threads(tmp_path):
    """Regression: one KFW chat must never receive another chat's diff appendix."""
    barrier = threading.Barrier(2)
    captured = {}
    errors = []

    def worker(char):
        try:
            (tmp_path / char).mkdir()
            barrier.wait(timeout=10)
            file_tools.tool_write_file(str(tmp_path), {"path": char + "/one.txt", "content": "first\n"})
            barrier.wait(timeout=10)
            file_tools.tool_write_file(str(tmp_path), {"path": char + "/two.txt", "content": "second\n"})
            captured[char] = file_tools.drain_changes()
        except Exception as exc:  # pragma: no cover - surfaced by the assertion below
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(char,)) for char in ("医", "信")]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=15)
    assert not errors
    assert [c["path"] for c in captured["医"]] == ["医/one.txt", "医/two.txt"]
    assert [c["path"] for c in captured["信"]] == ["信/one.txt", "信/two.txt"]
    assert all(c["path"].startswith("医/") for c in captured["医"])
    assert all(c["path"].startswith("信/") for c in captured["信"])
    assert file_tools.drain_changes() == []


def test_visual_test_run_dirs_are_unique_and_output_dir_stays_in_character_folder(tmp_path):
    for _ in range(2):
        visual_tools.run_visual_test({"title": "unique"}, str(tmp_path), lambda event: None)
    default_root = tmp_path / ".visual_tests"
    assert default_root.is_dir() and len(list(default_root.iterdir())) == 2

    custom = tmp_path / "医" / "logs" / "evidence-page-visual"
    target = "医/logs/evidence-page-visual"
    visual_tools.run_visual_test(
        {"title": "dossier", "output_dir": target}, str(tmp_path), lambda event: None
    )
    assert custom.is_dir() and len(list(custom.iterdir())) == 1
    assert len(list(default_root.iterdir())) == 2
    assert custom.resolve().is_relative_to((tmp_path / "医").resolve())

    outside = tmp_path.parent / "escaped-visual-test"
    result = visual_tools.run_visual_test(
        {"title": "bad", "output_dir": "../escaped-visual-test"}, str(tmp_path), lambda event: None
    )
    assert result.startswith("Error: visual_test output_dir must stay inside")
    assert not outside.exists()


def test_media_tool_default_names_do_not_collide_in_the_same_second(tmp_path, monkeypatch):
    """Skill runs normally pass explicit character paths; unique defaults remain safe otherwise."""
    from tools import media_tools

    calls = []

    def fake_speech(text, voice_id, target, fmt="wav"):
        calls.append(Path(target))
        Path(target).parent.mkdir(parents=True, exist_ok=True)
        Path(target).write_bytes(b"fake-wav")
        return Path(target), {"audio": b"fake-wav", "duration": 0.2, "billed": len(text), "voice_id": voice_id,
                             "fmt": fmt, "provider": "deepseek"}

    monkeypatch.setattr(media_tools, "_write_speech", fake_speech)
    monkeypatch.setattr(media_tools.time, "strftime", lambda _fmt: "20261221-202021")
    first = media_tools.tool_text_to_speech(str(tmp_path), {"text": "甲", "voice_id": "stella"})
    second = media_tools.tool_text_to_speech(str(tmp_path), {"text": "乙", "voice_id": "stella"})
    assert len(calls) == 2 and calls[0] != calls[1]
    assert first.artifact["duration"] == second.artifact["duration"] == 0.2
    assert all(p.parent == (tmp_path / "media") for p in calls)


def _find_chrome():
    if os.environ.get("CHROME_PATH") and Path(os.environ["CHROME_PATH"]).is_file():
        return os.environ["CHROME_PATH"]
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser",
    ]
    return next((path for path in candidates if Path(path).is_file()), None)


def test_two_characters_can_render_concurrently_without_a_shared_port(tmp_path):
    """Integration: both renderers auto-pick free ports and write only their own folders."""
    node = shutil.which("node")
    chrome = _find_chrome()
    if not node or not chrome:
        pytest.skip("Node.js and Chrome/Chromium are required for the rendering integration test")

    workspace = tmp_path / "W"
    workspace.mkdir()
    chars = ("医", "信")
    procs = []
    env = dict(os.environ, CHROME_PATH=chrome)
    renderer = BUNDLE / "scripts" / "render_html_frames.mjs"
    for char in chars:
        hanzi_project.init_project(workspace, char)
        stage = workspace / char / "video" / "stage"
        (stage / "index.html").write_text(
            "<!doctype html><meta charset='utf-8'><body style='margin:0;background:#102030;color:white'>"
            "<h1 id='t' style='font:120px sans-serif'>" + char + "</h1>"
            "<script>window.setTime=(t)=>{document.getElementById('t').textContent='" + char + " '+t.toFixed(2);"
            "document.body.style.background=t<0.05?'#102030':'#345678';};"
            "window.filmReady=Promise.resolve(true);</script></body>",
            encoding="utf-8",
        )
        out = workspace / char / "video" / "frames"
        procs.append((char, out, subprocess.Popen(
            [node, str(renderer), "--html", str(stage / "index.html"), "--out", str(out),
             "--fps", "10", "--frames", "2", "--hook", "setTime"],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
            errors="replace", env=env,
        )))

    outputs = {}
    try:
        for char, _out, proc in procs:
            text, _ = proc.communicate(timeout=120)
            outputs[char] = (proc.returncode, text)
    finally:
        for _char, _out, proc in procs:
            if proc.poll() is None:
                proc.kill()

    for char, out, _proc in procs:
        code, text = outputs[char]
        assert code == 0, char + ": " + text[-2000:]
        frames = sorted(p.name for p in out.glob("*.jpg"))
        assert frames == ["f_0000.jpg", "f_0001.jpg"], (char, frames)
        assert all((out / name).stat().st_size > 500 for name in frames)
    assert not (workspace / ".runtime").exists()
    for char in chars:
        assert (workspace / char / "video" / "frames" / "f_0000.jpg").is_file()


def test_stage_layout_gate_rejects_css_cascade_and_static_highlight_then_passes_fixed(tmp_path):
    """Regression for .quote overriding .abs, static gold frames and overlapped text."""
    node = shutil.which("node")
    chrome = _find_chrome()
    if not node or not chrome:
        pytest.skip("Node.js and Chrome/Chromium are required for the layout-gate integration test")
    checker = BUNDLE / "scripts" / "check_stage_layout.mjs"
    page = tmp_path / "stage.html"
    spec = tmp_path / "checks.json"
    report = tmp_path / "report.json"
    broken = """<!doctype html><meta charset='utf-8'><style>
    *{box-sizing:border-box} body{margin:0;font-size:40px;line-height:1.1} #stage{position:relative;width:800px;height:600px;overflow:hidden}
    .scene{position:absolute;inset:0;visibility:visible}.abs{position:absolute}
    .quote{position:relative;width:300px;height:120px;background:#eee}
    .hint{position:absolute;left:120px;top:440px;width:300px;height:40px;color:#222}
    .vcard{position:absolute;left:150px;top:0;width:100px;height:60px;background:#fff}
    </style><div id='stage'><div class='scene'>
    <div style='height:200px'></div>
    <div class='abs quote' data-role='quote' style='left:120px;top:230px'>QUOTE TEXT</div>
    <div class='hint'>这里的陈读什么</div>
    <div class='vcard' data-card-index='0'>CARD</div>
    <div data-glow-index='0' style='left:150px;top:0;width:100px;height:60px;border:2px solid gold'></div>
    </div></div><script>window.setTime=()=>true;window.filmReady=Promise.resolve(true);</script>"""
    fixed = broken.replace(".quote{position:relative;width:300px;height:120px;background:#eee}", ".quote{width:300px;height:120px;background:#eee}.quote:not(.abs){position:relative}").replace("<div data-glow-index='0' style=", "<div class='abs' data-glow-index='0' style=")
    spec.write_text(json.dumps({
        "times": [1.0],
        "box": [{"time": 1.0, "selector": "[data-role=quote]", "x": 120, "y": 230, "w": 300, "tolerance": 2}],
        "align": [{"time": 1.0, "a": "[data-card-index=\"0\"]", "b": "[data-glow-index=\"0\"]", "tolerance": 3}],
    }), encoding="utf-8")

    def gate(html):
        page.write_text(html, encoding="utf-8")
        env = dict(os.environ, CHROME_PATH=chrome)
        return subprocess.run([node, str(checker), "--html", str(page), "--spec", str(spec), "--json", str(report)],
                              capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=90)

    bad = gate(broken)
    assert bad.returncode == 1, bad.stdout + bad.stderr
    data = json.loads(report.read_text(encoding="utf-8"))
    codes = {e["code"] for e in data["errors"]}
    assert {"abs-position-overridden", "inline-offset-ignored", "text-overlap"} <= codes
    good = gate(fixed)
    assert good.returncode == 0, good.stdout + good.stderr
    data = json.loads(report.read_text(encoding="utf-8"))
    assert data["ok"] is True and data["errors"] == [] and data["ruleChecks"] == 2


def test_official_logo_asset_is_packaged_transparent_and_used_top_left_in_template():
    """v1.10.0: the supplied wordmark uses split base + lens layers and deterministic lens motion."""
    import hashlib
    from PIL import Image
    main = BUNDLE / "assets" / "brand" / "logo_zhizhen.png"
    staged = BUNDLE / "templates" / "full-180s" / "stage" / "assets" / "brand" / "logo_zhizhen.png"
    assert main.is_file() and staged.is_file()
    assert hashlib.sha256(main.read_bytes()).hexdigest() == "d30af21fdee9e6e4979e10744016a4d3168eb0aa25fbe40b3c2bf4168945624e"
    assert main.read_bytes() == staged.read_bytes()
    with Image.open(main) as im:
        assert im.format == "PNG" and im.mode == "RGBA" and im.size == (1200, 261)
        assert im.getchannel("A").getextrema()[0] == 0 and im.getchannel("A").getextrema()[1] == 255
    html = (BUNDLE / "templates" / "full-180s" / "stage" / "index.html").read_text(encoding="utf-8")
    css = (BUNDLE / "templates" / "full-180s" / "stage" / "style.css").read_text(encoding="utf-8")
    for name, digest in (
        ("logo_zhizhen_base.png", "52db47e3f185a2f6bfcf522c4b66b44759efd870e412d78bbe2c363fba446540"),
        ("logo_zhizhen_lens.png", "4e76ba81469c0a395a513fc25951302e4d5e6e40fcdacf05e8ea1d4d54ff4864"),
    ):
        a = BUNDLE / "assets" / "brand" / name
        c = BUNDLE / "templates" / "full-180s" / "stage" / "assets" / "brand" / name
        assert a.is_file() and c.is_file() and a.read_bytes() == c.read_bytes()
        assert hashlib.sha256(a.read_bytes()).hexdigest() == digest
        with Image.open(a) as layer:
            assert layer.format == "PNG" and layer.mode == "RGBA" and layer.size == (1200, 261)
            assert layer.getchannel("A").getextrema()[0] == 0
    assert '<img id="brand-logo-base" src="assets/brand/logo_zhizhen_base.png" alt="字侦探事务所">' in html
    assert '<img id="brand-lens" src="assets/brand/logo_zhizhen_lens.png" alt="" aria-hidden="true">' in html
    assert '<script src="logo-motion.js"></script>' in html
    assert 'id="seal"' not in html
    assert "#brand-lockup{position:relative;display:block;flex:none;width:350px;height:76px" in css
    assert "transform-origin:10.4167% 28.227%" in css
    assert "#brand{position:absolute;left:58px;top:12px;height:84px" in css
    film = (BUNDLE / "templates" / "full-180s" / "stage" / "film.js").read_text(encoding="utf-8")
    motion = (BUNDLE / "templates" / "full-180s" / "stage" / "logo-motion.js").read_text(encoding="utf-8")
    assert "applyBrandLogoMotion(t)" in film
    assert "var PERIOD = 7.0;" in motion and "var DURATION = 1.8;" in motion
    assert "requestAnimationFrame" not in motion and "setInterval" not in motion and "setTimeout" not in motion
    node = shutil.which("node")
    if node:
        probe = (
            "const fs=require('fs'),vm=require('vm');let w={};"
            "vm.runInNewContext(fs.readFileSync(process.argv[1],'utf8'),{window:w,document:{getElementById:()=>null}});"
            "const p=t=>w.logoBrandPose(t);"
            "console.log(JSON.stringify([p(1).angle,p(2.432).angle,p(2.954).angle,p(3.8).angle,p(9.432).angle]));"
        )
        out = subprocess.run([node, "-e", probe, str(BUNDLE / "templates" / "full-180s" / "stage" / "logo-motion.js")],
                             capture_output=True, text=True, check=True, timeout=30)
        vals = json.loads(out.stdout)
        assert vals[0] == 0 and vals[1] > 7.5 and vals[2] < -5.5 and abs(vals[3]) < 0.01 and vals[4] > 7.5


def test_guzheng_starter_renders_original_guzheng_led_cue(tmp_path):
    """The default starter uses the new guzheng/xiao/dizi synth voices, not the old drum/pad cue."""
    starter = BUNDLE / "templates" / "voice" / "music_starter.py"
    source = starter.read_text(encoding="utf-8")
    assert "from synth_instruments import SR, mtof, guzheng, xiao, dizi" in source
    assert "guzheng(mtof(midi)" in source and "xiao(mtof(midi)" in source and "dizi(mtof(midi)" in source
    out = tmp_path / "陈" / "audio" / "music" / "music_starter.wav"
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
    proc = subprocess.run(
        [sys.executable, "-B", str(starter), "--out", str(out)],
        capture_output=True, text=True, encoding="utf-8", env=env, timeout=120,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "guzheng lead" in proc.stdout and "no drums" in proc.stdout
    assert out.is_file() and out.stat().st_size > 1_000_000
    from scipy.io import wavfile
    import numpy as np
    sr, audio = wavfile.read(out)
    assert sr == 48000 and audio.ndim == 2 and audio.shape[1] == 2 and len(audio) == 15 * 48000
    values = audio.astype(np.float64) / 32768.0
    assert np.isfinite(values).all() and 0.03 < float(np.sqrt(np.mean(values ** 2))) < 0.2
    assert float(np.max(np.abs(values))) <= 0.83
    config = json.loads((BUNDLE / "templates" / "voice" / "mix_config.template.json").read_text(encoding="utf-8"))
    assert config["music"]["rms"] == 0.020 and config["music"]["duck_db"] == 9.0 and config["sfx_gain"] == 2.8
    mix_source = (BUNDLE / "templates" / "voice" / "mix_template.py").read_text(encoding="utf-8")
    assert 'mcfg.get("rms", .020)' in mix_source and 'mcfg.get("duck_db", 9.0)' in mix_source
    assert 'float(cfg.get("sfx_gain", 2.8))' in mix_source
