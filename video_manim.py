# -*- coding: utf-8 -*-
"""Free, local Manim renderer for Video Studio.

DeepSeek plans a compact, declarative animation scoreboard for scenes that are
clearer as vector animation than as photorealistic footage (formula derivations,
graphs, etymology, timelines, and simple process diagrams).  This module:

* validates that scoreboard (never accepts arbitrary Python from the model/user);
* compiles it to a small, audited Manim Community ``Scene`` in a temporary folder;
* renders an MP4 locally with no MiniMax request and no API charge;
* normalises the result to the project's exact canvas, frame rate and duration.

Manim is an optional dependency.  ``runtime_info()`` reports exactly what is
missing and gives the install hint; everything else in Video Studio works without
it.  The generated scene is intentionally declarative: the model chooses content
and block types, while layout, fonts, overflow handling and animation remain in
this reviewed renderer.
"""
from __future__ import annotations

import ast
import copy
import importlib.metadata
import importlib.util
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from functools import lru_cache
from pathlib import Path
from typing import Any

DEFAULT_THEME = "midnight"
MAX_SPEC_BYTES = 64 * 1024
MAX_BEATS = 8
DEFAULT_TIMEOUT_SECONDS = float(os.environ.get("KFW_MANIM_TIMEOUT", "240") or 240)
DRAFT_LONG_EDGE = 1280

THEMES: dict[str, dict[str, str]] = {
    "midnight": {
        "label": "Midnight Lab",
        "bg": "#07111F", "panel": "#0F2037", "ink": "#F6F1E7", "muted": "#A9BED4",
        "accent": "#5FE1C0", "accent2": "#FFC857", "line": "#2C4868", "bad": "#FF7A90",
    },
    "paper": {
        "label": "Paper & Ink",
        "bg": "#F5EFE2", "panel": "#FFF9EF", "ink": "#172943", "muted": "#516177",
        "accent": "#0B7475", "accent2": "#BC462C", "line": "#D3C7B2", "bad": "#A82C45",
    },
    "chalk": {
        "label": "Green Chalkboard",
        "bg": "#10231C", "panel": "#1C352B", "ink": "#F6F1DC", "muted": "#ADC6B6",
        "accent": "#F6D56A", "accent2": "#7AD8C1", "line": "#355347", "bad": "#FF9A84",
    },
    "ocean": {
        "label": "Ocean Glass",
        "bg": "#061A2A", "panel": "#0C2D46", "ink": "#F4FAFF", "muted": "#9FC2DB",
        "accent": "#7DD3FC", "accent2": "#F9A8D4", "line": "#28526D", "bad": "#FF8C9C",
    },
}

KINDS: dict[str, str] = {
    "title": "Title card",
    "quote": "Quoted source / classical citation",
    "formula": "Formula reveal",
    "steps": "Step-by-step derivation",
    "character": "Character anatomy",
    "evolution": "Glyph / word evolution",
    "glyph_evolution": "Historical glyph writing",
    "word": "Word-root breakdown",
    "plot": "Function graph",
    "compare": "Compare / misconception",
    "bullets": "Key-point list",
    "timeline": "Timeline",
    "flow": "Process / logic flow",
}

# Only these bundled, audited SVG glyphs may be named by a scoreboard.  A
# scoreboard never supplies filesystem paths, so rendering cannot read arbitrary
# local files through an SVG reference.
MANIM_ASSETS_DIR = Path(__file__).resolve().parent / "manim_assets"
MANIM_ASSETS: dict[str, str] = {
    "oracle-yi": "yi-oracle-outline.svg",
    "seal-yi": "yi-seal.svg",
    "slip-yi": "yi-slip.svg",
    "seal-yi-complex": "yi-seal-complex.svg",
}

# Kept short enough to fit in the planner system prompt; the validator below is
# the source of truth for detailed limits.
PLANNER_GUIDE = """\
MANIM SCOREBOARD (visual_mode="manim") — free, local, deterministic vector animation.
Use it aggressively whenever the beat is abstract, notational, graphical, textual or structural:
  • math/physics: formulas, derivations, limits, graphs, slopes/tangents, units, multi-step algebra;
  • Chinese character history: old vs modern glyphs, components and meanings, cautious etymology;
  • English word history / morphology: roots, affixes, cognates, Latin/Greek → modern word journeys;
  • timelines, labelled processes, classification, misconception-vs-correct comparisons, recaps.
Prefer generated video only for human emotion, real places/objects, performance, or photorealistic motion.
A mixed lesson can freely combine both. A manim scene should have visual_mode="manim" and a `manim` object.
Set a plain-language `visual_prompt` too (for screen readers / plan review); `video_prompt`/`image_prompt` are not used for a manim beat. A classical quotation card should use kind="quote" with text and source.
Do not put any scene-design instructions in the Manim object; use only its schema fields.
ONLY these Manim beat kinds are valid: title, quote, formula, steps, character, evolution, glyph_evolution, word, plot, compare, bullets, timeline, flow. HTML renderer kinds (kinetic, cards, stats, bars, custom_html, etc.) are NOT valid in Manim — never use them in a manim scene. Every beat MUST include the content fields for its kind (for example quote requires text + source; title requires text; bullets requires items). Do not emit a kind-only beat.

manim = {
  "title": "short lesson title (shown small in the header)",
  "theme": "midnight|paper|chalk|ocean",
  "beats": [  # 1–8 ordered animation beats; each beat gets a share of this scene's duration (weight 0.25–4, default 1)
    {"kind": "title", "text": "big opening line", "subtitle": "optional small line", "kicker": "optional eyebrow"},
    {"kind": "quote", "text": "short classical quotation", "source": "《说文解字》", "heading": "optional heading", "note": "optional takeaway"},
    {"kind": "formula", "heading": "optional slide heading", "label": "optional panel label", "tex": "f'(x)=\\\\lim_{h\\\\to 0}\\\\frac{f(x+h)-f(x)}{h}", "note": "optional short takeaway"},
    {"kind": "steps", "heading": "step-by-step", "steps": [{"tex": "f(x+h)=(x+h)^2", "text": "optional plain caption"}, {"text": "text-only step is allowed"}]},
    {"kind": "character", "heading": "inside the character", "glyph": "醫", "parts": [{"glyph": "酉", "label": "wine jar", "note": "optional short hint"}], "note": "optional takeaway"},
    {"kind": "evolution", "heading": "how the form changed", "stages": [{"glyph": "醫", "label": "traditional", "note": "brief"}, {"glyph": "医", "label": "simplified", "note": "brief"}], "note": "optional takeaway"},
    {"kind": "glyph_evolution", "heading": "written forms over time", "stages": [{"glyph": "醫", "label": "traditional", "note": "written on its own card"}, {"glyph": "医", "label": "simplified", "note": "each form is written, not morphed"}], "note": "optional takeaway (use stage `image`: oracle-yi|seal-yi|slip-yi|seal-yi-complex for bundled historical glyphs)"},
    {"kind": "word", "heading": "word origin", "word": "calculate", "pronunciation": "/ˈkælkjəleɪt/", "parts": [{"text": "calculus", "label": "Latin · pebble", "note": "optional short hint"}], "note": "optional takeaway"},
    {"kind": "plot", "heading": "see the slope", "function": "x**2", "x_min": -3, "x_max": 3, "y_min": -1, "y_max": 9, "tangent_at": 3, "formula": "f(x)=x^2", "caption": "optional takeaway", "note": "optional footer"},
    {"kind": "compare", "heading": "common mistake", "left": {"title": "not allowed", "tex": "0/0", "text": "optional explanation", "tone": "bad"}, "right": {"title": "valid path", "text": "cancel h first, then let h→0"}, "note": "optional takeaway"},
    {"kind": "bullets", "heading": "three things to keep", "items": ["short point one", {"text": "short point two", "note": "optional supporting line"}]},
    {"kind": "timeline", "heading": "how it travelled", "events": [{"label": "Latin", "title": "calculus", "note": "small counting stone"}, {"label": "English", "title": "calculate", "note": "to compute"}]},
    {"kind": "flow", "heading": "why it works", "nodes": [{"label": "given", "note": "f(x)=x²"}, {"label": "expand", "note": "x²+2xh+h²"}, {"label": "limit", "note": "f′(x)=2x"}]}
  ]
}
Rules: limit a lesson to 1–5 beats for a 5–15s scene (up to 8 only for longer scenes); keep each beat to one idea;
formula `tex` is LaTeX math without surrounding $; `function` is a safe expression in x using **, sin, cos, tan, sqrt, exp, log, ln, abs, pi;
keep notes under ~140 characters (shorter for portrait video); every `steps` item needs `tex` or `text`. A `steps` block should have 1–5 items.
For Chinese glyph history, `glyph_evolution` writes each stage independently (Write/Create style) rather than morphing unlike shapes: each stage has a `glyph` or a bundled `image` key, plus `label`; use 2–5 stages. It is ideal for 甲骨文 → 小篆 → 简帛 → 楷书/简体 sequences.
For a pure math/physics deduction lesson, plan most or all scenes as manim. For etymology, visualise the glyph/word structure with character/evolution/word/timeline beats. Budget field: each manim scene costs 0 for video and image APIs (only narration TTS and optional music apply)."""


class ManimError(Exception):
    """A user-facing local Manim error (validation, runtime or render failure)."""


# ---------------------------------------------------------------------------
# Optional runtime discovery
# ---------------------------------------------------------------------------

def _candidate_latex_bins() -> list[Path]:
    bins: list[Path] = []
    explicit = str(os.environ.get("KFW_MANIM_LATEX") or "").strip().strip('"')
    if explicit:
        p = Path(explicit).expanduser()
        bins.append(p.parent if p.is_file() else p)
    for exe in ("latex", "xelatex", "pdflatex"):
        found = shutil.which(exe)
        if found:
            bins.append(Path(found).parent)
    local = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
    roaming = Path(os.environ.get("APPDATA") or (Path.home() / "AppData" / "Roaming"))
    for base in (local / "Programs" / "TinyTeX", roaming / "TinyTeX", Path.home() / ".TinyTeX",
                 Path("C:/Program Files/TinyTeX"), Path("C:/Program Files (x86)/TinyTeX")):
        for sub in ("TinyTeX/bin/windows", "bin/windows", "bin/x64", "bin"):
            bins.append(base / sub)
    # Standard TeX Live / MiKTeX locations (best effort; no recursive scan).
    for base in (Path("C:/texlive"), Path("C:/Program Files/MiKTeX/miktex/bin/x64"),
                 Path("C:/Program Files/MiKTeX/miktex/bin")):
        if base.is_dir():
            if base.name == "texlive":
                for year_dir in sorted(base.iterdir(), reverse=True):
                    bins.append(year_dir / "bin" / "windows")
            else:
                bins.append(base)
    out: list[Path] = []
    seen: set[str] = set()
    for b in bins:
        try:
            key = str(b.resolve()).lower()
        except OSError:
            key = str(b).lower()
        if key not in seen:
            seen.add(key)
            out.append(b)
    return out


def _find_latex() -> tuple[Path | None, Path | None]:
    for b in _candidate_latex_bins():
        try:
            latex = b / "latex.exe"
            dvisvgm = b / "dvisvgm.exe"
            if not latex.is_file():
                latex = b / "latex"
                dvisvgm = b / "dvisvgm"
            if latex.is_file() and dvisvgm.is_file():
                return latex, b
        except OSError:
            continue
    return None, None


def _pick_font() -> str | None:
    try:
        import manimpango
        fonts = list(manimpango.list_fonts())
    except Exception:
        return None
    wanted = ["Microsoft YaHei", "Microsoft YaHei UI", "Noto Sans CJK SC", "Noto Sans SC",
              "Source Han Sans SC", "PingFang SC", "Hiragino Sans GB", "WenQuanYi Micro Hei",
              "SimHei", "Arial Unicode MS", "DejaVu Sans"]
    lower = {f.lower(): f for f in fonts}
    for name in wanted:
        if name.lower() in lower:
            return lower[name.lower()]
    return None


