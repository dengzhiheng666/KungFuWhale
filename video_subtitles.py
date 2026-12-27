# -*- coding: utf-8 -*-
"""Subtitle generation, styling, sidecars and PNG caption overlays for Video Studio.

Subtitle cues are project data. Script generation is free and deterministic; ASR is an
explicit opt-in paid action handled by :func:`generate_asr_cues`. No model-written code
is executed here. Caption PNGs are rendered locally with Pillow and burned in by FFmpeg.
"""
from __future__ import annotations

import copy
import re
from pathlib import Path
from typing import Any

LANGS = ("zh", "en", "bilingual")
MAX_ZH_CHUNK = 20
MAX_EN_CHUNK = 66


def original_language(project: dict[str, Any]) -> str:
    lang = str((project.get("brief") or {}).get("language") or project.get("language") or "zh").lower()
    return "en" if lang.startswith("en") else "zh"


def default_style() -> dict[str, Any]:
    return {
        "preset": "clean", "font": "sans", "bold": True, "font_size": 46,
        "color": "#FFFFFF", "secondary_color": "#FFE08A",
        "outline_color": "#0B1220", "outline_width": 3,
        "bg_color": "#000000", "bg_opacity": 0.0,
        "position": "bottom", "align": "center", "margin_pct": 7.0,
        "max_width_pct": 86.0, "line_height": 1.18, "radius": 16.0,
        "padding_x": 22.0, "padding_y": 9.0,
    }


def presets() -> dict[str, dict[str, Any]]:
    base = default_style()
    return {
        "clean": {**base, "preset": "clean"},
        "boxed": {**base, "preset": "boxed", "bg_opacity": 0.72, "bg_color": "#0B1220", "outline_width": 1, "font_size": 44},
        "bold": {**base, "preset": "bold", "font": "heavy", "font_size": 54, "color": "#FFE45C", "outline_width": 5, "secondary_color": "#FFFFFF"},
        "serif": {**base, "preset": "serif", "font": "serif", "bold": False, "font_size": 48, "color": "#FFF7E8", "secondary_color": "#F6D58A", "outline_width": 2},
        "kai": {**base, "preset": "kai", "font": "kai", "bold": False, "font_size": 50, "color": "#FFF2CC", "secondary_color": "#D7F4FF", "outline_width": 2, "outline_color": "#2A1A12"},
    }


_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def _hex(value: Any, fallback: str) -> str:
    text = str(value or "").strip()
    if _HEX.match(text):
        return text.upper()
    if re.match(r"^#[0-9a-fA-F]{3}$", text):
        return "#" + "".join(ch * 2 for ch in text[1:]).upper()
    return fallback


def normalize_style(raw: Any) -> dict[str, Any]:
    s = default_style()
    if isinstance(raw, dict):
        for k in ("preset", "position", "align", "font"):
            if k in raw:
                s[k] = str(raw.get(k) or s[k])
        if s["preset"] not in presets():
            s["preset"] = "clean"
        if s["font"] not in ("sans", "heavy", "serif", "kai"):
            s["font"] = "sans"
        if s["position"] not in ("bottom", "center", "top"):
            s["position"] = "bottom"
        if s["align"] not in ("left", "center", "right"):
            s["align"] = "center"
        s["bold"] = bool(raw.get("bold", s["bold"]))
        for k in ("color", "secondary_color", "outline_color", "bg_color"):
            s[k] = _hex(raw.get(k), s[k])
        s["font_size"] = max(20, min(96, float(raw.get("font_size", s["font_size"]))))
        s["outline_width"] = max(0, min(10, float(raw.get("outline_width", s["outline_width"]))))
        s["bg_opacity"] = max(0.0, min(1.0, float(raw.get("bg_opacity", s["bg_opacity"]))))
        s["margin_pct"] = max(1.0, min(30.0, float(raw.get("margin_pct", s["margin_pct"]))))
        s["max_width_pct"] = max(40.0, min(98.0, float(raw.get("max_width_pct", s["max_width_pct"]))))
        s["line_height"] = max(1.0, min(1.8, float(raw.get("line_height", s["line_height"]))))
        s["radius"] = max(0.0, min(60.0, float(raw.get("radius", s["radius"]))))
        s["padding_x"] = max(0.0, min(80.0, float(raw.get("padding_x", s["padding_x"]))))
        s["padding_y"] = max(0.0, min(60.0, float(raw.get("padding_y", s["padding_y"]))))
    return s


