# -*- coding: utf-8 -*-
"""Free local HTML/CSS/GSAP motion scenes for Video Studio, rendered with Playwright Chromium.

DeepSeek normally fills an audited structured scene library that shares the project's design
tokens with Manim. An optional self-contained custom HTML scene is rendered offline in a
locked-down browser context (no network, no local resource reads, no Node integration).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
RENDERER = ROOT / "video_web_render.cjs"
CSS_PATH = ROOT / "video_web.css"
RUNTIME_PATH = ROOT / "video_web_runtime.js"
GSAP_PATH = ROOT / "node_modules" / "gsap" / "dist" / "gsap.min.js"
MAX_BEATS = 8
MAX_HTML = 60000

TEXT_LIMITS = {"kicker": 70, "heading": 130, "text": 420, "subtitle": 260, "note": 220, "attribution": 100}
KIND_LABELS = {
    "title": "Title / opening card", "kinetic": "Kinetic typography", "cards": "Key-point cards",
    "stats": "Animated statistics", "steps": "Numbered steps", "compare": "Side-by-side comparison",
    "bars": "Animated bar chart", "timeline": "Timeline", "quote": "Quote card", "bullets": "Bullet list",
    "custom_html": "Custom sandboxed HTML",
}

PRESET_META = {
    "midnight": {"bg": "#07111F", "surface": "#0F2037", "ink": "#F6F1E7", "muted": "#A9BED4", "accent": "#5FE1C0", "accent2": "#FFC857", "line": "#2C4868"},
    "paper": {"bg": "#F5EFE2", "surface": "#FFF9EF", "ink": "#172943", "muted": "#516177", "accent": "#0B7475", "accent2": "#BC462C", "line": "#D3C7B2"},
    "chalk": {"bg": "#10231C", "surface": "#1C352B", "ink": "#F6F1DC", "muted": "#ADC6B6", "accent": "#F6D56A", "accent2": "#7AD8C1", "line": "#355347"},
    "ocean": {"bg": "#061A2A", "surface": "#0C2D46", "ink": "#F4FAFF", "muted": "#9FC2DB", "accent": "#7DD3FC", "accent2": "#F9A8D4", "line": "#28526D"},
}
FONT_STACKS = {
    "sans": "'Microsoft YaHei','Segoe UI',Arial,sans-serif",
    "serif": "'SimSun','Songti SC',Georgia,serif",
    "kai": "'KaiTi','STKaiti','Microsoft YaHei',serif",
}


class HtmlSceneError(Exception):
    def __init__(self, message: str):
        super().__init__(message)
        self.message = str(message)


def _hex_ok(v: Any) -> bool:
    return bool(re.fullmatch(r"#[0-9A-Fa-f]{6}", str(v or "")))


def normalize_design(raw: Any = None, *, default_preset: str = "paper") -> dict[str, Any]:
    raw = raw if isinstance(raw, dict) else {}
    preset = str(raw.get("preset") or default_preset).lower()
    if preset not in PRESET_META:
        preset = "paper"
    out = {"preset": preset, **PRESET_META[preset]}
    for k in ("bg", "surface", "ink", "muted", "accent", "accent2", "line"):
        if _hex_ok(raw.get(k)):
            out[k] = str(raw[k]).upper()
    font = str(raw.get("font") or "sans").lower()
    out["font"] = font if font in FONT_STACKS else "sans"
    out["radius"] = max(4, min(42, int(float(raw.get("radius") or 22))))
    motion = str(raw.get("motion") or "editorial").lower()
    out["motion"] = motion if motion in ("editorial", "snappy", "calm") else "editorial"
    out["name"] = str(raw.get("name") or {"midnight": "Midnight Lab", "paper": "Paper & Ink", "chalk": "Green Chalkboard", "ocean": "Ocean Glass"}.get(preset, preset.title()))[:80]
    return out


def design_system(project: dict[str, Any]) -> dict[str, Any]:
    plan = project.get("plan") or {}
    raw = plan.get("design_system") if isinstance(plan.get("design_system"), dict) else project.get("design_system")
    if not isinstance(raw, dict):
        preset = "paper"
        for s in plan.get("scenes") or []:
            if str(s.get("visual_mode") or "") == "manim" and isinstance(s.get("manim"), dict) and s["manim"].get("theme") in PRESET_META:
                preset = s["manim"]["theme"]; break
        raw = {"preset": preset}
    return normalize_design(raw)


def _tokens_css(tokens: dict[str, Any]) -> str:
    font = FONT_STACKS.get(tokens.get("font") or "sans", FONT_STACKS["sans"])
    return ":root{" + ";".join("--%s:%s" % (k, tokens.get(k) if k != "font" else font) for k in ("bg", "surface", "ink", "muted", "accent", "accent2", "line", "font", "radius")) + ";}\n"


def _s(value: Any, limit: int) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()[:limit]


def _list(value: Any, lo: int, hi: int, name: str) -> list[Any]:
    if not isinstance(value, list) or not (lo <= len(value) <= hi):
        raise HtmlSceneError("%s needs %d–%d items." % (name, lo, hi))
    return value


def normalize_spec(raw: Any, *, duration_sec: float = 0.0, scene_title: str = "") -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise HtmlSceneError("HTML scene must be an object.")
    raw_beats = raw.get("beats")
    if not isinstance(raw_beats, list) or not (1 <= len(raw_beats) <= MAX_BEATS):
        raise HtmlSceneError("An HTML scene needs 1–%d beats." % MAX_BEATS)
    out: dict[str, Any] = {"title": _s(raw.get("title") or scene_title or "HTML motion scene", 160),
                           "theme": str(raw.get("theme") or "inherit"), "beats": []}
    for i, rb in enumerate(raw_beats):
        if not isinstance(rb, dict):
            raise HtmlSceneError("Beat %d must be an object." % (i + 1))
        kind = str(rb.get("kind") or "").strip().lower()
        if kind not in KIND_LABELS:
            raise HtmlSceneError("Beat %d has unknown kind %r. Use: %s" % (i + 1, kind, ", ".join(KIND_LABELS)))
        b: dict[str, Any] = {"kind": kind}
        try:
            b["weight"] = max(0.2, min(3.0, float(rb.get("weight") if rb.get("weight") is not None else 1.0)))
        except Exception:
            b["weight"] = 1.0
        for k, lim in TEXT_LIMITS.items():
            if k in rb and rb.get(k) is not None:
                b[k] = _s(rb.get(k), lim)
        kws = rb.get("keywords")
        if isinstance(kws, list) and kws:
            b["keywords"] = [_s(x, 30) for x in kws if _s(x, 30)][:8]
        if kind == "custom_html":
            if len(raw_beats) != 1:
                raise HtmlSceneError("custom_html must be the only beat in its scene.")
            html = str(rb.get("html") or "")
            if not html.strip():
                raise HtmlSceneError("custom_html needs self-contained HTML.")
            if len(html) > MAX_HTML:
                raise HtmlSceneError("custom_html is limited to %d characters." % MAX_HTML)
            _check_custom_html(html)
            b["html"] = html
            b["weight"] = 1.0
            out["beats"].append(b); continue
        if kind in ("title", "kinetic"):
            if not _s(rb.get("text") or rb.get("heading") or (rb.get("subtitle") if kind == "title" else ""), 900):
                raise HtmlSceneError("Beat %d (%s) needs text." % (i + 1, kind))
            for k in ("text", "subtitle", "kicker"):
                if k in rb: b[k] = _s(rb.get(k), TEXT_LIMITS[k] if k != "text" else 420)
        elif kind == "cards":
            if rb.get("heading"): b["heading"] = _s(rb["heading"], 130)
            if rb.get("text"): b["text"] = _s(rb["text"], 420)
            cards = []
            for c in _list(rb.get("cards"), 2, 4, "cards"):
                if not isinstance(c, dict): raise HtmlSceneError("Each card must be an object.")
                title = _s(c.get("title"), 48); body = _s(c.get("body") or c.get("text"), 150)
                if not title: raise HtmlSceneError("Every card needs a title.")
                cards.append({"title": title, "body": body, "glyph": _s(c.get("glyph") or c.get("icon"), 4)})
            b["cards"] = cards
        elif kind == "stats":
            if rb.get("heading"): b["heading"] = _s(rb["heading"], 130)
            if rb.get("note"): b["note"] = _s(rb["note"], 220)
            items = []
            for it in _list(rb.get("items"), 2, 4, "stats items"):
                if not isinstance(it, dict): raise HtmlSceneError("Each stat must be an object.")
                val = str(it.get("value") if it.get("value") is not None else "").strip()[:24]
                label = _s(it.get("label"), 64)
                if not val or not label: raise HtmlSceneError("Every stat needs value and label.")
                items.append({"value": val, "label": label})
            b["items"] = items
        elif kind == "steps":
            if rb.get("heading"): b["heading"] = _s(rb["heading"], 130)
            items = []
            for it in _list(rb.get("items"), 2, 5, "steps items"):
                if not isinstance(it, dict): raise HtmlSceneError("Each step must be an object.")
                title = _s(it.get("title"), 56); body = _s(it.get("body") or it.get("text"), 160)
                if not title: raise HtmlSceneError("Every step needs a title.")
                items.append({"title": title, "body": body})
            b["items"] = items
        elif kind == "compare":
            if rb.get("heading"): b["heading"] = _s(rb["heading"], 130)
            if rb.get("note"): b["note"] = _s(rb["note"], 220)
            for side in ("left", "right"):
                obj = rb.get(side)
                if not isinstance(obj, dict) or not _s(obj.get("text"), 16): raise HtmlSceneError("Compare needs left and right {title,text}.")
                b[side] = {"title": _s(obj.get("title"), 54), "text": _s(obj.get("text"), 240)}
        elif kind == "bars":
            if rb.get("heading"): b["heading"] = _s(rb["heading"], 130)
            if rb.get("note"): b["note"] = _s(rb.get("note"), 220)
            if rb.get("unit"): b["unit"] = _s(rb["unit"], 12)
            items = []
            for it in _list(rb.get("items"), 2, 8, "bars items"):
                if not isinstance(it, dict): raise HtmlSceneError("Each bar must be an object.")
                try: val = max(0.0, float(it.get("value")))
                except Exception: raise HtmlSceneError("Bar values must be numbers.")
                label = _s(it.get("label"), 44)
                if not label: raise HtmlSceneError("Every bar needs a label.")
                items.append({"label": label, "value": round(val, 4), "display": _s(it.get("display") or ("%g" % val), 18)})
            # `value` is numeric for bar scaling; `display` is the original label text.
            b["items"] = items
        elif kind == "timeline":
            if rb.get("heading"): b["heading"] = _s(rb["heading"], 130)
            events = []
            for ev in _list(rb.get("events"), 2, 5, "timeline events"):
                if not isinstance(ev, dict): raise HtmlSceneError("Each event must be an object.")
                title = _s(ev.get("title"), 60); text = _s(ev.get("text"), 120); label = _s(ev.get("time") or ev.get("label"), 24)
                if not title: raise HtmlSceneError("Every timeline event needs a title.")
                events.append({"time": label, "title": title, "text": text})
            b["events"] = events
        elif kind == "quote":
            if not _s(rb.get("text"), 20): raise HtmlSceneError("Quote beat needs text.")
            b["text"] = _s(rb.get("text"), 260)
            if rb.get("attribution"): b["attribution"] = _s(rb.get("attribution"), 100)
        elif kind == "bullets":
            if rb.get("heading"): b["heading"] = _s(rb["heading"], 130)
            items = []
            for it in _list(rb.get("items"), 2, 5, "bullets items"):
                if isinstance(it, str): items.append({"text": _s(it, 100), "note": ""}); continue
                if not isinstance(it, dict): raise HtmlSceneError("Each bullet must be a string or object.")
                text = _s(it.get("text"), 100); note = _s(it.get("note"), 130)
                if not text: raise HtmlSceneError("Every bullet needs text.")
                items.append({"text": text, "note": note})
            b["items"] = items
        out["beats"].append(b)
    if duration_sec:
        out["duration_sec"] = float(duration_sec)
    if scene_title and not out.get("scene_title"):
        out["scene_title"] = scene_title
    return out


def _check_custom_html(html: str) -> None:
    bad = [r"<script\b[^>]*\bsrc\s*=", r"<link\b[^>]*\bhref\s*=\s*['\"]https?:", r"<iframe\b", r"<object\b", r"<embed\b", r"<base\b",
           r"@import\b", r"\bfetch\s*\(", r"XMLHttpRequest", r"WebSocket", r"EventSource", r"sendBeacon", r"window\.open\s*\(", r"file://", r"https?://", r"navigator\.sendBeacon"]
    for pat in bad:
        if re.search(pat, html, re.I):
            raise HtmlSceneError("custom_html must be fully self-contained: forbidden external/network construct (%s). Use inline CSS/JS, data: URIs or text only." % pat)


def validate_spec(raw: Any, *, duration_sec: float = 0.0, scene_title: str = "") -> list[str]:
    try:
        normalize_spec(raw, duration_sec=duration_sec, scene_title=scene_title)
        return []
    except HtmlSceneError as exc:
        return [str(exc)]


def prepare_spec(raw: Any, *, duration_sec: float, scene_title: str = "") -> dict[str, Any]:
    if not (1.0 <= float(duration_sec or 0) <= 180.0):
        raise HtmlSceneError("HTML scenes must be 1–180 seconds long.")
    spec = normalize_spec(raw, duration_sec=duration_sec, scene_title=scene_title)
    spec["duration_sec"] = float(duration_sec)
    spec["scene_title"] = scene_title
    return spec


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def build_document(spec: dict[str, Any], tokens: dict[str, Any], *, width: int, height: int) -> str:
    tokens = normalize_design(tokens)
    css = _read_text(CSS_PATH)
    tokens_css = _tokens_css(tokens)
    beats = spec.get("beats") or []
    if beats and beats[0].get("kind") == "custom_html":
        raw = str(beats[0].get("html") or "")
        style = "<style>%s\nhtml,body{margin:0;width:100%%;height:100%%;overflow:hidden;background:%s}\n</style>" % (tokens_css, tokens["bg"])
        prelude = "<script>(function(){if(typeof window.__seek!=='function'){window.__seek=function(t){if(window.__timeline && typeof window.__timeline.seek==='function') window.__timeline.seek(Math.max(0,t)); else if(window.__timeline && typeof window.__timeline.time==='function') window.__timeline.time(Math.max(0,t));};}if(window.__timeline && typeof window.__seek==='function'){window.__seek(0);window.__ready=true;}})();</script>"
        html = raw
        if re.search(r"</head\s*>", html, re.I):
            html = re.sub(r"</head\s*>", style + "</head>", html, count=1, flags=re.I)
        else:
            html = style + html
        if re.search(r"</body\s*>", html, re.I):
            html = re.sub(r"</body\s*>", prelude + "</body>", html, count=1, flags=re.I)
        else:
            html += prelude
        return html
    gsap = _read_text(GSAP_PATH)
    runtime = _read_text(RUNTIME_PATH)
    data = {"title": spec.get("display_title") or spec.get("title") or spec.get("scene_title") or "",
            "brand": "HTML / MOTION NOTE", "duration_sec": float(spec.get("duration_sec") or 1.0), "beats": beats}
    # Avoid a literal closing script tag breaking the inline data block.
    data_json = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    tokens_json = json.dumps(tokens, ensure_ascii=False).replace("</", "<\\/")
    return ("<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            "<style>" + css + "\n" + tokens_css + "</style></head><body><div id='stage'></div>"
            "<script>" + gsap + "</script><script>window.__VIDEO_SPEC=" + data_json + ";window.__VIDEO_TOKENS=" + tokens_json + ";</script>"
            "<script>" + runtime + "</script></body></html>")


def _node_exe() -> str | None:
    env = str(os.environ.get("KFW_NODE") or "").strip()
    if env and Path(env).is_file():
        return env
    return shutil.which("node") or shutil.which("node.exe")


def _chrome_path() -> str | None:
    env = str(os.environ.get("KFW_CHROME") or "").strip()
    if env and Path(env).is_file():
        return env
    base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local")) / "ms-playwright"
    if base.is_dir():
        for d in sorted((x for x in base.iterdir() if x.is_dir() and x.name.startswith("chromium-")), key=lambda p: p.name, reverse=True):
            for rel in ("chrome-win64/chrome.exe", "chrome-win/chrome.exe"):
                p = d / rel
                if p.is_file():
                    return str(p)
    for p in (Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"), Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe")):
        if p.is_file():
            return str(p)
    return None


def runtime_info() -> dict[str, Any]:
    node = _node_exe(); chrome = _chrome_path(); missing = []
    if not node: missing.append("Node.js")
    try:
        import importlib.util
        if importlib.util.find_spec("playwright") is None:
            pass
    except Exception:
        pass
    if not (ROOT / "node_modules" / "playwright-core").is_dir(): missing.append("playwright-core (npm install)")
    if not GSAP_PATH.is_file(): missing.append("GSAP (npm install)")
    if not chrome: missing.append("Chromium (npx playwright install chromium)")
    if not RENDERER.is_file() or not CSS_PATH.is_file() or not RUNTIME_PATH.is_file(): missing.append("HTML renderer files")
    return {"available": not missing, "engine": "HTML/CSS/GSAP + Playwright Chromium", "free": True, "node": node,
            "chrome": Path(chrome).name if chrome else None, "missing": missing,
            "kinds": [{"id": k, "label": v} for k, v in KIND_LABELS.items()], "max_beats": MAX_BEATS,
            "install_hint": "Run `npm install` in the Kung Fu Whale app folder, then `npx playwright install chromium` if Chromium is missing."}


def render_scene(spec: Any, out_path: str | Path, *, duration_sec: float, width: int, height: int, fps: int,
                 scene_title: str = "", design: dict[str, Any] | None = None, timeout: float | None = None) -> dict[str, Any]:
    info = runtime_info()
    if not info.get("available"):
        raise HtmlSceneError("Local HTML/CSS/GSAP renderer is not ready (%s missing). %s" % (", ".join(info.get("missing") or ["runtime"]), info.get("install_hint") or ""))
    try:
        norm = prepare_spec(spec, duration_sec=duration_sec, scene_title=scene_title)
    except HtmlSceneError:
        raise
    width, height, fps = int(width), int(height), max(1, int(fps))
    if width < 64 or height < 64 or width % 2 or height % 2 or width > 7680 or height > 7680:
        raise HtmlSceneError("Invalid HTML canvas dimensions.")
    tokens = normalize_design(design)
    html = build_document(norm, tokens, width=width, height=height)
    custom = bool(norm["beats"][0].get("kind") == "custom_html")
    out = Path(out_path); out.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    td = Path(tempfile.mkdtemp(prefix="kfw-html-"))
    try:
        doc = td / "scene.html"; doc.write_text(html, encoding="utf-8")
        frame_dir = td / "frames"; frame_dir.mkdir()
        import video_media
        node = _node_exe() or "node"
        cmd = [node, str(RENDERER), "--html", str(doc), "--out", str(out), "--frames-dir", str(frame_dir),
               "--width", str(width), "--height", str(height), "--fps", str(fps), "--duration", "%.3f" % float(duration_sec),
               "--ffmpeg", video_media.ffmpeg_exe(), "--custom", "1" if custom else "0"]
        env = dict(os.environ); env.setdefault("KFW_CHROME", _chrome_path() or "")
        proc = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace",
                              timeout=float(timeout or 600), env=env)
        marker = "KFW_HTML_RESULT "; err_marker = "KFW_HTML_ERROR "; result = None; error = None
        for line in (proc.stdout or "").splitlines():
            if line.startswith(marker):
                try: result = json.loads(line[len(marker):])
                except Exception: pass
            elif line.startswith(err_marker):
                try: error = json.loads(line[len(err_marker):]).get("message", "")
                except Exception: error = line[len(err_marker):]
        if proc.returncode != 0 or not result or not out.is_file() or out.stat().st_size < 500:
            detail = error or ((proc.stderr or "") + "\n" + (proc.stdout or "")).strip()[-1600:]
            raise HtmlSceneError("HTML scene rendering failed: %s" % detail[:2000])
        result["theme"] = tokens.get("preset"); result["free"] = True
        result["render_seconds"] = round(time.monotonic() - started, 2)
        result["html_bytes"] = len(html.encode("utf-8")); result["mode"] = "custom-sandboxed" if custom else "structured"
        return result
    except subprocess.TimeoutExpired:
        raise HtmlSceneError("HTML scene rendering timed out after %ss." % timeout)
    finally:
        shutil.rmtree(td, ignore_errors=True)


def planner_guide() -> str:
    return """HTML/CSS/GSAP + PLAYWRIGHT SCENES (free local motion graphics)