def _manim_installed() -> tuple[bool, str | None]:
    try:
        spec = importlib.util.find_spec("manim")
    except Exception:
        spec = None
    if spec is None:
        return False, None
    try:
        return True, importlib.metadata.version("manim")
    except Exception:
        return True, "installed"


def _install_hint() -> str:
    return ("Install the free Manim renderer with `python -m pip install -r requirements-manim.txt`. "
            "For formula typesetting also install a small LaTeX (TinyTeX recommended) and run "
            "`tlmgr install standalone preview amsmath amsfonts babel-english dvisvgm`; "
            "set KFW_MANIM_LATEX to the LaTeX bin folder if it is not on PATH.")


@lru_cache(maxsize=1)
def runtime_info() -> dict[str, Any]:
    """Return the cached local rendering capability snapshot (never contains secrets)."""
    installed, version = _manim_installed()
    latex, bin_dir = _find_latex()
    font = _pick_font() if installed else None
    missing: list[str] = []
    if not installed:
        missing.append("manim")
    if latex is None:
        missing.append("latex + dvisvgm")
    available = bool(installed and latex is not None)
    info: dict[str, Any] = {
        "available": available,
        "engine": "Manim Community",
        "manim_installed": installed,
        "manim_version": version,
        "latex": str(latex) if latex else None,
        "dvisvgm": str(bin_dir / "dvisvgm.exe") if bin_dir and (bin_dir / "dvisvgm.exe").is_file() else (str(bin_dir / "dvisvgm") if bin_dir else None),
        "latex_bin": str(bin_dir) if bin_dir else None,
        "font": font,
        "missing": missing,
        "install_hint": _install_hint() if not available else "",
        "free": True,
        "themes": [{"id": k, "label": v["label"]} for k, v in THEMES.items()],
        "kinds": [{"id": k, "label": v} for k, v in KINDS.items()],
        "draft_long_edge": DRAFT_LONG_EDGE,
        "max_beats": MAX_BEATS,
    }
    return info


def clear_runtime_cache() -> None:
    runtime_info.cache_clear()


def require_runtime() -> dict[str, Any]:
    info = runtime_info()
    if not info.get("available"):
        raise ManimError("Local Manim is not ready (%s missing). %s" % (
            ", ".join(info.get("missing") or ["runtime"]), info.get("install_hint") or _install_hint()))
    return info


def _safe_subprocess_env(extra_bin: str | None = None) -> dict[str, str]:
    """Minimal environment so unrelated API keys never flow into the renderer."""
    keep = ("SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT", "TEMP", "TMP", "TMPDIR", "USERPROFILE",
            "HOME", "HOMEDRIVE", "HOMEPATH", "LOCALAPPDATA", "APPDATA", "PROGRAMDATA",
            "PROGRAMFILES", "PROGRAMFILES(X86)", "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE",
            "PATH")
    env = {k: os.environ[k] for k in keep if os.environ.get(k)}
    prefix = extra_bin or ""
    env["PATH"] = (prefix + os.pathsep if prefix else "") + env.get("PATH", "")
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    env["MANIM_QUIET"] = "1"
    return env


# ---------------------------------------------------------------------------
# Declarative scoreboard normalisation and validation
# ---------------------------------------------------------------------------

def _clean(value: Any, n: int) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f\x7f]+", " ", str(value or ""))).strip()[:n]


def _safe_float(value: Any, default: float | None = None) -> float | None:
    if value is None or value == "":
        return default
    try:
        out = float(value)
        return out if math.isfinite(out) else default
    except Exception:
        return default


_EXPR_NAMES = {"x", "sin", "cos", "tan", "asin", "acos", "atan", "sinh", "cosh", "tanh",
               "sqrt", "exp", "log", "ln", "abs", "pi", "e"}
_EXPR_FUNCS = {"sin": math.sin, "cos": math.cos, "tan": math.tan, "asin": math.asin,
               "acos": math.acos, "atan": math.atan, "sinh": math.sinh, "cosh": math.cosh,
               "tanh": math.tanh, "sqrt": math.sqrt, "exp": math.exp, "log": math.log,
               "ln": math.log, "abs": abs}
_EXPR_CONSTS = {"pi": math.pi, "e": math.e}


def _normalise_expression(expr: str) -> str:
    return str(expr or "").strip().replace("^", "**")


def _check_expression(expr: str) -> tuple[bool, str]:
    raw = _normalise_expression(expr)
    if not raw or len(raw) > 160:
        return False, "function must be a non-empty expression under 160 characters"
    try:
        tree = ast.parse(raw, mode="eval")
    except SyntaxError as exc:
        return False, "function is not valid: %s" % exc.msg
    for node in ast.walk(tree):
        if isinstance(node, (ast.Expression, ast.Load)):
            continue
        if isinstance(node, (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.Mod, ast.UAdd, ast.USub)):
            continue
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.Mod)):
            continue
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            continue
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            continue
        if isinstance(node, ast.Name) and node.id in _EXPR_NAMES:
            continue
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _EXPR_FUNCS:
            if node.keywords:
                return False, "function calls cannot use keyword arguments"
            continue
        return False, "function can use only x, numbers, + - * / ** % and sin/cos/tan/sqrt/exp/log/ln/abs"
    return True, ""


def _eval_function(expr: str, x: float) -> float:
    raw = _normalise_expression(expr)
    ns = {"__builtins__": {}, "x": x, **_EXPR_FUNCS, **_EXPR_CONSTS}
    try:
        value = float(eval(compile(ast.parse(raw, mode="eval"), "<manim-plot>", "eval"), ns, {}))
        return value
    except Exception:
        return math.nan


def _auto_y_range(expr: str, x_min: float, x_max: float) -> tuple[float, float]:
    vals: list[float] = []
    for i in range(81):
        x = x_min + (x_max - x_min) * i / 80.0
        y = _eval_function(expr, x)
        if math.isfinite(y) and abs(y) < 1e6:
            vals.append(y)
    if not vals:
        return -2.0, 4.0
    lo, hi = min(vals), max(vals)
    if hi - lo < 0.5:
        lo -= 0.5; hi += 0.5
    pad = (hi - lo) * 0.14
    lo -= pad; hi += pad
    return round(lo, 3), round(hi, 3)


def _norm_side(raw: Any) -> dict[str, Any]:
    if isinstance(raw, str):
        raw = {"text": raw}
    if not isinstance(raw, dict):
        return {"title": "", "text": "", "tex": "", "tone": ""}
    return {"title": _clean(raw.get("title"), 48), "text": _clean(raw.get("text"), 320),
            "tex": _clean(raw.get("tex"), 400), "tone": _clean(raw.get("tone"), 12).lower()}


def normalize_spec(spec: Any) -> dict[str, Any]:
    """Coerce a scoreboard into canonical field names, applying conservative limits."""
    if not isinstance(spec, dict):
        raise ManimError("The Manim scoreboard must be an object.")
    if len(json.dumps(spec, ensure_ascii=False)) > MAX_SPEC_BYTES:
        raise ManimError("This Manim scoreboard is too large (limit 64 KB).")
    theme = str(spec.get("theme") or DEFAULT_THEME).strip().lower()
    if theme not in THEMES:
        theme = DEFAULT_THEME
    beats_in = spec.get("beats")
    beats_out: list[dict[str, Any]] = []
    if isinstance(beats_in, list):
        for raw in beats_in[:MAX_BEATS + 4]:
            if not isinstance(raw, dict):
                continue
            kind = str(raw.get("kind") or "").strip().lower()
            b: dict[str, Any] = {"kind": kind}
            weight = _safe_float(raw.get("weight"), 1.0) or 1.0
            b["weight"] = round(max(0.25, min(4.0, weight)), 3)
            heading = _clean(raw.get("heading"), 90)
            note = _clean(raw.get("note"), 260)
            if heading:
                b["heading"] = heading
            if note:
                b["note"] = note
            if kind == "title":
                b.update({"text": _clean(raw.get("text") or raw.get("title"), 120),
                          "subtitle": _clean(raw.get("subtitle"), 200),
                          "kicker": _clean(raw.get("kicker"), 60)})
            elif kind == "quote":
                b.update({"text": _clean(raw.get("text") or raw.get("quote") or raw.get("quote_text"), 360),
                          "source": _clean(raw.get("source") or raw.get("cite") or raw.get("citation"), 100)})
            elif kind == "formula":
                b.update({"tex": _clean(raw.get("tex"), 600), "label": _clean(raw.get("label"), 56)})
            elif kind == "steps":
                steps: list[dict[str, Any]] = []
                for item in raw.get("steps") or []:
                    if isinstance(item, str):
                        item = {"text": item}
                    if not isinstance(item, dict):
                        continue
                    steps.append({"tex": _clean(item.get("tex"), 420), "text": _clean(item.get("text"), 260),
                                  "note": _clean(item.get("note"), 160), "emphasis": bool(item.get("emphasis"))})
                b["steps"] = steps
            elif kind == "character":
                parts = []
                for part in raw.get("parts") or []:
                    if isinstance(part, str):
                        part = {"glyph": part, "label": part}
                    if not isinstance(part, dict):
                        continue
                    parts.append({"glyph": _clean(part.get("glyph"), 24), "label": _clean(part.get("label"), 80),
                                  "note": _clean(part.get("note"), 120)})
                b.update({"glyph": _clean(raw.get("glyph"), 24), "parts": parts,
                          "label": _clean(raw.get("label"), 48)})
            elif kind == "evolution":
                stages = []
                for st in raw.get("stages") or []:
                    if not isinstance(st, dict):
                        continue
                    stages.append({"glyph": _clean(st.get("glyph"), 40), "label": _clean(st.get("label"), 48),
                                   "note": _clean(st.get("note"), 150)})
                b["stages"] = stages
            elif kind == "glyph_evolution":
                stages = []
                for st in raw.get("stages") or []:
                    if not isinstance(st, dict):
                        continue
                    stages.append({"glyph": _clean(st.get("glyph"), 40), "image": _clean(st.get("image"), 40).lower(),
                                   "label": _clean(st.get("label"), 48), "note": _clean(st.get("note"), 150)})
                b["stages"] = stages
            elif kind == "word":
                parts = []
                for part in raw.get("parts") or []:
                    if isinstance(part, str):
                        part = {"text": part, "label": part}
                    if not isinstance(part, dict):
                        continue
                    parts.append({"text": _clean(part.get("text"), 56), "label": _clean(part.get("label"), 80),
                                  "note": _clean(part.get("note"), 120)})
                b.update({"word": _clean(raw.get("word"), 56), "pronunciation": _clean(raw.get("pronunciation"), 80),
                          "parts": parts})
            elif kind == "plot":
                x_min = _safe_float(raw.get("x_min"), -3.0)
                x_max = _safe_float(raw.get("x_max"), 3.0)
                if x_min is None or x_max is None or x_max <= x_min:
                    x_min, x_max = -3.0, 3.0
                expr = _normalise_expression(_clean(raw.get("function"), 160))
                y_min = _safe_float(raw.get("y_min"))
                y_max = _safe_float(raw.get("y_max"))
                if y_min is None or y_max is None or y_max <= y_min:
                    y_min, y_max = _auto_y_range(expr, x_min, x_max) if _check_expression(expr)[0] else (-2.0, 4.0)
                b.update({"function": expr, "x_min": round(x_min, 4), "x_max": round(x_max, 4),
                          "y_min": round(y_min, 4), "y_max": round(y_max, 4), "formula": _clean(raw.get("formula"), 500),
                          "tangent_at": _safe_float(raw.get("tangent_at")), "caption": _clean(raw.get("caption"), 220)})
            elif kind == "compare":
                b.update({"left": _norm_side(raw.get("left")), "right": _norm_side(raw.get("right"))})
            elif kind == "bullets":
                items = []
                for item in raw.get("items") or []:
                    if isinstance(item, str):
                        item = {"text": item}
                    if not isinstance(item, dict):
                        continue
                    items.append({"text": _clean(item.get("text"), 280), "note": _clean(item.get("note"), 180)})
                b["items"] = items
            elif kind == "timeline":
                events = []
                for ev in raw.get("events") or []:
                    if not isinstance(ev, dict):
                        continue
                    events.append({"label": _clean(ev.get("label"), 40), "title": _clean(ev.get("title"), 80),
                                   "note": _clean(ev.get("note"), 140)})
                b["events"] = events
            elif kind == "flow":
                nodes = []
                for nd in raw.get("nodes") or []:
                    if isinstance(nd, str):
                        nd = {"label": nd}
                    if not isinstance(nd, dict):
                        continue
                    nodes.append({"label": _clean(nd.get("label"), 100), "note": _clean(nd.get("note"), 140)})
                b["nodes"] = nodes
            beats_out.append(b)
    return {"title": _clean(spec.get("title"), 120), "theme": theme, "beats": beats_out}