def normalize_language(value: Any, *, project: dict[str, Any] | None = None) -> str:
    text = str(value or "").strip().lower().replace("-", "_")
    if text in ("both", "bi", "bilingual", "zh_en", "zh_en_bilingual"):
        return "bilingual"
    if text in ("english", "en_us", "en_gb", "en"):
        return "en"
    if text in ("chinese", "zh_cn", "zh_tw", "zh"):
        return "zh"
    return original_language(project or {}) if project is not None else "zh"


def get_subtitles(project: dict[str, Any]) -> dict[str, Any]:
    raw = project.get("subtitles") if isinstance(project.get("subtitles"), dict) else {}
    orig = original_language(project)
    cues = []
    for i, c in enumerate(raw.get("cues") or []):
        if not isinstance(c, dict):
            continue
        try:
            start = round(max(0.0, float(c.get("start") or 0)), 3)
            end = round(max(start, float(c.get("end") or 0)), 3)
        except Exception:
            continue
        if end - start < 0.05:
            continue
        texts = {}
        for lang in ("zh", "en"):
            val = (c.get("texts") or {}).get(lang) if isinstance(c.get("texts"), dict) else None
            if val:
                texts[lang] = str(val).strip()[:1000]
        if not texts:
            continue
        cues.append({"id": str(c.get("id") or "cue_%04d" % (i + 1)), "start": start, "end": end,
                     "kind": "asr" if c.get("kind") == "asr" else "script",
                     "scene_id": c.get("scene_id"), "line_id": c.get("line_id"), "texts": texts})
    cache = {str(k)[:1200]: str(v)[:1600] for k, v in (raw.get("translation_cache") or {}).items()
             if isinstance(k, str) and isinstance(v, str)} if isinstance(raw.get("translation_cache"), dict) else {}
    return {
        "version": 1, "enabled": bool(raw.get("enabled", False)), "burn_in": bool(raw.get("burn_in", True)),
        "source": "asr" if raw.get("source") == "asr" else "script",
        "language": normalize_language(raw.get("language") or orig, project=project),
        "cues": cues, "style": normalize_style(raw.get("style")), "original_language": orig,
        "translation_cache": cache, "updated_at": raw.get("updated_at"),
        "asr_cost_usd": float(raw.get("asr_cost_usd") or 0),
        "translation_error": str(raw.get("translation_error") or "")[:500],
        "auto_generated": bool(raw.get("auto_generated", False)),
        "auto_signature": str(raw.get("auto_signature") or "")[:128],
    }


def _clean(text: Any) -> str:
    text = str(text or "").replace("\u3000", " ")
    # Spoken scripts may contain stage/pause markers for delivery; captions must show clean text only.
    text = re.sub(r"[\u23e9-\u23fa\u25b6\u25ba\u23ef\u23f8\u23f9\u23f5\ufe0f]", "", text)
    return re.sub(r"[ \t]+", " ", text).strip()