Use visual_mode="html" with a scene `html` object when the topic benefits from web-style motion design: product/UI stories, app or website explainers, SaaS/startup concepts, data storytelling, social-style kinetic typography, feature cards, metrics, comparison panels, charts, timelines, quote cards and fast-paced list recaps. Prefer Manim for equations, symbolic deduction, precise graphs, authentic Chinese/English character-history and glyph evolution; prefer generated/H3 only for photorealistic atmosphere. A plan may mix all free renderers and paid footage, but ALL scenes share ONE `design_system`.

PROJECT-WIDE DESIGN SYSTEM (top-level plan field; both Manim and HTML consume it):
"design_system": {"preset":"paper|midnight|chalk|ocean", "font":"sans|serif|kai", "radius":22, "motion":"editorial|snappy|calm", optional overrides "bg","surface","ink","muted","accent","accent2","line" as #RRGGBB}.
The preset maps Manim to the same palette; every Manim scene in a mixed project MUST use its theme = design_system.preset. Do not assign different themes to different scenes.

HTML SCOREBOARD shape: {"title":"scene title","beats":[...]} — 1–8 beats, each with "kind", optional "weight" 0.2–3, optional "kicker","keywords":["word"] and kind-specific fields. Content is data only; never put raw HTML inside structured kinds. Keep headings short (≤ 18 Chinese chars or ~60 Latin chars), card body ≤ 40 Chinese chars (~110 Latin), steps body ≤ 45 Chinese chars, so layouts fit both landscape and portrait.
Supported kinds:
- title: {"kind":"title","kicker":"...","text":"opening line","subtitle":"..."} (one large opening card; text supports \\n for line breaks)
- kinetic: {"kind":"kinetic","kicker":"...","text":"short punchy statement","subtitle":"..."} (word/character stagger; use for hooks & social-style takeaways)
- cards: {"kind":"cards","heading":"...","cards":[{"title":"...","body":"...","glyph":"医"}]} — 2–4 cards, one-line key points
- stats: {"kind":"stats","heading":"...","items":[{"value":"120s","label":"...","note":"..."}]} — 2–4 metrics; numeric values count up automatically
- steps: {"kind":"steps","heading":"...","items":[{"title":"...","body":"..."}]} — 2–5 numbered steps
- compare: {"kind":"compare","heading":"...","left":{"title":"...","text":"..."},"right":{"title":"...","text":"..."},"note":"..."}
- bars: {"kind":"bars","heading":"...","unit":"%","items":[{"label":"...","value":42,"display":"42%"}]} — 2–8 numeric bars
- timeline: {"kind":"timeline","heading":"...","events":[{"time":"618","title":"...","text":"..."}]} — 2–5 events
- quote: {"kind":"quote","kicker":"...","text":"...","attribution":"..."}
- bullets: {"kind":"bullets","heading":"...","items":[{"text":"...","note":"..."}]} — 2–5 bullets
- custom_html (only when structured kinds cannot express the idea; ONE beat, no other beats): {"kind":"custom_html","html":"<!DOCTYPE html>...self-contained full page with inline CSS/JS + GSAP or CSS/JS animation..."}.
  Custom page contract: at load, set window.__timeline to a paused GSAP timeline (or any object with .seek(seconds)); it will be seeked deterministically. Do NOT use network/local resources (no http/file URLs, fetch, XHR, iframes, external fonts/scripts). Use system fonts, inline SVG, canvas, CSS, data URIs only. The renderer runs it offline in a sandboxed browser.

For every html scene also provide visual_prompt (plain-language description) and teaching_note like other scenes. Rendering is free via local Playwright Chromium; do not create a MiniMax video/image proposal for an html scene unless the user explicitly wants a paid live-action alternative. Use dense narration elsewhere. Keep one narrative idea per beat and check that the visual text reinforces the narration rather than duplicating whole sentences."""