def validate_spec(spec: Any, duration_sec: float | None = None, *, raw: bool = False) -> list[str]:
    """Return human-readable validation errors; an empty list means renderable."""
    try:
        data = spec if (raw and isinstance(spec, dict)) else normalize_spec(spec)
    except ManimError as exc:
        return [str(exc)]
    errors: list[str] = []
    beats = data.get("beats") or []
    if not beats:
        errors.append("Add at least one animation beat (a title or formula is a good start).")
        return errors
    if len(beats) > MAX_BEATS:
        errors.append("A scene can contain at most %d Manim beats." % MAX_BEATS)
    if duration_sec is not None:
        try:
            dur = float(duration_sec)
            if dur < 1.0:
                errors.append("Manim scenes need at least 1 second of screen time.")
            elif len(beats) > max(1, int(dur / 0.8)):
                errors.append("%d beats are too dense for a %.1fs scene; reduce beats or lengthen the scene." % (len(beats), dur))
        except Exception:
            pass
    for i, b in enumerate(beats, 1):
        kind = b.get("kind")
        label = "Beat %d (%s)" % (i, kind or "unknown")
        if kind not in KINDS:
            errors.append("%s: unknown kind. Choose one of: %s." % (label, ", ".join(KINDS)))
            continue
        if kind == "title":
            if not b.get("text"):
                errors.append("%s: title needs `text`." % label)
        elif kind == "quote":
            if not b.get("text"):
                errors.append("%s: quote needs `text` (the quoted passage)." % label)
            if not b.get("source"):
                errors.append("%s: quote needs `source` (for example 《说文解字》)." % label)
        elif kind == "formula":
            if not b.get("tex"):
                errors.append("%s: formula needs `tex` (LaTeX, without surrounding $)." % label)
        elif kind == "steps":
            items = b.get("steps") or []
            if not 1 <= len(items) <= 5:
                errors.append("%s: use 1–5 steps." % label)
            for j, it in enumerate(items, 1):
                if not it.get("tex") and not it.get("text"):
                    errors.append("%s step %d: needs `tex` or `text`." % (label, j))
        elif kind == "character":
            if not b.get("glyph"):
                errors.append("%s: character needs a `glyph`." % label)
            if len(b.get("parts") or []) > 4:
                errors.append("%s: use at most 4 parts." % label)
            for j, part in enumerate(b.get("parts") or [], 1):
                if not part.get("glyph") or not part.get("label"):
                    errors.append("%s part %d: needs `glyph` and `label`." % (label, j))
        elif kind == "evolution":
            stages = b.get("stages") or []
            if not 2 <= len(stages) <= 4:
                errors.append("%s: evolution needs 2–4 stages." % label)
            for j, st in enumerate(stages, 1):
                if not st.get("glyph") or not st.get("label"):
                    errors.append("%s stage %d: needs `glyph` and `label`." % (label, j))
        elif kind == "glyph_evolution":
            stages = b.get("stages") or []
            if not 2 <= len(stages) <= 5:
                errors.append("%s: glyph_evolution needs 2–5 stages." % label)
            for j, st in enumerate(stages, 1):
                if not st.get("glyph") and not st.get("image"):
                    errors.append("%s stage %d: needs `glyph` or a bundled `image`." % (label, j))
                if st.get("image") and st["image"] not in MANIM_ASSETS:
                    errors.append("%s stage %d: unknown image. Available: %s." % (label, j, ", ".join(MANIM_ASSETS)))
                if not st.get("label"):
                    errors.append("%s stage %d: needs a `label`." % (label, j))
                if st.get("image") and st["image"] in MANIM_ASSETS and not (MANIM_ASSETS_DIR / MANIM_ASSETS[st["image"]]).is_file():
                    errors.append("%s stage %d: bundled glyph asset is missing on disk." % (label, j))
        elif kind == "word":
            if not b.get("word"):
                errors.append("%s: word beat needs a `word`." % label)
            if len(b.get("parts") or []) > 4:
                errors.append("%s: use at most 4 word parts." % label)
            for j, part in enumerate(b.get("parts") or [], 1):
                if not part.get("text") or not part.get("label"):
                    errors.append("%s part %d: needs `text` and `label`." % (label, j))
        elif kind == "plot":
            ok, msg = _check_expression(b.get("function") or "")
            if not ok:
                errors.append("%s: %s." % (label, msg))
            xmin, xmax, ymin, ymax = b.get("x_min"), b.get("x_max"), b.get("y_min"), b.get("y_max")
            if not all(isinstance(v, (int, float)) for v in (xmin, xmax, ymin, ymax)):
                errors.append("%s: plot needs numeric x_min/x_max/y_min/y_max." % label)
            elif xmax <= xmin or ymax <= ymin:
                errors.append("%s: plot ranges must have max greater than min." % label)
            elif xmax - xmin > 200 or ymax - ymin > 10000:
                errors.append("%s: plot range is too large; use a focused window." % label)
            tx = b.get("tangent_at")
            if tx is not None:
                if not isinstance(tx, (int, float)):
                    errors.append("%s: `tangent_at` must be numeric." % label)
                elif isinstance(xmin, (int, float)) and isinstance(xmax, (int, float)) and not (xmin <= tx <= xmax):
                    errors.append("%s: `tangent_at` must lie between x_min and x_max." % label)
                else:
                    y0 = _eval_function(b.get("function") or "", float(tx))
                    eps = 1e-4 * max(1.0, abs(float(tx)))
                    slope = (_eval_function(b.get("function") or "", float(tx) + eps) - _eval_function(b.get("function") or "", float(tx) - eps)) / (2 * eps)
                    if not (math.isfinite(y0) and math.isfinite(slope)):
                        errors.append("%s: the function or its slope is undefined at `tangent_at`." % label)
        elif kind == "compare":
            for side in ("left", "right"):
                obj = b.get(side) or {}
                if not obj.get("title") and not obj.get("text") and not obj.get("tex"):
                    errors.append("%s: %s side needs a title, text or tex." % (label, side))
        elif kind == "bullets":
            items = b.get("items") or []
            if not 1 <= len(items) <= 5:
                errors.append("%s: use 1–5 bullet items." % label)
            for j, it in enumerate(items, 1):
                if not it.get("text"):
                    errors.append("%s item %d: text is empty." % (label, j))
        elif kind == "timeline":
            events = b.get("events") or []
            if not 2 <= len(events) <= 5:
                errors.append("%s: timeline needs 2–5 events." % label)
            for j, ev in enumerate(events, 1):
                if not ev.get("label") or not ev.get("title"):
                    errors.append("%s event %d: needs `label` and `title`." % (label, j))
        elif kind == "flow":
            nodes = b.get("nodes") or []
            if not 2 <= len(nodes) <= 5:
                errors.append("%s: flow needs 2–5 nodes." % label)
            for j, nd in enumerate(nodes, 1):
                if not nd.get("label"):
                    errors.append("%s node %d: label is empty." % (label, j))
    return errors


def prepare_spec(spec: Any, *, duration_sec: float | None = None, scene_title: str = "") -> dict[str, Any]:
    data = normalize_spec(spec)
    if not data.get("title"):
        data["title"] = _clean(scene_title, 120) or "Manim lesson"
    errors = validate_spec(data, duration_sec)
    if errors:
        raise ManimError("Manim scoreboard needs attention: " + " ".join(errors[:4]))
    return data


def evaluate_plot(expr: str, x: float) -> float:
    return _eval_function(expr, x)


def output_dimensions(width: int, height: int, fps: int, *, quality: str = "standard") -> tuple[int, int, int]:
    """Even H.264 dimensions; draft reduces the long edge to 1280 while preserving aspect."""
    w, h = max(64, int(width)), max(64, int(height))
    f = max(1, int(fps))
    if str(quality or "standard").lower() == "draft":
        long_edge = max(w, h)
        scale = min(1.0, DRAFT_LONG_EDGE / max(1, long_edge))
        w, h = int(round(w * scale)), int(round(h * scale))
    w -= w % 2
    h -= h % 2
    return max(64, w), max(64, h), f


# ---------------------------------------------------------------------------
# Audited Manim scene runtime.  The generated file contains no user code: values
# are JSON data and are only ever used as text / numbers / validated math.
# ---------------------------------------------------------------------------