def _hard_split(text: str, limit: int) -> list[str]:
    out = []
    while len(text) > limit:
        cut = limit
        # Prefer a natural boundary near the limit (closing quote, punctuation, space).
        window = text[:limit + 1]
        for mark in ("」", "”", "。", "！", "？", "，", "、", "；", " "):
            j = window.rfind(mark)
            if j >= max(4, limit // 2):
                cut = j + 1
                break
        out.append(text[:cut].strip())
        text = text[cut:].strip()
    if text:
        out.append(text)
    return [x for x in out if x]


def split_for_cues(text: str, lang: str) -> list[str]:
    """Split narration into short readable subtitle cues (not whole paragraphs)."""
    text = _clean(text).replace("\r", " ").replace("\n", " ")
    if not text:
        return []
    limit = MAX_ZH_CHUNK if lang == "zh" else MAX_EN_CHUNK
    if lang == "zh":
        sentences = [x.strip() for x in re.findall(r"[^。！？!?；;]+[。！？!?；;]*", text) if x.strip()]
    else:
        sentences = [x.strip() for x in re.findall(r"[^.!?;]+[.!?;]*", text) if x.strip()]
    chunks: list[str] = []
    for sentence in sentences:
        if len(sentence) <= limit:
            chunks.append(sentence)
            continue
        if lang == "zh":
            clauses = [x.strip() for x in re.findall(r"[^，,、：:]+[，,、：:]*", sentence) if x.strip()]
            buf = ""
            for clause in clauses:
                if len(buf) + len(clause) <= limit:
                    buf += clause
                else:
                    if buf:
                        chunks.append(buf)
                        buf = ""
                    if len(clause) > limit:
                        chunks.extend(_hard_split(clause, limit))
                    else:
                        buf = clause
            if buf:
                chunks.append(buf)
        else:
            buf = ""
            for word in sentence.split():
                if len(buf) + len(word) + (1 if buf else 0) <= limit:
                    buf = (buf + " " + word).strip()
                else:
                    if buf:
                        chunks.append(buf)
                    if len(word) > limit:
                        chunks.extend(_hard_split(word, limit))
                        buf = ""
                    else:
                        buf = word
            if buf:
                chunks.append(buf)
    # Merge tiny orphan punctuation/fragments into a neighbour when it stays readable.
    merged: list[str] = []
    for ch in chunks:
        if merged and (len(ch) <= 2 or (len(merged[-1]) + len(ch) <= limit and re.fullmatch(r"[。！？!?；;，,、：:”」’]+", ch))):
            merged[-1] = (merged[-1] + ch).strip()
        else:
            merged.append(ch)
    return merged or [text[:limit]]


def _weight(text: str, lang: str) -> float:
    clean = re.sub(r"[\s。！？!?；;，,、：:.”「」‘’\"'—\-（）()…·]", "", text)
    return max(1.0, float(len(clean)))


def _append_cues(cues: list[dict[str, Any]], *, text: str, lang: str, start: float, end: float,
                 scene_id: str | None, line_id: str | None, kind: str = "script") -> None:
    chunks = split_for_cues(text, lang)
    if not chunks or end <= start:
        return
    weights = [_weight(x, lang) for x in chunks]
    total = sum(weights) or 1.0
    inset = min(0.06, (end - start) * 0.025)
    cursor = start + inset
    span = max(0.05, (end - start) - 2 * inset)
    for i, (chunk, weight) in enumerate(zip(chunks, weights)):
        stop = cursor + span * weight / total if i < len(chunks) - 1 else end - inset
        if stop - cursor >= 0.04:
            cues.append({"id": "", "start": round(cursor, 3), "end": round(stop, 3), "kind": kind,
                         "scene_id": scene_id, "line_id": line_id, "texts": {lang: chunk}})
        cursor = stop


def _voice_clips(project: dict[str, Any]) -> list[dict[str, Any]]:
    tracks = (project.get("timeline") or {}).get("tracks") or []
    out = []
    for tr in tracks:
        if tr.get("type") != "audio":
            continue
        if tr.get("id") not in ("voice", "music", "sfx") or tr.get("id") == "voice":
            if tr.get("id") == "voice":
                out.extend(c for c in tr.get("clips") or [] if isinstance(c, dict))
            elif tr.get("id") not in ("music", "sfx"):
                out.extend(c for c in tr.get("clips") or [] if isinstance(c, dict) and (c.get("role") == "voice" or str(c.get("name") or "").find("· voice") >= 0))
    return sorted(out, key=lambda c: float(c.get("start") or 0))


def generate_script_cues(project: dict[str, Any]) -> list[dict[str, Any]]:
    """Build timed cues from the approved narration script and placed voice clips."""
    lang = original_language(project)
    scenes = (project.get("plan") or {}).get("scenes") or []
    voices = _voice_clips(project)
    used: set[str] = set()
    cues: list[dict[str, Any]] = []
    cursor_scene = 0.0
    total_end = 0.0
    for scene in scenes:
        s_start = float(scene.get("start_sec", cursor_scene) or 0)
        s_dur = float(scene.get("duration_sec") or 0)
        cursor_scene = s_start + max(0.0, s_dur)
        lines = scene.get("lines") or []
        # Slot each line. Prefer the exact voice asset, then the next unused voice clip in this scene.
        slots = []
        for line in lines:
            text = _clean(line.get("text"))
            if not text:
                continue
            clip = next((c for c in voices if c.get("asset_id") == line.get("audio_asset_id") and c.get("id") not in used), None)
            if clip is None:
                clip = next((c for c in voices if c.get("id") not in used and c.get("scene_id") == scene.get("id")), None)
            if clip:
                used.add(str(clip.get("id")))
                st = max(0.0, float(clip.get("start") or 0))
                en = st + max(0.05, float(clip.get("duration") or 0))
            else:
                st, en = None, None
            slots.append({"line": line, "text": text, "start": st, "end": en})
        # No voice for some/all lines: estimate slots across the scene in proportion to text length.
        missing = [x for x in slots if x["start"] is None]
        if missing:
            occupied = sorted((x["start"], x["end"]) for x in slots if x["start"] is not None)
            # Simple fallback: proportional split of the whole scene for all missing-weight lines.
            total_all = sum(_weight(x["text"], lang) for x in slots) or 1.0
            if not occupied:
                cur = s_start
                for x in slots:
                    d = max(0.2, s_dur * _weight(x["text"], lang) / total_all)
                    x["start"], x["end"] = cur, min(s_start + s_dur, cur + d)
                    cur = x["end"]
            else:
                free_start = s_start
                cur = s_start
                weights_missing = sum(_weight(x["text"], lang) for x in missing)
                # Distribute the unused portion of the scene by narration weight.
                used_d = sum(b - a for a, b in occupied)
                avail = max(0.2, s_dur - used_d)
                for x in missing:
                    d = max(0.2, avail * _weight(x["text"], lang) / (weights_missing or 1.0))
                    x["start"], x["end"] = cur, min(s_start + s_dur, cur + d)
                    cur = x["end"]
                    while any(abs(cur - a) < 0.02 for a, b in occupied):
                        cur = max(b for a, b in occupied if abs(cur - a) < 0.02)
        total_end = max([x["end"] or 0 for x in slots] + [s_start + s_dur, 0.01])
        for x in slots:
            if x["start"] is None or x["end"] is None or x["end"] <= x["start"]:
                continue
            _append_cues(cues, text=x["text"], lang=lang, start=x["start"], end=x["end"], scene_id=scene.get("id"),
                         line_id=(x["line"] or {}).get("id"))
    # Clamp, sort and ensure readable, non-overlapping cues.
    limit = float((project.get("plan") or {}).get("duration_sec") or total_end or 0)
    max_clip_end = 0.0
    for tr in (project.get("timeline") or {}).get("tracks") or []:
        for c in tr.get("clips") or []:
            max_clip_end = max(max_clip_end, float(c.get("start") or 0) + float(c.get("duration") or 0))
    limit = max(limit, max_clip_end)
    if limit <= 0:
        return []
    cues.sort(key=lambda c: (c["start"], c["end"]))
    for c in cues:
        c["start"] = round(max(0.0, min(limit, c["start"])), 3)
        c["end"] = round(max(c["start"] + 0.05, min(limit, c["end"])), 3)
    for i in range(len(cues) - 1):
        if cues[i]["end"] > cues[i + 1]["start"] - 0.02:
            new_end = max(cues[i]["start"] + 0.2, cues[i + 1]["start"] - 0.02)
            cues[i]["end"] = round(min(cues[i]["end"], new_end), 3)
    for i, c in enumerate(cues):
        c["id"] = "cue_%04d" % (i + 1)
    return cues


def generate_asr_cues(project: dict[str, Any], project_dir: str | Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Transcribe placed voice clips through the existing opt-in ASR tool.

    ASR returns clip-level segments here (not word timestamps). Long text is split with the
    same readable-cue rules and distributed over the clip's actual duration.
    """
    from tools import asr_tools
    lang = original_language(project)
    root = Path(project_dir).resolve()
    assets = {a.get("id"): a for a in project.get("assets") or []}
    cues: list[dict[str, Any]] = []
    cost = 0.0
    spent_seconds = 0.0
    for clip in _voice_clips(project):
        asset = assets.get(clip.get("asset_id"))
        if not asset:
            continue
        path = (root / str(asset.get("file") or "")).resolve()
        if root not in path.parents or not path.is_file():
            continue
        try:
            res = asr_tools.transcribe_path(path, timestamps=True, max_seconds=max(60, int(float(clip.get("duration") or 0) + 10)))
        except Exception as exc:
            raise ValueError("Audio transcription failed for “%s”: %s" % (asset.get("name") or asset.get("id"), str(getattr(exc, "message", None) or exc)[:600]))
        text = _clean(res.get("plain_text") or res.get("text"))
        st = max(0.0, float(clip.get("start") or 0))
        en = st + max(0.05, float(clip.get("duration") or 0))
        if text:
            _append_cues(cues, text=text, lang=lang, start=st, end=en, scene_id=clip.get("scene_id"), line_id=None, kind="asr")
        cost += float(res.get("cost_usd") or 0)
        spent_seconds += float(res.get("duration_seconds") or 0)
    cues.sort(key=lambda c: c["start"])
    for i, c in enumerate(cues):
        c["id"] = "cue_%04d" % (i + 1)
    return cues, {"source": "asr", "asr_cost_usd": round(cost, 6), "asr_seconds": round(spent_seconds, 2)}


def display_lines(cue: dict[str, Any], language: str, orig: str) -> list[tuple[str, bool]]:
    texts = cue.get("texts") or {}
    other = "en" if orig == "zh" else "zh"
    if language == "bilingual":
        out = []
        if texts.get(orig):
            out.append((texts[orig], False))
        if texts.get(other):
            out.append((texts[other], True))
        return out
    if texts.get(language):
        return [(texts[language], False)]
    return []


def _fmt_srt(t: float) -> str:
    ms = int(round(max(0.0, float(t)) * 1000))
    h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return "%02d:%02d:%02d,%03d" % (h, m, s, ms)


def build_sidecar(cues: list[dict[str, Any]], language: str, orig: str, fmt: str = "srt") -> str:
    lines = ["WEBVTT", ""] if fmt == "vtt" else []
    n = 0
    for cue in cues:
        display = display_lines(cue, language, orig)
        if not display:
            continue
        n += 1
        text = "\n".join(t for t, _ in display)
        if fmt == "vtt":
            lines += ["%d" % n, "%s --> %s" % (_fmt_srt(cue["start"]).replace(",", "."), _fmt_srt(cue["end"]).replace(",", ".")), text, ""]
        else:
            lines += ["%d" % n, "%s --> %s" % (_fmt_srt(cue["start"]), _fmt_srt(cue["end"])), text, ""]
    return "\n".join(lines).rstrip() + "\n"


# ---- Pillow caption overlay renderer (used by the local FFmpeg export) -----------------
_FONT_DIR = Path(r"C:\Windows\Fonts")


def _font_path(style: dict[str, Any]) -> str | None:
    choices = {
        "sans": ["msyhbd.ttc" if style.get("bold") else "msyh.ttc", "msyh.ttc", "simhei.ttf"],
        "heavy": ["simhei.ttf", "msyhbd.ttc", "msyh.ttc"],
        "serif": ["simsun.ttc", "msyh.ttc", "simhei.ttf"],
        "kai": ["simkai.ttf", "msyh.ttc", "simhei.ttf"],
    }
    for name in choices.get(str(style.get("font") or "sans"), choices["sans"]):
        p = _FONT_DIR / name
        if p.is_file():
            return str(p)
    return None


def _rgba(hex_color: str, alpha: int = 255) -> tuple[int, int, int, int]:
    s = _hex(hex_color, "#FFFFFF").lstrip("#")
    return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), max(0, min(255, int(alpha)))


def _wrap_tokens(text: str, font, max_width: int, stroke: int) -> list[str]:
    from PIL import Image, ImageDraw
    tmp = Image.new("RGBA", (max_width + 128, 256), (0, 0, 0, 0)); d = ImageDraw.Draw(tmp)
    # CJK glyphs can break anywhere; Latin words stay together.
    tokens = re.findall(r"[\u2e80-\u9fff\u3000-\u303f\uff00-\uffef]|[A-Za-z0-9À-ž'’\-]+|[\s]+|.", text)
    lines: list[str] = []
    for paragraph in text.split("\n"):
        tokens = re.findall(r"[\u2e80-\u9fff\u3000-\u303f\uff00-\uffef]|[A-Za-z0-9À-ž'’\-]+|[\s]+|.", paragraph)
        cur = ""
        for tok in tokens:
            candidate = cur + tok
            if cur.strip() and d.textlength(candidate.rstrip(), font=font) + 2 * stroke > max_width:
                lines.append(cur.rstrip())
                cur = tok.lstrip() if tok.isspace() else tok
            else:
                cur = candidate
        lines.append(cur.rstrip())
    return [x for x in lines if x] or [text]


def render_overlay_png(cue: dict[str, Any], style: dict[str, Any], language: str, orig: str,
                       width: int, height: int, out_path: str | Path, *, band_pct: float = 0.0) -> bool:
    """Render one transparent full-frame caption PNG. Returns False if no visible text."""
    from PIL import Image, ImageDraw, ImageFont
    display = display_lines(cue, language, orig)
    if not display:
        return False
    style = normalize_style(style)
    W, H = int(width), int(height)
    vertical = H > W
    scale = min(W / (1080 if vertical else 1920), H / (1920 if vertical else 1080)) * (1.06 if vertical else 1.0)
    font_px = max(14, int(round(float(style["font_size"]) * scale)))
    stroke = max(0, int(round(float(style["outline_width"]) * scale)))
    fp = _font_path(style)
    try:
        font = ImageFont.truetype(fp, font_px) if fp else ImageFont.load_default()
    except Exception:
        font = ImageFont.load_default()
    pad_x = int(round(float(style["padding_x"]) * scale)); pad_y = int(round(float(style["padding_y"]) * scale))
    max_w = int(W * float(style["max_width_pct"]) / 100.0)
    text_max = max(40, max_w - 2 * pad_x)
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    # Outline/shadow and main fill are drawn separately per wrapped line so bilingual lines can differ in colour.
    rows: list[tuple[str, tuple[int, int, int, int]]] = []
    for text, secondary in display:
        col = _rgba(style["secondary_color"] if secondary else style["color"])
        for line in _wrap_tokens(text, font, text_max, stroke):
            rows.append((line, col))
    line_h = int(round(font_px * float(style["line_height"])))
    # Measure using the actual font ascent/descent so boxes tightly hug the glyphs.
    probe = Image.new("RGBA", (8, 8), (0, 0, 0, 0)); pd = ImageDraw.Draw(probe)
    boxes = []
    for text, _ in rows:
        b = pd.textbbox((0, 0), text, font=font, stroke_width=stroke)
        boxes.append(b)
    widths = [int(d.textlength(text, font=font)) + 2 * stroke for text, _ in rows]
    block_w = max(widths + [10]) + 2 * pad_x
    line_heights = [max(line_h, (b[3] - b[1]) + 2) for b in boxes]
    block_h = sum(line_heights) + 2 * pad_y
    box_w = min(max_w, max(block_w, 24)); box_h = block_h
    margin = float(style["margin_pct"]) * H / 100.0
    band_h = max(0.0, min(0.4, float(band_pct or 0.0) / 100.0)) * H
    if vertical and style["position"] == "bottom" and band_h < 8:
        margin = max(margin, 0.14 * H)  # keep clear of vertical-video UI controls
    if style["align"] == "left":
        box_x = int((W - max_w) / 2)
    elif style["align"] == "right":
        box_x = int(W - (W - max_w) / 2 - box_w)
    else:
        box_x = int((W - box_w) / 2)
    if band_h >= 8:
        # Dedicated black subtitle band: centre the caption block vertically inside the
        # reserved lower strip; style.position controls only legacy overlay mode.
        box_y = int(H - band_h + max(0.0, (band_h - box_h) / 2.0))
    elif style["position"] == "top":
        box_y = int(margin)
    elif style["position"] == "center":
        box_y = int((H - box_h) / 2)
    else:
        box_y = int(H - margin - box_h)
    if float(style["bg_opacity"]) > 0.001:
        d.rounded_rectangle((box_x, box_y, box_x + box_w, box_y + box_h), radius=int(round(float(style["radius"]) * scale)),
                            fill=_rgba(style["bg_color"], 255.0 * float(style["bg_opacity"])))
    y = box_y + pad_y
    for i, ((text, col), lh, b, tw) in enumerate(zip(rows, line_heights, boxes, widths)):
        if style["align"] == "left":
            x = box_x + pad_x
        elif style["align"] == "right":
            x = box_x + box_w - pad_x - tw
        else:
            x = box_x + (box_w - tw) / 2
        # Anchor "la" places text at the ascender line; undo the glyph's upper offset with the bbox.
        tx = int(x - b[0]) if style["align"] != "center" else int(x)
        draw_y = int(y - b[1] + max(0, (lh - (b[3] - b[1])) / 2))
        if stroke:
            d.text((tx, draw_y), text, font=font, fill=col, stroke_width=stroke, stroke_fill=_rgba(style["outline_color"]))
        else:
            d.text((tx, draw_y), text, font=font, fill=col)
        y += lh
    img.save(str(out_path), "PNG")
    return True