_RUNTIME_TEMPLATE = r'''# Generated by Kung Fu Whale Video Studio. Audited declarative Manim runtime.
import json
import math
import re
from manim import *

config.pixel_width = __WIDTH__
config.pixel_height = __HEIGHT__
config.frame_rate = __FPS__
config.frame_height = 8.0
config.frame_width = 8.0 * float(__WIDTH__) / float(__HEIGHT__)

SPEC = json.loads(__SPEC_JSON__)
ASSET_FILES = json.loads(__ASSET_FILES__)
THEME = json.loads(__THEME_JSON__)
FONT = __FONT_FAMILY__
TOTAL_DURATION = __DURATION__
BEATS = SPEC.get("beats") or []

BG = THEME["bg"]; PANEL = THEME["panel"]; INK = THEME["ink"]; MUTED = THEME["muted"]
ACCENT = THEME["accent"]; ACCENT2 = THEME["accent2"]; LINE = THEME["line"]; BAD = THEME["bad"]
W = float(config.frame_width); H = float(config.frame_height)
WIDE = W >= 8.5
CONTENT_W = W - 0.92
TOP = 2.61
BODY_TOP = 1.99
NOTE_Y = -3.07

FUNCS = {"sin": math.sin, "cos": math.cos, "tan": math.tan, "asin": math.asin,
         "acos": math.acos, "atan": math.atan, "sinh": math.sinh, "cosh": math.cosh,
         "tanh": math.tanh, "sqrt": math.sqrt, "exp": math.exp, "log": math.log,
         "ln": math.log, "abs": abs, "pi": math.pi, "e": math.e}


def fn_expr(expr):
    raw = str(expr or "").replace("^", "**")

    def ev(x):
        ns = {"__builtins__": {}, "x": float(x), **FUNCS}
        try:
            y = float(eval(compile(raw, "<plot>", "eval"), ns, {}))
            return y if math.isfinite(y) and abs(y) < 1e7 else float("nan")
        except Exception:
            return float("nan")
    return ev


def fmt_num(v):
    if not math.isfinite(v):
        return "—"
    if abs(v - round(v)) < 1e-6:
        return str(int(round(v)))
    return ("%.3f" % v).rstrip("0").rstrip(".")


def tx(value, size=28, color=None, weight=NORMAL, max_width=None, align=LEFT, line_spacing=1.1):
    obj = Text(str(value or ""), font=FONT, font_size=size, color=color or INK, weight=weight,
               line_spacing=line_spacing)
    if max_width and obj.width > max_width:
        obj.scale_to_fit_width(max_width)
    return obj


def mt(tex, size=48, color=None, max_width=None, max_height=None):
    obj = MathTex(str(tex or ""), font_size=size, color=color or INK)
    if max_width and obj.width > max_width:
        obj.scale_to_fit_width(max_width)
    if max_height and obj.height > max_height:
        obj.scale_to_fit_height(max_height)
    return obj


def lab(value, size=20, color=None, weight=BOLD, max_width=None):
    return tx(value, size, color or ACCENT, weight, max_width=max_width)


_CHAR_UNITS = {"i": .28, "l": .28, "I": .3, "j": .34, ".": .28, ",": .28, ":": .28, ";": .28,
               "'": .24, "!": .3, "|": .26, "m": .88, "w": .82, "M": .86, "W": .9,
               "@": .92, "f": .4, "t": .4, "r": .4, "(": .38, ")": .38, "[": .38, "]": .38,
               "-": .4, "–": .55, "—": .9}


def _units(text):
    out = []
    for ch in str(text or ""):
        if ch == " ":
            u = .34
        elif ord(ch) > 0x2E80:
            u = 1.0
        else:
            u = _CHAR_UNITS.get(ch, .57)
        out.append((ch, u))
    return out


def wrap_text(value, size, max_width, max_lines=3):
    """Approximate Pango width; keeps short words/CJK glyphs intact and adds … on overflow."""
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    if not text:
        return ""
    unit = max(0.01, size * 0.0118)
    max_units = max(4.0, max_width / unit)
    tokens = re.findall(r"[“‘(\[]?[A-Za-z0-9_+\-−=<>≤≥≈′'/.^]+[”’)\]]*[.,!?;:]*|\s+|[^\s]", text)
    lines = []
    cur = ""
    cur_u = 0.0
    for token in tokens:
        token_clean = token.rstrip()
        t_u = sum(u for _, u in _units(token))
        if cur and cur_u + t_u > max_units:
            lines.append(cur.rstrip())
            cur = token.lstrip()
            cur_u = sum(u for _, u in _units(cur))
        else:
            cur += token
            cur_u += t_u
        # hard-split a single enormous token
        while sum(u for _, u in _units(cur.rstrip())) > max_units and len(cur) > 1:
            acc = 0.0
            cut = 0
            for j, (_, u) in enumerate(_units(cur)):
                if acc + u > max_units and j > 0:
                    break
                acc += u
                cut = j + 1
            lines.append(cur[:cut].rstrip())
            cur = cur[cut:].lstrip()
    if cur.strip():
        lines.append(cur.rstrip())
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1].rstrip(" .,;:") + "…"
    return "\n".join(lines)


def panel(w, h, fill=None, stroke=None, sw=1.25, radius=0.18):
    return RoundedRectangle(width=w, height=h, corner_radius=radius,
                            fill_color=fill or PANEL, fill_opacity=1.0,
                            stroke_color=stroke or LINE, stroke_width=sw)


def fit_obj(obj, max_w, max_h):
    if max_w and obj.width > max_w:
        obj.scale_to_fit_width(max_w)
    if max_h and obj.height > max_h:
        obj.scale_to_fit_height(max_h)
    return obj


def has_note(beat):
    return bool(str(beat.get("note") or "").strip())


def body_box(beat):
    top = BODY_TOP if str(beat.get("heading") or "").strip() else TOP
    bottom = -2.53 if has_note(beat) else -2.96
    return top, bottom, top - bottom


def place_body(obj, beat, *, width=None, height=None):
    top, bottom, area_h = body_box(beat)
    max_w = width or CONTENT_W
    max_h = height or area_h
    fit_obj(obj, max_w, max_h)
    obj.move_to([0, (top + bottom) / 2.0, 0])
    return obj


def make_heading(beat):
    raw = str(beat.get("heading") or "").strip()
    if not raw:
        return None
    label = tx(raw, 30 if WIDE else 27, INK, BOLD, max_width=CONTENT_W - 0.45, line_spacing=1.0)
    fit_obj(label, CONTENT_W - 0.45, 0.62 if WIDE else 0.58)
    # position top-left
    label.shift(LEFT * (label.get_left()[0] + CONTENT_W / 2.0 - 0.22) + UP * (TOP - label.get_top()[1]))
    bar = Rectangle(width=0.065, height=label.height + 0.08, stroke_width=0, fill_color=ACCENT, fill_opacity=1)
    bar.next_to(label, LEFT, buff=0.14)
    return VGroup(bar, label)


def finish(self, beat, body, anims, lag=0.22, *, note_fn=None):
    parts = []
    all_anims = []
    h = make_heading(beat)
    if h is not None:
        parts.append(h)
        all_anims.append(FadeIn(h, shift=RIGHT * 0.14))
    place_body(body, beat)
    parts.append(body)
    all_anims.extend(anims)
    raw_note = str(beat.get("note") or "").strip()
    if raw_note:
        note_text = wrap_text(raw_note, 21 if WIDE else 19, CONTENT_W, 2)
        nt = tx(note_text, 21 if WIDE else 19, MUTED, NORMAL, max_width=CONTENT_W, line_spacing=1.1)
        nt.move_to([0, NOTE_Y, 0])
        if nt.height > 0.8:
            nt.scale_to_fit_height(0.8)
        parts.append(nt)
        all_anims.append(FadeIn(nt, shift=UP * 0.08))
    group = VGroup(*parts)
    return group, all_anims, lag


def arrow_between(a, b, *, vertical=False, color=None, buff=0.06):
    if vertical:
        start = [a.get_center()[0], a.get_bottom()[1] - buff, 0]
        end = [b.get_center()[0], b.get_top()[1] + buff, 0]
    else:
        start = [a.get_right()[0] + buff, a.get_center()[1], 0]
        end = [b.get_left()[0] - buff, b.get_center()[1], 0]
    return Arrow(start=start, end=end, buff=0, color=color or ACCENT2, stroke_width=4,
                 tip_length=0.16, max_tip_length_to_length_ratio=0.35)


# ------------------------------- builders ---------------------------------

def build_title(self, beat):
    kicker = str(beat.get("kicker") or "").strip()
    title_text = str(beat.get("text") or SPEC.get("title") or "Manim").strip()
    subtitle = str(beat.get("subtitle") or "").strip()
    stack = []
    anims = []
    if kicker:
        k = lab(wrap_text(kicker, 22 if WIDE else 19, CONTENT_W, 1), 22 if WIDE else 19, ACCENT, BOLD, CONTENT_W)
        stack.append(k)
    t_size = 64 if WIDE else 46
    title = tx(wrap_text(title_text, t_size, CONTENT_W, 3), t_size, INK, BOLD, CONTENT_W, line_spacing=1.02)
    stack.append(title)
    rule = RoundedRectangle(width=min(1.25, CONTENT_W * 0.2), height=0.07, corner_radius=0.035,
                            stroke_width=0, fill_color=ACCENT, fill_opacity=1)
    stack.append(rule)
    if subtitle:
        sub = tx(wrap_text(subtitle, 29 if WIDE else 24, CONTENT_W * 0.86, 2), 29 if WIDE else 24, MUTED, NORMAL,
                 CONTENT_W * 0.86, line_spacing=1.12)
        stack.append(sub)
    body = VGroup(*stack).arrange(DOWN, buff=0.26, aligned_edge=ORIGIN, center=True)
    fit_obj(body, CONTENT_W, 4.9)
    body.move_to([0, -0.04, 0])
    if kicker:
        anims.append(FadeIn(body[0], shift=DOWN * 0.12))
    idx = 1 if kicker else 0
    anims.append(FadeIn(body[idx], shift=UP * 0.18))
    anims.append(Create(body[idx + 1]))
    if subtitle:
        anims.append(FadeIn(body[idx + 2], shift=UP * 0.1))
    return body, anims, 0.22


def build_formula(self, beat):
    card_h = body_box(beat)[2] - 0.04
    card_w = CONTENT_W
    card = panel(card_w, card_h, PANEL, LINE, 1.4, 0.22)
    bar = Rectangle(width=0.075, height=card_h - 0.36, stroke_width=0, fill_color=ACCENT, fill_opacity=1)
    bar.move_to([-card_w / 2 + 0.06, 0, 0])
    label_raw = str(beat.get("label") or "").strip()
    label = None
    formula_top = card_h / 2 - 0.34
    formula_bottom = -card_h / 2 + 0.3
    formula_h = formula_top - formula_bottom
    formula_y = 0.0
    if label_raw:
        label = lab(wrap_text(label_raw, 21, card_w - 0.9, 1), 21, ACCENT2, BOLD, card_w - 0.9)
        label.move_to([0, card_h / 2 - 0.4, 0])
        formula_top = card_h / 2 - 0.78
        formula_h = formula_top - formula_bottom
        formula_y = (formula_top + formula_bottom) / 2
    formula = mt(beat.get("tex") or "", 58 if WIDE else 45, INK, card_w - 0.9, formula_h)
    formula.move_to([0, formula_y, 0])
    body = VGroup(card, bar, formula)
    anims = [FadeIn(card, shift=UP * 0.1), FadeIn(bar, shift=RIGHT * 0.08)]
    if label is not None:
        body.add(label)
        anims.append(FadeIn(label, shift=DOWN * 0.08))
    anims.append(Write(formula))
    return finish(self, beat, body, anims, 0.28)


def build_steps(self, beat):
    items = beat.get("steps") or []
    top, bottom, area_h = body_box(beat)
    n = max(1, len(items))
    gap = 0.12 if WIDE else 0.09
    row_h = min(1.30 if WIDE else 1.08, (area_h - gap * (n - 1)) / n)
    row_w = CONTENT_W
    rows = []
    anims = []
    for i, item in enumerate(items):
        em = bool(item.get("emphasis"))
        stroke = ACCENT2 if em else LINE
        card = panel(row_w, row_h, PANEL, stroke, 1.25 if em else 1.05, 0.16)
        bar = Rectangle(width=0.06, height=max(0.18, row_h - 0.18), stroke_width=0,
                        fill_color=ACCENT2 if em else ACCENT, fill_opacity=1)
        bar.move_to([-row_w / 2 + 0.07, 0, 0])
        rad = min(0.265, row_h * 0.29)
        circ = Circle(radius=rad, stroke_width=0, fill_color=ACCENT2 if em else ACCENT, fill_opacity=1)
        circ.move_to([-row_w / 2 + 0.48, 0, 0])
        num = Text(str(i + 1), font=FONT, font_size=max(16, min(23, int(28 * rad / 0.24))),
                   color=BG, weight=BOLD).move_to(circ)
        content_x = -row_w / 2 + 0.9
        content_w = row_w - 1.18
        content_h = max(0.22, row_h - 0.14)
        bits = []
        if item.get("tex"):
            bits.append(mt(item["tex"], 38 if WIDE else 31, ACCENT2 if em else INK, content_w, content_h * (0.47 if item.get("text") else 0.92)))
        if item.get("text"):
            body_size = 21 if item.get("tex") else (29 if WIDE else 25)
            bits.append(tx(wrap_text(item["text"], body_size, content_w, 2), body_size,
                           MUTED if item.get("tex") else INK, NORMAL, content_w, line_spacing=1.05))
        content = VGroup(*bits).arrange(DOWN, buff=0.085, aligned_edge=LEFT)
        fit_obj(content, content_w, content_h)
        content.shift(RIGHT * (content_x - content.get_left()[0]))
        content.move_to([content.get_center()[0], 0, 0])
        row = VGroup(card, bar, circ, num, content)
        rows.append(row)
    rows_group = VGroup(*rows).arrange(DOWN, buff=gap)
    for row in rows:
        anims.append(FadeIn(row, shift=RIGHT * 0.12))
    return finish(self, beat, rows_group, anims, 0.23)


def build_character(self, beat):
    glyph_text = str(beat.get("glyph") or "").strip()
    parts = beat.get("parts") or []
    top, bottom, area_h = body_box(beat)
    bw = CONTENT_W
    bh = area_h - 0.04
    if not parts:
        card = panel(min(bw, 4.3 if WIDE else bw), bh, PANEL, LINE, 1.4, 0.22)
        glyph = tx(glyph_text, 148 if WIDE else 110, ACCENT, BOLD, card.width - 0.7, line_spacing=1.0)
        glyph.move_to([0, 0.12, 0])
        body = VGroup(card, glyph)
        body.move_to([0, (top + bottom) / 2.0, 0])
        return finish(self, beat, body, [FadeIn(card, shift=UP * 0.08), GrowFromCenter(glyph)], 0.25)

    if WIDE:
        lw = bw * 0.34
        rw = bw - lw - 0.26
        left_c = [-bw / 2 + lw / 2, 0, 0]
        right_c = [bw / 2 - rw / 2, 0, 0]
        glyph_card = panel(lw, bh, PANEL, ACCENT, 1.6, 0.22)
        glyph_card.move_to(left_c)
        glyph = tx(glyph_text, 150, ACCENT, BOLD, lw - 0.4, line_spacing=1.0)
        glyph.move_to(left_c)
        n = len(parts)
        gap = 0.16
        row_h = min(1.05, (bh - gap * (n - 1)) / n)
        xs = right_c[0]
        rows = []
        total_h = n * row_h + (n - 1) * gap
        y0 = total_h / 2 - row_h / 2
        for j, part in enumerate(parts):
            row_y = y0 - j * (row_h + gap)
            card = panel(rw, row_h, PANEL, LINE, 1.1, 0.16)
            card.move_to([xs, row_y, 0])
            pg = tx(part.get("glyph") or "", 45, ACCENT2, BOLD, min(0.9, rw * 0.2), line_spacing=1.0)
            pg.move_to([xs - rw / 2 + 0.48, row_y, 0])
            text_x = xs - rw / 2 + 0.98
            text_w = rw - 1.2
            label = tx(wrap_text(part.get("label") or "", 25 if not part.get("note") else 24, text_w, 1 if not part.get("note") else 2),
                       25 if not part.get("note") else 24, INK, BOLD, text_w, line_spacing=1.0)
            blocks = [label]
            if part.get("note"):
                blocks.append(tx(wrap_text(part.get("note") or "", 19, text_w, 2), 19, MUTED, NORMAL, text_w, line_spacing=1.05))
            cg = VGroup(*blocks).arrange(DOWN, buff=0.045, aligned_edge=LEFT)
            fit_obj(cg, text_w, max(0.25, row_h - 0.16))
            cg.shift(RIGHT * (text_x - cg.get_left()[0]))
            cg.move_to([cg.get_center()[0], row_y, 0])
            rows.append(VGroup(card, pg, cg))
        body = VGroup(glyph_card, glyph, *rows)
        body.move_to([0, (top + bottom) / 2.0, 0])
    else:
        glyph_h = min(2.0, bh * 0.36)
        glyph_card = panel(bw, glyph_h, PANEL, ACCENT, 1.5, 0.2)
        glyph = tx(glyph_text, 108, ACCENT, BOLD, bw - 0.45, line_spacing=1.0)
        glyph.move_to([0, 0, 0])
        n = len(parts)
        gap = 0.1
        row_h = min(0.94, (bh - glyph_h - 0.2 - gap * (n - 1)) / max(1, n))
        rows = []
        start_y = bh / 2 - glyph_h - 0.2 - row_h / 2
        for j, part in enumerate(parts):
            row_y = start_y - j * (row_h + gap)
            card = panel(bw, row_h, PANEL, LINE, 1.05, 0.15)
            card.move_to([0, row_y, 0])
            pg = tx(part.get("glyph") or "", 35, ACCENT2, BOLD, min(0.75, bw * 0.2), line_spacing=1.0)
            pg.move_to([-bw / 2 + 0.42, row_y, 0])
            tw = bw - 0.96
            bl = [tx(part.get("label") or "", 22, INK, BOLD, tw)]
            if part.get("note"):
                bl.append(tx(wrap_text(part.get("note") or "", 16, tw, 1), 16, MUTED, NORMAL, tw))
            cg = VGroup(*bl).arrange(DOWN, buff=0.025, aligned_edge=LEFT)
            fit_obj(cg, tw, row_h - 0.1)
            cg.shift(RIGHT * (-bw / 2 + 0.84 - cg.get_left()[0]))
            cg.move_to([cg.get_center()[0], row_y, 0])
            rows.append(VGroup(card, pg, cg))
        glyph_grp = VGroup(glyph_card, glyph)
        glyph_grp.move_to([0, bh / 2 - glyph_h / 2, 0])
        bottom_y = bh / 2 - glyph_h - 0.2 - (n * row_h + (n - 1) * gap) / 2
        rows_grp = VGroup(*rows).move_to([0, bottom_y, 0])
        body = VGroup(glyph_grp, rows_grp)
        body.move_to([0, (top + bottom) / 2.0, 0])
    anims = [FadeIn(glyph_card, shift=UP * 0.08), GrowFromCenter(glyph)]
    anims += [FadeIn(r, shift=RIGHT * 0.11) for r in rows]
    return finish(self, beat, body, anims, 0.21)


def _stage_card(w, h, st, *, vertical=False):
    card = panel(w, h, PANEL, LINE, 1.15, 0.18)
    label = lab(wrap_text(st.get("label") or "", 21 if WIDE else 20, w - 0.24, 1), 21 if WIDE else 20, ACCENT, BOLD, w - 0.24)
    gsize = 84 if WIDE else (58 if vertical else 84)
    glyph = tx(st.get("glyph") or "", gsize, INK, BOLD, w - 0.28, line_spacing=1.0)
    bits = [label, glyph]
    if st.get("note"):
        ns = 19 if WIDE else 17
        bits.append(tx(wrap_text(st.get("note") or "", ns, w - 0.24, 2), ns, MUTED, NORMAL, w - 0.24, line_spacing=1.06))
    content = VGroup(*bits).arrange(DOWN, buff=0.10, aligned_edge=ORIGIN)
    fit_obj(content, w - 0.26, h - 0.16)
    content.move_to([0, 0, 0])
    return VGroup(card, content)


def build_evolution(self, beat):
    stages = beat.get("stages") or []
    top, bottom, area_h = body_box(beat)
    bw, bh = CONTENT_W, area_h - 0.04
    n = max(1, len(stages))
    cards = []
    arrows = []
    anims = []
    if WIDE:
        gap = 0.52
        cw = (bw - gap * (n - 1)) / n
        ch = bh
        total_w = n * cw + (n - 1) * gap
        for i, st in enumerate(stages):
            x = -total_w / 2 + cw / 2 + i * (cw + gap)
            cg = _stage_card(cw, ch, st)
            cg.move_to([x, 0, 0])
            cards.append(cg)
            if i:
                ar = arrow_between(cards[i - 1], cg, vertical=False)
                arrows.append(ar)
                anims.extend([Create(ar), FadeIn(cg, shift=RIGHT * 0.12)])
            else:
                anims.append(FadeIn(cg, shift=RIGHT * 0.1))
        body = VGroup(*cards, *arrows)
    else:
        gap = 0.30
        ch = (bh - gap * (n - 1)) / n
        total_h = n * ch + (n - 1) * gap
        for i, st in enumerate(stages):
            y = total_h / 2 - ch / 2 - i * (ch + gap)
            cg = _stage_card(bw, ch, st, vertical=True)
            cg.move_to([0, y, 0])
            cards.append(cg)
            if i:
                ar = arrow_between(cards[i - 1], cg, vertical=True)
                arrows.append(ar)
                anims.extend([Create(ar), FadeIn(cg, shift=UP * 0.1)])
            else:
                anims.append(FadeIn(cg, shift=UP * 0.1))
        body = VGroup(*cards, *arrows)
    body.move_to([0, (top + bottom) / 2.0, 0])
    return finish(self, beat, body, anims, 0.25)


def make_glyph_mobject(st, max_w, max_h, size, color=None):
    key = str(st.get("image") or "").strip()
    if key:
        path = ASSET_FILES.get(key)
        if path:
            glyph = SVGMobject(path).set_color(color or INK)
            fit_obj(glyph, max_w, max_h)
            return glyph
    glyph = tx(st.get("glyph") or "", size, color or INK, BOLD, max_w, line_spacing=1.0)
    fit_obj(glyph, max_w, max_h)
    return glyph


def build_glyph_evolution(self, beat):
    """Write each historical glyph independently onto its own card — never morph unlike shapes."""
    stages = beat.get("stages") or []
    top, bottom, area_h = body_box(beat)
    bw, bh = CONTENT_W, area_h - 0.04
    n = max(1, len(stages))
    cards = []
    arrows = []
    anims = []
    if WIDE:
        gap = 0.34 if n >= 3 else 0.55
        cw = (bw - gap * (n - 1)) / n
        ch = bh
        total_w = n * cw + (n - 1) * gap
        centers = [[-total_w / 2 + cw / 2 + i * (cw + gap), 0, 0] for i in range(n)]
    else:
        gap = 0.18
        cw = bw
        ch = (bh - gap * (n - 1)) / n
        total_h = n * ch + (n - 1) * gap
        centers = [[0, total_h / 2 - ch / 2 - i * (ch + gap), 0] for i in range(n)]

    for i, st in enumerate(stages):
        cx, cy, _ = centers[i]
        card = panel(cw, ch, PANEL, LINE, 1.25, 0.18).move_to([cx, cy, 0])
        rule = Rectangle(width=max(0.3, cw - 0.42), height=0.025, stroke_width=0, fill_color=LINE, fill_opacity=0.55)
        has_note = bool(str(st.get("note") or "").strip())
        if WIDE:
            label = lab(wrap_text(st.get("label") or "", 22, cw - 0.36, 1), 22, ACCENT, BOLD, cw - 0.36)
            label.move_to([cx, cy + ch / 2 - 0.39, 0])
            rule.move_to([cx, cy + ch / 2 - 0.68, 0])
            g_center_y = cy - 0.02
            g_h = ch - (1.65 if has_note else 1.28)
            note = None
            if has_note:
                note = tx(wrap_text(st.get("note") or "", 18.5, cw - 0.34, 2), 18.5, MUTED, NORMAL, cw - 0.34, line_spacing=1.07)
                note.move_to([cx, cy - ch / 2 + 0.38, 0])
            glyph = make_glyph_mobject(st, cw - 0.42, max(0.55, g_h), 102 if n <= 3 else 86, ACCENT2 if st.get("image") else INK)
            glyph.move_to([cx, g_center_y, 0])
        else:
            label = lab(wrap_text(st.get("label") or "", 17, cw - 0.3, 1), 17, ACCENT, BOLD, cw - 0.3)
            label.move_to([cx, cy + ch / 2 - 0.17, 0])
            rule.move_to([cx, cy + ch / 2 - 0.33, 0])
            note = None
            if has_note:
                note = tx(wrap_text(st.get("note") or "", 13.5, cw - 0.3, 1), 13.5, MUTED, NORMAL, cw - 0.3)
                note.move_to([cx, cy - ch / 2 + 0.15, 0])
            g_h = max(0.22, ch - (0.66 if has_note else 0.43))
            glyph = make_glyph_mobject(st, cw - 0.42, g_h, 52 if n <= 3 else 42, ACCENT2 if st.get("image") else INK)
            glyph.move_to([cx, cy - (0.05 if has_note else 0.04), 0])
        bits = [card, rule, label]
        if note is not None:
            bits.append(note)
        bits.append(glyph)
        cards.append(VGroup(*bits))
        anims.extend([FadeIn(card, shift=UP * 0.06 if WIDE else RIGHT * 0.05), FadeIn(rule, shift=RIGHT * 0.05),
                      FadeIn(label, shift=DOWN * 0.04), Write(glyph)])
        if note is not None:
            anims.append(FadeIn(note, shift=UP * 0.03))
        if i:
            prev = cards[i - 1]
            ar = arrow_between(prev, cards[i], vertical=not WIDE, color=ACCENT2, buff=0.035)
            arrows.append(ar)
            anims.insert(len(anims) - (5 if note is not None else 4), Create(ar))
    body = VGroup(*cards, *arrows)
    body.move_to([0, (top + bottom) / 2.0, 0])
    return finish(self, beat, body, anims, 0.20)


def build_word(self, beat):
    word_text = str(beat.get("word") or "").strip()
    pron = str(beat.get("pronunciation") or "").strip()
    parts = beat.get("parts") or []
    top, bottom, area_h = body_box(beat)
    bw, bh = CONTENT_W, area_h - 0.04
    if not parts:
        card = panel(bw, bh, PANEL, LINE, 1.4, 0.22)
        wt = tx(wrap_text(word_text, 60 if WIDE else 44, bw - 0.6, 2), 60 if WIDE else 44, INK, BOLD, bw - 0.6, line_spacing=1.0)
        items = [wt]
        if pron:
            items.append(tx(pron, 26, ACCENT, NORMAL, bw - 0.6))
        cg = VGroup(*items).arrange(DOWN, buff=0.18)
        fit_obj(cg, bw - 0.5, bh - 0.5); cg.move_to([0, 0, 0])
        body = VGroup(card, cg).move_to([0, (top + bottom) / 2.0, 0])
        return finish(self, beat, body, [FadeIn(card, shift=UP * 0.08), FadeIn(cg, shift=UP * 0.12)], 0.25)

    def word_card(w, h, compact=False):
        card = panel(w, h, PANEL, ACCENT, 1.55, 0.22)
        tag = lab("WORD ORIGIN", 16 if WIDE else 14, ACCENT, BOLD, w - 0.3)
        wsize = 56 if WIDE else (40 if compact else 50)
        wt = tx(wrap_text(word_text, wsize, w - 0.32, 2), wsize, INK, BOLD, w - 0.32, line_spacing=1.0)
        bits = [tag, wt]
        if pron:
            bits.append(tx(pron, 23 if WIDE else 19, MUTED, NORMAL, w - 0.32))
        cg = VGroup(*bits).arrange(DOWN, buff=0.11)
        fit_obj(cg, w - 0.32, h - 0.24); cg.move_to([0, 0, 0])
        return VGroup(card, cg)

    if WIDE:
        lw = bw * 0.38
        rw = bw - lw - 0.26
        wc = word_card(lw, bh).move_to([-bw / 2 + lw / 2, 0, 0])
        n = len(parts)
        gap = 0.15
        rh = min(1.05, (bh - gap * (n - 1)) / n)
        total_h = n * rh + (n - 1) * gap
        xc = bw / 2 - rw / 2
        rows = []
        for j, part in enumerate(parts):
            y = total_h / 2 - rh / 2 - j * (rh + gap)
            card = panel(rw, rh, PANEL, LINE, 1.05, 0.16)
            card.move_to([xc, y, 0])
            chip_w = min(rw * 0.38, 2.55)
            cx = xc - rw / 2 + 0.22 + chip_w / 2
            chip = panel(chip_w, max(0.3, rh - 0.22), PANEL, LINE, 0.9, 0.12)
            chip.move_to([xc - rw / 2 + 0.12 + chip_w / 2, y, 0])
            ct = tx(part.get("text") or "", 28, ACCENT2, BOLD, chip_w - 0.18)
            ct.move_to(chip.get_center())
            tx0 = xc - rw / 2 + chip_w + 0.34
            tw = rw - chip_w - 0.52
            lbl = tx(wrap_text(part.get("label") or "", 24, tw, 1), 24, INK, BOLD, tw)
            bl = [lbl]
            if part.get("note"):
                bl.append(tx(wrap_text(part.get("note") or "", 18, tw, 2), 18, MUTED, NORMAL, tw, line_spacing=1.03))
            cg = VGroup(*bl).arrange(DOWN, buff=0.04, aligned_edge=LEFT)
            fit_obj(cg, tw, rh - 0.1)
            cg.shift(RIGHT * (tx0 - cg.get_left()[0])); cg.move_to([cg.get_center()[0], y, 0])
            rows.append(VGroup(card, chip, ct, cg))
        body = VGroup(wc, *rows).move_to([0, (top + bottom) / 2.0, 0])
        anims = [FadeIn(wc, shift=UP * 0.08)] + [FadeIn(r, shift=RIGHT * 0.11) for r in rows]
    else:
        wh = min(1.65, bh * 0.30)
        wc = word_card(bw, wh, compact=True).move_to([0, bh / 2 - wh / 2, 0])
        n = len(parts)
        gap = 0.1
        rh = min(1.2, (bh - wh - 0.18 - gap * (n - 1)) / n)
        total_h = n * rh + (n - 1) * gap
        rows = []
        start_y = bh / 2 - wh - 0.18 - rh / 2
        for j, part in enumerate(parts):
            y = start_y - j * (rh + gap)
            card = panel(bw, rh, PANEL, LINE, 1.05, 0.15)
            card.move_to([0, y, 0])
            chip_w = min(1.08, bw * 0.30)
            ct = tx(part.get("text") or "", 20, ACCENT2, BOLD, chip_w - 0.06)
            ct.move_to([-bw / 2 + 0.15 + ct.width / 2, y, 0])
            tx0 = -bw / 2 + 0.15 + chip_w + 0.14
            tw = bw - chip_w - 0.48
            lbl = tx(wrap_text(part.get("label") or "", 21, tw, 2), 21, INK, BOLD, tw)
            bl = [lbl]
            if part.get("note"):
                bl.append(tx(wrap_text(part.get("note") or "", 15.5, tw, 2), 15.5, MUTED, NORMAL, tw))
            cg = VGroup(*bl).arrange(DOWN, buff=0.02, aligned_edge=LEFT)
            fit_obj(cg, tw, rh - 0.08)
            cg.shift(RIGHT * (tx0 - cg.get_left()[0])); cg.move_to([cg.get_center()[0], y, 0])
            rows.append(VGroup(card, ct, cg))
        rgrp = VGroup(*rows)
        body = VGroup(wc, rgrp)
        body.move_to([0, (top + bottom) / 2.0 + 0.01, 0])
        anims = [FadeIn(wc, shift=UP * 0.08)] + [FadeIn(r, shift=RIGHT * 0.1) for r in rows]
    return finish(self, beat, body, anims, 0.22)


def _clip_tangent(x0, y0, slope, xmin, xmax, ymin, ymax):
    xs = [xmin, xmax]
    if abs(slope) > 1e-12:
        for yy in (ymin, ymax):
            xs.append(x0 + (yy - y0) / slope)
    good = []
    for x in xs:
        if xmin - 1e-7 <= x <= xmax + 1e-7:
            y = y0 + slope * (x - x0)
            if ymin - 1e-6 <= y <= ymax + 1e-6:
                good.append(x)
    if len(good) < 2:
        return None
    a, b = min(good), max(good)
    if b - a < 1e-5:
        return None
    return (a, y0 + slope * (a - x0)), (b, y0 + slope * (b - x0))


def build_plot(self, beat):
    top, bottom, area_h = body_box(beat)
    bw, bh = CONTENT_W, area_h - 0.04
    f = fn_expr(beat.get("function") or "x")
    xmin, xmax = float(beat["x_min"]), float(beat["x_max"])
    ymin, ymax = float(beat["y_min"]), float(beat["y_max"])
    tangent_x = beat.get("tangent_at")
    tangent_x = float(tangent_x) if isinstance(tangent_x, (int, float)) else None

    if WIDE:
        gw, iw = bw * 0.61, bw - bw * 0.61 - 0.25
        gx, gy = -bw / 2 + gw / 2, 0
        ix = bw / 2 - iw / 2
    else:
        gw, iw = bw, bw
        gh = bh * 0.57
        ih = bh - gh - 0.14
        gx, gy = 0, bh / 2 - gh / 2
        ix = 0

    if WIDE:
        gh = bh
    gcard = panel(gw, gh, PANEL, LINE, 1.2, 0.18).move_to([gx, gy, 0])
    axes = Axes(
        x_range=[xmin, xmax, (xmax - xmin) / 6.0], y_range=[ymin, ymax, (ymax - ymin) / 5.0],
        x_length=gw - 0.56, y_length=gh - 0.5, tips=True,
        axis_config={"color": MUTED, "stroke_width": 2.1, "include_ticks": False,
                     "tip_width": 0.14, "tip_height": 0.14},
    ).move_to([gx, gy, 0])
    curve = axes.plot(f, x_range=[xmin, xmax], color=ACCENT, stroke_width=5, use_smoothing=True)
    graph_bits = [gcard, axes, curve]
    anims = [FadeIn(gcard, shift=UP * 0.07), Create(axes), Create(curve)]
    slope = None
    if tangent_x is not None:
        y0 = f(tangent_x)
        eps = 1e-4 * max(1.0, abs(tangent_x))
        slope = (f(tangent_x + eps) - f(tangent_x - eps)) / (2 * eps)
        if math.isfinite(y0) and math.isfinite(slope):
            clipped = _clip_tangent(tangent_x, y0, slope, xmin, xmax, ymin, ymax)
            dot = Dot(axes.c2p(tangent_x, y0), radius=0.075, color=ACCENT2, z_index=5)
            graph_bits.append(dot)
            anims.append(FadeIn(dot, scale=0.5))
            if clipped:
                (xa, ya), (xb, yb) = clipped
                tl = Line(axes.c2p(xa, ya), axes.c2p(xb, yb), color=ACCENT2, stroke_width=4)
                graph_bits.append(tl)
                anims.append(Create(tl))
    for pt in beat.get("_points") or []:
        px = float(pt["x"]); py = f(px)
        if math.isfinite(py) and ymin <= py <= ymax:
            pd = Dot(axes.c2p(px, py), radius=0.055, color=ACCENT2)
            graph_bits.append(pd); anims.append(FadeIn(pd, scale=0.5))

    ig = []
    if beat.get("formula"):
        ig.append(mt(beat["formula"], 43 if WIDE else 35, ACCENT, iw - 0.42, 1.25 if WIDE else 1.1))
    else:
        ig.append(tx(wrap_text("y = " + str(beat.get("function") or "f(x)"), 31 if WIDE else 27, iw - 0.38, 2),
                     31 if WIDE else 27, ACCENT, BOLD, iw - 0.38, line_spacing=1.05))
    if beat.get("caption"):
        cs = 25 if WIDE else 22
        ig.append(tx(wrap_text(beat["caption"], cs, iw - 0.38, 3 if WIDE else 2), cs, INK, NORMAL, iw - 0.38, line_spacing=1.1))
    if tangent_x is not None and slope is not None and math.isfinite(slope):
        info_line = "x = %s   ·   slope ≈ %s" % (fmt_num(tangent_x), fmt_num(slope))
        ig.append(tx(info_line, 22 if WIDE else 19, ACCENT2, BOLD, iw - 0.38))
    if WIDE:
        icard = panel(iw, bh, PANEL, LINE, 1.15, 0.18).move_to([ix, 0, 0])
        info_content = VGroup(*ig).arrange(DOWN, buff=0.22, aligned_edge=LEFT)
        fit_obj(info_content, iw - 0.42, bh - 0.42)
        info_content.move_to([ix, 0, 0])
        body = VGroup(*graph_bits, icard, info_content)
    else:
        ih = max(1.0, bh - gh - 0.14)
        icard = panel(iw, ih, PANEL, LINE, 1.15, 0.18).move_to([0, -bh / 2 + ih / 2, 0])
        info_content = VGroup(*ig).arrange(DOWN, buff=0.11, aligned_edge=LEFT)
        fit_obj(info_content, iw - 0.38, ih - 0.22)
        info_content.move_to([0, -bh / 2 + ih / 2, 0])
        body = VGroup(*graph_bits, icard, info_content)
    body.move_to([0, (top + bottom) / 2.0, 0])
    anims += [FadeIn(icard, shift=UP * 0.07), FadeIn(info_content, shift=UP * 0.08)]
    return finish(self, beat, body, anims, 0.25)


def _side_card(w, h, side, tone_default="accent"):
    tone = side.get("tone") or tone_default
    col = BAD if tone == "bad" else (ACCENT2 if tone == "warn" else ACCENT)
    card = panel(w, h, PANEL, col, 1.45, 0.2)
    head = lab(wrap_text(side.get("title") or ("⚠" if tone == "bad" else "✓"), 27 if WIDE else 23, w - 0.34, 1),
               27 if WIDE else 23, col, BOLD, w - 0.34)
    bits = [head]
    if side.get("tex"):
        bits.append(mt(side["tex"], 43 if WIDE else 34, INK, w - 0.44, min(1.45, h * 0.42)))
    if side.get("text"):
        ts = 28 if WIDE else 23
        bits.append(tx(wrap_text(side["text"], ts, w - 0.42, 5), ts, INK if not side.get("tex") else MUTED, NORMAL, w - 0.42, line_spacing=1.13))
    cg = VGroup(*bits).arrange(DOWN, buff=0.14, aligned_edge=LEFT)
    fit_obj(cg, w - 0.4, h - 0.26)
    cg.move_to([0, 0, 0])
    return VGroup(card, cg)


def build_compare(self, beat):
    left, right = beat.get("left") or {}, beat.get("right") or {}
    top, bottom, area_h = body_box(beat)
    bw, bh = CONTENT_W, area_h - 0.04
    if WIDE:
        gap = 0.28
        cw = (bw - gap) / 2
        lc = _side_card(cw, bh, left, "accent").move_to([-bw / 2 + cw / 2, 0, 0])
        rc = _side_card(cw, bh, right, "accent").move_to([bw / 2 - cw / 2, 0, 0])
        body = VGroup(lc, rc).move_to([0, (top + bottom) / 2.0, 0])
        return finish(self, beat, body, [FadeIn(lc, shift=RIGHT * 0.1), FadeIn(rc, shift=LEFT * 0.1)], 0.25)
    gap = 0.14
    ch = (bh - gap) / 2
    lc = _side_card(bw, ch, left, "accent").move_to([0, bh / 2 - ch / 2, 0])
    rc = _side_card(bw, ch, right, "accent").move_to([0, -bh / 2 + ch / 2, 0])
    body = VGroup(lc, rc).move_to([0, (top + bottom) / 2.0, 0])
    return finish(self, beat, body, [FadeIn(lc, shift=UP * 0.08), FadeIn(rc, shift=UP * 0.08)], 0.25)


def build_bullets(self, beat):
    items = beat.get("items") or []
    top, bottom, area_h = body_box(beat)
    n = max(1, len(items))
    gap = 0.13
    row_h = min(1.5 if not WIDE else 1.0, (area_h - gap * (n - 1)) / n)
    rows = []
    anims = []
    for i, item in enumerate(items):
        card = panel(CONTENT_W, row_h, PANEL, LINE, 1.05, 0.16)
        dot = Circle(radius=min(0.16, row_h * 0.24), stroke_width=0, fill_color=ACCENT, fill_opacity=1)
        dot.move_to([-CONTENT_W / 2 + 0.44, 0, 0])
        num = Text(str(i + 1), font=FONT, font_size=max(15, min(21, int(26 * dot.radius / 0.16))),
                   color=BG, weight=BOLD).move_to(dot)
        tx0 = -CONTENT_W / 2 + 0.82
        tw = CONTENT_W - 1.08
        blocks = [tx(wrap_text(item.get("text") or "", 29 if WIDE else 23, tw, 2), 29 if WIDE else 23, INK, NORMAL, tw, line_spacing=1.08)]
        if item.get("note"):
            blocks.append(tx(wrap_text(item.get("note") or "", 20 if WIDE else 17, tw, 2), 20 if WIDE else 17, MUTED, NORMAL, tw, line_spacing=1.05))
        cg = VGroup(*blocks).arrange(DOWN, buff=0.045, aligned_edge=LEFT)
        fit_obj(cg, tw, row_h - 0.14)
        cg.shift(RIGHT * (tx0 - cg.get_left()[0])); cg.move_to([cg.get_center()[0], 0, 0])
        rows.append(VGroup(card, dot, num, cg))
    body = VGroup(*rows).arrange(DOWN, buff=gap)
    for r in rows:
        anims.append(FadeIn(r, shift=RIGHT * 0.12))
    return finish(self, beat, body, anims, 0.23)


def _event_card(w, h, ev, *, small=False):
    card = panel(w, h, PANEL, LINE, 1.05, 0.16)
    lsize = 22 if WIDE else 20
    tsize = 27 if WIDE else 23
    nsize = 20 if WIDE else 17
    bits = [lab(wrap_text(ev.get("label") or "", lsize, w - 0.26, 1), lsize, ACCENT2, BOLD, w - 0.26),
            tx(wrap_text(ev.get("title") or "", tsize, w - 0.26, 2), tsize, INK, BOLD, w - 0.26, line_spacing=1.04)]
    if ev.get("note"):
        bits.append(tx(wrap_text(ev.get("note") or "", nsize, w - 0.26, 3), nsize, MUTED, NORMAL, w - 0.26, line_spacing=1.07))
    cg = VGroup(*bits).arrange(DOWN, buff=0.08, aligned_edge=LEFT)
    fit_obj(cg, w - 0.28, h - 0.22)
    cg.move_to([0, 0, 0])
    return VGroup(card, cg)


def build_timeline(self, beat):
    events = beat.get("events") or []
    top, bottom, area_h = body_box(beat)
    bw, bh = CONTENT_W, area_h - 0.04
    n = max(1, len(events))
    cards, anims = [], []
    if WIDE:
        gap = 0.22 if n >= 4 else 0.34
        cw = (bw - gap * (n - 1)) / n
        line_y = bh / 2 - 0.22
        line = Line([-bw / 2 + cw / 2, line_y, 0], [bw / 2 - cw / 2, line_y, 0], color=LINE, stroke_width=3)
        card_top = line_y - 0.32
        ch = card_top + bh / 2
        cy = card_top - ch / 2
        items = [line]
        anims.append(Create(line))
        for i, ev in enumerate(events):
            x = -bw / 2 + cw / 2 + i * (cw + gap)
            dot = Dot([x, line_y, 0], radius=0.075, color=ACCENT, z_index=3)
            conn = Line([x, line_y - 0.045, 0], [x, card_top + 0.01, 0], color=ACCENT, stroke_width=2.5)
            card = _event_card(cw, ch, ev).move_to([x, cy, 0])
            items.extend([conn, dot, card])
            anims.extend([FadeIn(dot, scale=0.5), Create(conn), FadeIn(card, shift=UP * 0.1)])
        body = VGroup(*items)
    else:
        gap = 0.12
        ch = (bh - gap * (n - 1)) / n
        for i, ev in enumerate(events):
            y = bh / 2 - ch / 2 - i * (ch + gap)
            card = _event_card(bw, ch, ev).move_to([0, y, 0])
            cards.append(card)
            anims.append(FadeIn(card, shift=UP * 0.09))
        body = VGroup(*cards)
    body.move_to([0, (top + bottom) / 2.0, 0])
    return finish(self, beat, body, anims, 0.23)


def _flow_card(w, h, nd):
    card = panel(w, h, PANEL, LINE, 1.15, 0.17)
    lsize = 27 if WIDE else 23
    bits = [tx(wrap_text(nd.get("label") or "", lsize, w - 0.26, 2), lsize, INK, BOLD, w - 0.26, line_spacing=1.04)]
    if nd.get("note"):
        bits.append(tx(wrap_text(nd.get("note") or "", 20 if WIDE else 17, w - 0.26, 2), 20 if WIDE else 17,
                       ACCENT if not nd.get("label") else MUTED, NORMAL, w - 0.26, line_spacing=1.05))
    cg = VGroup(*bits).arrange(DOWN, buff=0.08, aligned_edge=LEFT)
    fit_obj(cg, w - 0.28, h - 0.18)
    cg.move_to([0, 0, 0])
    return VGroup(card, cg)


def build_flow(self, beat):
    nodes = beat.get("nodes") or []
    top, bottom, area_h = body_box(beat)
    bw, bh = CONTENT_W, area_h - 0.04
    n = max(1, len(nodes))
    cards, arrows, anims = [], [], []
    if WIDE:
        gap = 0.38
        cw = (bw - gap * (n - 1)) / n
        total_w = n * cw + (n - 1) * gap
        for i, nd in enumerate(nodes):
            x = -total_w / 2 + cw / 2 + i * (cw + gap)
            card = _flow_card(cw, bh, nd).move_to([x, 0, 0])
            cards.append(card)
            if i:
                ar = arrow_between(cards[i - 1], card, vertical=False)
                arrows.append(ar)
                anims.extend([Create(ar), FadeIn(card, shift=RIGHT * 0.1)])
            else:
                anims.append(FadeIn(card, shift=RIGHT * 0.1))
        body = VGroup(*cards, *arrows)
    else:
        gap = 0.30
        ch = (bh - gap * (n - 1)) / n
        total_h = n * ch + (n - 1) * gap
        for i, nd in enumerate(nodes):
            y = total_h / 2 - ch / 2 - i * (ch + gap)
            card = _flow_card(bw, ch, nd).move_to([0, y, 0])
            cards.append(card)
            if i:
                ar = arrow_between(cards[i - 1], card, vertical=True)
                arrows.append(ar)
                anims.extend([Create(ar), FadeIn(card, shift=UP * 0.09)])
            else:
                anims.append(FadeIn(card, shift=UP * 0.09))
        body = VGroup(*cards, *arrows)
    body.move_to([0, (top + bottom) / 2.0, 0])
    return finish(self, beat, body, anims, 0.23)


def build_quote(self, beat):
    top, bottom, area_h = body_box(beat)
    bw, bh = CONTENT_W, area_h - 0.06
    card = panel(bw, bh, PANEL, LINE, 1.25, 0.2)
    bar = Rectangle(width=0.09, height=max(0.4, bh - 0.44), stroke_width=0, fill_color=ACCENT, fill_opacity=1)
    bar.move_to([-bw / 2 + 0.22, 0, 0])
    text = str(beat.get("text") or "").strip()
    source = str(beat.get("source") or "").strip()
    q_size = 35 if WIDE else 29
    quote = tx(wrap_text(text, q_size, bw - 1.0, 5), q_size, INK, BOLD, bw - 1.0, line_spacing=1.22)
    parts = [quote]
    if source:
        src = tx(wrap_text("— " + source, 22 if WIDE else 19, bw - 1.0, 2), 22 if WIDE else 19, MUTED, NORMAL, bw - 1.0, line_spacing=1.05)
        parts.append(src)
    inner = VGroup(*parts).arrange(DOWN, buff=0.22, aligned_edge=LEFT)
    fit_obj(inner, bw - 1.0, bh - 0.38)
    inner.move_to([0, 0, 0])
    inner.shift(LEFT * (inner.get_left()[0] - (-bw / 2 + 0.55)))
    body = VGroup(card, bar, inner)
    return finish(self, beat, body, [FadeIn(card), Create(bar), FadeIn(inner, shift=UP * 0.12)], 0.22)


BUILDERS = {"title": build_title, "quote": build_quote, "formula": build_formula, "steps": build_steps,
            "character": build_character, "evolution": build_evolution, "word": build_word,
            "glyph_evolution": build_glyph_evolution,
            "plot": build_plot, "compare": build_compare, "bullets": build_bullets,
            "timeline": build_timeline, "flow": build_flow}


def now_time(self):
    try:
        return float(self.renderer.time)
    except Exception:
        return 0.0


def wait_until(self, end_time):
    remain = end_time - now_time(self)
    if remain > 0.035:
        self.wait(remain)


def chrome():
    parts = []
    tag = Text("MANIM  /  VECTOR NOTE", font=FONT, font_size=14 if WIDE else 11.5, color=ACCENT, weight=BOLD)
    tag.move_to([-W / 2 + 0.48 + tag.width / 2, H / 2 - 0.35, 0])
    parts.append(tag)
    if WIDE:
        name = Text(wrap_text(SPEC.get("title") or "Manim", 14, CONTENT_W * 0.5, 1).replace("\n", " "),
                    font=FONT, font_size=14, color=MUTED)
        name.move_to([W / 2 - 0.46 - name.width / 2, H / 2 - 0.35, 0])
        parts.append(name)
    ln = Line([-W / 2 + 0.46, -H / 2 + 0.43, 0], [W / 2 - 0.46, -H / 2 + 0.43, 0], color=LINE, stroke_width=1.1)
    dot = Dot([-W / 2 + 0.46, -H / 2 + 0.43, 0], radius=0.035, color=ACCENT)
    parts.extend([ln, dot])
    return VGroup(*parts)


class ManimLesson(Scene):
    def construct(self):
        bg = Rectangle(width=W + 0.2, height=H + 0.2, stroke_width=0, fill_color=BG, fill_opacity=1).move_to(ORIGIN)
        glow = Circle(radius=2.4 if WIDE else 1.6, stroke_width=0, fill_color=ACCENT, fill_opacity=0.045)
        glow.move_to([W / 2 - 0.5, H / 2 - 0.3, 0])
        glow2 = Circle(radius=1.6 if WIDE else 1.1, stroke_width=0, fill_color=ACCENT2, fill_opacity=0.035)
        glow2.move_to([-W / 2 + 0.35, -H / 2 + 0.1, 0])
        self.add(bg, glow, glow2, chrome())

        weights = [max(0.25, float(b.get("weight") or 1.0)) for b in BEATS]
        total_weight = sum(weights) or 1.0
        cursor = 0.0
        current = None
        for i, beat in enumerate(BEATS):
            if i == len(BEATS) - 1:
                seg_end = TOTAL_DURATION
            else:
                seg_end = cursor + TOTAL_DURATION * weights[i] / total_weight
            if current is not None:
                remaining_guess = seg_end - now_time(self)
                trans = min(0.26, max(0.10, remaining_guess * 0.12))
                if remaining_guess > trans + 0.16:
                    self.play(FadeOut(current, shift=UP * 0.1), run_time=trans)
            remaining = seg_end - now_time(self)
            if remaining <= 0.06:
                cursor = seg_end
                continue
            builder = BUILDERS[beat["kind"]]
            group, anims, lag = builder(self, beat)
            if anims:
                avail = max(0.08, remaining - 0.06)
                build_t = min(max(0.44, remaining * 0.64), avail)
                self.play(AnimationGroup(*anims, lag_ratio=lag), run_time=build_t)
            wait_until(self, seg_end)
            current = group
            cursor = seg_end
        wait_until(self, TOTAL_DURATION)
'''


def _scene_source(spec: dict[str, Any], *, width: int, height: int, fps: int, duration: float,
                  font: str | None) -> str:
    theme = THEMES.get(spec.get("theme") or DEFAULT_THEME, THEMES[DEFAULT_THEME])
    theme_payload = {k: theme[k] for k in ("bg", "panel", "ink", "muted", "accent", "accent2", "line", "bad")}
    replacements = {
        "__WIDTH__": str(int(width)),
        "__HEIGHT__": str(int(height)),
        "__FPS__": str(int(fps)),
        "__SPEC_JSON__": repr(json.dumps(spec, ensure_ascii=False)),
        "__ASSET_FILES__": repr(json.dumps({k: str(MANIM_ASSETS_DIR / v) for k, v in MANIM_ASSETS.items()}, ensure_ascii=False)),
        "__THEME_JSON__": repr(json.dumps(theme_payload, ensure_ascii=False)),
        "__FONT_FAMILY__": repr(font or ""),
        "__DURATION__": "%.6f" % float(duration),
    }
    # Single-pass substitution: placeholder-like text inside user/model content
    # must stay literal and never be replaced a second time.
    return re.sub(r"__[A-Z][A-Z_]*__", lambda m: replacements.get(m.group(0), m.group(0)), _RUNTIME_TEMPLATE)


def _find_rendered_mp4(media_dir: Path, class_name: str = "ManimLesson") -> Path | None:
    candidates = [p for p in media_dir.rglob(class_name + ".mp4") if "partial_movie_files" not in p.parts]
    if not candidates:
        candidates = [p for p in media_dir.rglob("*.mp4") if "partial_movie_files" not in p.parts]
    if not candidates:
        return None
    return max(candidates, key=lambda p: p.stat().st_mtime)


def _normalise_video(raw: Path, output: Path, *, width: int, height: int, fps: int, duration: float) -> dict[str, Any]:
    """Pad the last frame if needed, then trim to the exact scene length and fps."""
    import video_media
    output.parent.mkdir(parents=True, exist_ok=True)
    filt = ("tpad=stop_mode=clone:stop_duration=%.3f,trim=duration=%.4f,setpts=PTS-STARTPTS,fps=%d,"
            "scale=%d:%d:force_original_aspect_ratio=decrease,pad=%d:%d:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1" %
            (max(1.0, float(duration) + 0.25), float(duration), fps, width, height, width, height))
    cmd = [video_media.ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y", "-i", str(raw),
           "-vf", filt, "-t", "%.4f" % float(duration), "-an", "-r", str(fps),
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
           "-movflags", "+faststart", str(output)]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=max(60, int(duration * 12) + 60))
    if proc.returncode != 0 or not output.is_file() or output.stat().st_size == 0:
        detail = (proc.stderr or proc.stdout or "FFmpeg failed")[-800:]
        raise ManimError("Manim rendered, but normalising the clip failed: " + detail)
    info = video_media.probe_media(output)
    return info


def _summarise_failure(log: str) -> str:
    text = re.sub(r"\x1b\[[0-9;]*m", "", log or "")
    patterns = [
        r"(?m)^.*(?:LaTeX|latex) error.*$",
        r"(?m)^.*(?:Undefined control sequence|File `[^']+' not found|Emergency stop).*$",
        r"(?m)^.*(?:ValueError|RuntimeError|TypeError|NameError|KeyError|AssertionError):.*$",
    ]
    hits: list[str] = []
    for pat in patterns:
        for m in re.findall(pat, text):
            cleaned = re.sub(r"\s+", " ", m).strip()
            if cleaned and cleaned not in hits:
                hits.append(cleaned)
    if hits:
        return " | ".join(hits[:3])[:650]
    lines = [re.sub(r"\s+", " ", l).strip() for l in text.splitlines() if l.strip()]
    return " | ".join(lines[-5:])[-650:] or "Manim exited without a diagnostic."


def render_scene(spec: Any, out_path: str | Path, *, duration_sec: float, width: int, height: int,
                 fps: int, scene_title: str = "", timeout: float | None = None) -> dict[str, Any]:
    """Render a validated Manim scoreboard to ``out_path`` (H.264 MP4, exact duration).

    All user/model content is data for the fixed runtime template; no Python is
    accepted from the scoreboard.  Raises ``ManimError`` with an actionable message.
    """
    info = require_runtime()
    started = time.perf_counter()
    try:
        dur = float(duration_sec)
        w, h, f = int(width), int(height), int(fps)
        timeout = float(timeout if timeout is not None else DEFAULT_TIMEOUT_SECONDS)
    except Exception:
        raise ManimError("Invalid render dimensions, duration or timeout.")
    if not (1.0 <= dur <= 180.0):
        raise ManimError("Manim scene duration must be between 1 and 180 seconds.")
    if w < 64 or h < 64 or w > 7680 or h > 7680 or w % 2 or h % 2:
        raise ManimError("Manim output dimensions must be even numbers between 64 and 7680.")
    if f < 1 or f > 60:
        raise ManimError("Manim output fps must be between 1 and 60.")
    prepared = prepare_spec(spec, duration_sec=dur, scene_title=scene_title)
    font = info.get("font")
    target = Path(out_path)
    target.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="kfw-manim-") as td:
        work = Path(td)
        script = work / "kfw_manim_scene.py"
        script.write_text(_scene_source(prepared, width=w, height=h, fps=f, duration=dur, font=font), encoding="utf-8")
        media = work / "media"
        cmd = [sys.executable, "-m", "manim", "render", "--disable_caching", "--format", "mp4",
               "-r", "%d,%d" % (w, h), "--fps", str(f), "--media_dir", str(media),
               "--progress_bar", "none", "--verbosity", "WARNING", str(script), "ManimLesson"]
        env = _safe_subprocess_env(info.get("latex_bin"))
        try:
            proc = subprocess.run(cmd, cwd=str(work), env=env, capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", timeout=max(10.0, timeout))
        except subprocess.TimeoutExpired:
            raise ManimError("Manim took longer than %.0fs and was stopped. Split the scene into fewer beats, "
                             "shorten its duration, or try the Draft quality." % max(10.0, timeout))
        except OSError as exc:
            raise ManimError("Could not start Manim: %s" % exc)
        log = (proc.stdout or "") + "\n" + (proc.stderr or "")
        raw = _find_rendered_mp4(media)
        if proc.returncode != 0 or raw is None:
            raise ManimError("Manim could not render this scoreboard: %s" % _summarise_failure(log))
        staged = work / "normalised.mp4"
        probe = _normalise_video(raw, staged, width=w, height=h, fps=f, duration=dur)
        shutil.copyfile(staged, target)
    elapsed = round(time.perf_counter() - started, 2)
    return {
        "path": str(target), "width": probe.get("width") or w, "height": probe.get("height") or h,
        "fps": probe.get("fps") or f, "duration": probe.get("duration") or round(dur, 3),
        "bytes": target.stat().st_size, "render_seconds": elapsed, "engine": "manim",
        "manim_version": info.get("manim_version"), "theme": prepared.get("theme"),
        "font": font, "beats": len(prepared.get("beats") or []),
    }


def main(argv: list[str] | None = None) -> int:
    """Standalone CLI: render a JSON scoreboard locally without starting Video Studio."""
    import argparse
    parser = argparse.ArgumentParser(
        description="Render a validated Manim scoreboard to a free local MP4 (no MiniMax calls).")
    parser.add_argument("scoreboard", nargs="?", help="Path to a JSON scoreboard ({title, theme, beats:[...]}).")
    parser.add_argument("-o", "--out", help="Output MP4 path (default: alongside the scoreboard).")
    parser.add_argument("--duration", type=float, default=8.0, help="Output duration in seconds (1–180).")
    parser.add_argument("--width", type=int, default=1920)
    parser.add_argument("--height", type=int, default=1080)
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--quality", choices=["standard", "draft"], default="standard")
    parser.add_argument("--title", default="", help="Fallback lesson title when the scoreboard has none.")
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT_SECONDS)
    parser.add_argument("--info", action="store_true", help="Print local runtime capabilities and exit.")
    args = parser.parse_args(argv)
    if args.info or not args.scoreboard:
        print(json.dumps(runtime_info(), ensure_ascii=False, indent=2))
        return 0 if args.info or runtime_info().get("available") else 2
    try:
        spec = json.loads(Path(args.scoreboard).read_text(encoding="utf-8-sig"))
        w, h, fps = output_dimensions(args.width, args.height, args.fps, quality=args.quality)
        output = Path(args.out) if args.out else Path(args.scoreboard).with_suffix(".mp4")
        result = render_scene(spec, output, duration_sec=args.duration, width=w, height=h, fps=fps,
                              scene_title=args.title, timeout=args.timeout)
    except (ManimError, OSError, ValueError, json.JSONDecodeError) as exc:
        print("Manim tool error: %s" % exc, file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
