# -*- coding: utf-8 -*-
"""Platform-ready local delivery packages for Video Studio.

Vertical variants are genuine 1080×1920 masters: suitable Manim scenes are re-laid-out and
re-rendered natively as portraits (free, cached), while generated footage is framed over a
cinematic blurred backdrop. Captions are burned in and shipped as SRT/VTT sidecars plus
cover art, metadata drafts and a technical validation report. All work is local/FFmpeg.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
import urllib.parse
import uuid
from pathlib import Path
from typing import Any

import video_manim
import video_html
import video_media
import video_subtitles as vsub
import video_studio as vs

PLATFORM_ORDER = ["bilibili", "youtube", "tiktok", "youtube_shorts", "instagram_reels", "douyin", "xiaohongshu", "wechat_channels"]
PLATFORMS: dict[str, dict[str, Any]] = {
    "bilibili": {"label": "Bilibili", "label_zh": "哔哩哔哩", "orientation": "landscape", "width": 1920, "height": 1080, "fps": 30,
                 "max_duration": 28800, "title_max": 80, "tags": ["汉字", "字源", "医", "传统文化", "Manim", "知识动画"], "locale": "zh-CN"},
    "youtube": {"label": "YouTube", "label_zh": "YouTube", "orientation": "landscape", "width": 1920, "height": 1080, "fps": 30,
                "max_duration": 43200, "title_max": 100, "tags": ["Chinese Characters", "Etymology", "Chinese Culture", "Manim", "Education"], "locale": "zh-CN"},
    "tiktok": {"label": "TikTok", "label_zh": "TikTok", "orientation": "vertical", "width": 1080, "height": 1920, "fps": 30,
               "max_duration": 3600, "title_max": 100, "tags": ["#ChineseCharacters", "#Etymology", "#ChineseCulture", "#Manim", "#LearnOnTikTok"], "locale": "zh-CN"},
    "youtube_shorts": {"label": "YouTube Shorts", "label_zh": "YouTube Shorts", "orientation": "vertical", "width": 1080, "height": 1920, "fps": 30,
                       "max_duration": 180, "title_max": 100, "tags": ["#Shorts", "#ChineseCharacters", "#Etymology", "#Manim"], "locale": "zh-CN"},
    "instagram_reels": {"label": "Instagram Reels", "label_zh": "Instagram Reels", "orientation": "vertical", "width": 1080, "height": 1920, "fps": 30,
                        "max_duration": 180, "title_max": 100, "tags": ["#ChineseCharacters", "#Etymology", "#ChineseCulture", "#Reels", "#Manim"], "locale": "zh-CN"},
    "douyin": {"label": "Douyin", "label_zh": "抖音", "orientation": "vertical", "width": 1080, "height": 1920, "fps": 30,
               "max_duration": 1800, "title_max": 55, "tags": ["汉字", "字源", "医", "传统文化", "知识分享", "Manim"], "locale": "zh-CN"},
    "xiaohongshu": {"label": "Xiaohongshu", "label_zh": "小红书", "orientation": "vertical", "width": 1080, "height": 1920, "fps": 30,
                    "max_duration": 900, "title_max": 40, "tags": ["汉字", "字源", "医", "传统文化", "知识科普", "Manim"], "locale": "zh-CN"},
    "wechat_channels": {"label": "WeChat Channels", "label_zh": "微信视频号", "orientation": "vertical", "width": 1080, "height": 1920, "fps": 30,
                        "max_duration": 1800, "title_max": 60, "tags": ["汉字", "字源", "医", "传统文化", "知识分享", "Manim"], "locale": "zh-CN"},
}


def list_platforms() -> list[dict[str, Any]]:
    out = []
    for pid in PLATFORM_ORDER:
        p = PLATFORMS[pid]
        out.append({"id": pid, "label": p["label"], "label_zh": p["label_zh"], "orientation": p["orientation"],
                    "width": p["width"], "height": p["height"], "fps": p["fps"], "max_duration": p["max_duration"],
                    "aspect": "16:9" if p["orientation"] == "landscape" else "9:16"})
    return out


def _safe(text: Any, fallback: str = "video") -> str:
    s = re.sub(r"[^A-Za-z0-9_-]+", "_", str(text or "")).strip("_")
    return s[:50] or fallback


def _atomic_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _link_or_copy(src: Path, dst: Path) -> None:
    if dst.exists():
        try: dst.unlink()
        except OSError: pass
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def _md5_caption(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]


def _band_variant(project_id: str, project: dict[str, Any], *, full_w: int = 1920, full_h: int = 1080,
                  vertical: bool = False) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build a native content-area variant for a delivery orientation.

    Manim and HTML scenes are re-laid-out and rendered at the content aspect above the reserved
    black caption band (free, cached). Generated footage keeps its whole picture via a cinematic
    blurred frame when its aspect differs. The layout band is applied later by render_timeline.
    """
    base = vs._project_dir(project_id)
    out = copy.deepcopy(project)
    out["format"] = {"width": int(full_w), "height": int(full_h), "fps": 30, "audio_sample_rate": 48000, "audio_channels": 2}
    cw, ch, band_px = vs.content_canvas(out, width=full_w, height=full_h)
    assets = {a["id"]: a for a in out.get("assets") or []}
    scenes = {s.get("id"): s for s in (out.get("plan") or {}).get("scenes") or []}
    rendered, framed = [], []
    design = video_html.design_system(project)
    cache_tag = "vertical" if vertical else "band_%d" % ch
    for tr in (out.get("timeline") or {}).get("tracks") or []:
        if tr.get("type") != "video":
            continue
        for clip in tr.get("clips") or []:
            asset = assets.get(clip.get("asset_id"))
            if not asset:
                continue
            scene = scenes.get(clip.get("scene_id")); prov = asset.get("provenance") or {}
            engine = None; spec = None
            if prov.get("source") in ("manim-local", "manim-local-vertical", "manim-local-band") and scene and isinstance(scene.get("manim"), dict) and scene.get("manim", {}).get("beats"):
                engine = "manim"; spec = scene["manim"]
            elif prov.get("source") in ("html-local", "html-local-vertical", "html-local-band") and scene and isinstance(scene.get("html"), dict) and scene.get("html", {}).get("beats"):
                engine = "html"; spec = scene["html"]
            if engine:
                dur = float(clip.get("duration") or scene.get("duration_sec") or 1)
                if asset.get("width") == cw and asset.get("height") == ch and prov.get("source") == engine + "-local" and not vertical:
                    rendered.append({"scene_id": scene.get("id"), "title": scene.get("title"), "asset_id": asset.get("id"), "duration": dur, "engine": engine})
                    continue
                key_src = json.dumps({"v": 3, "engine": engine, "spec": spec, "dur": dur, "w": cw, "h": ch, "fps": 30, "design": design if engine == "html" else None}, ensure_ascii=False, sort_keys=True)
                key = hashlib.sha1(key_src.encode("utf-8")).hexdigest()[:20]
                rel = "variants/%s/%s.mp4" % (cache_tag, key); dest = base / rel
                if not (dest.is_file() and dest.stat().st_size > 1000):
                    dest.parent.mkdir(parents=True, exist_ok=True); tmp = dest.with_suffix(".rendering.mp4")
                    try:
                        if engine == "manim":
                            video_manim.render_scene(spec, tmp, duration_sec=dur, width=cw, height=ch, fps=30,
                                                     scene_title=str(scene.get("title") or ""), timeout=420)
                        else:
                            video_html.render_scene(spec, tmp, duration_sec=dur, width=cw, height=ch, fps=30,
                                                    scene_title=str(scene.get("title") or ""), design=design, timeout=600)
                        os.replace(tmp, dest)
                    finally:
                        try: tmp.unlink(missing_ok=True)
                        except Exception: pass
                new_id = ("ast_v_" if vertical else "ast_b_") + key[:14]
                if new_id not in assets:
                    va = copy.deepcopy(asset)
                    suffix = " · 9:16 native" if vertical else " · band-fit native"
                    va.update({"id": new_id, "file": rel, "name": str(asset.get("name") or "Scene") + suffix,
                               "width": cw, "height": ch, "fps": 30, "duration": round(dur, 3), "has_audio": False, "role": "animation",
                               "provenance": {"source": engine + ("-local-vertical" if vertical else "-local-band"), "native_vertical": bool(vertical),
                                              "original_asset_id": asset["id"], "scene_id": scene.get("id"), "engine": engine, "free": True,
                                              "theme": (spec or {}).get("theme") if engine == "manim" else (design or {}).get("preset")}})
                    assets[new_id] = va; out["assets"].append(va)
                clip["asset_id"] = new_id; clip["asset_kind"] = "video"; clip["fit"] = "cover"; clip["crop"] = {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0}
                rendered.append({"scene_id": scene.get("id"), "title": scene.get("title"), "asset_id": new_id, "duration": dur, "engine": engine})
            elif asset.get("kind") in ("video", "image"):
                aw, ah = int(asset.get("width") or 0), int(asset.get("height") or 0)
                mismatch = bool(aw and ah and abs((aw / ah) - (cw / ch)) / (cw / max(1, ch)) > 0.03)
                if vertical or (mismatch and clip.get("fit", "cover") in ("cover", "blur")):
                    clip["fit"] = "blur"; clip["crop"] = {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0}
                    framed.append({"scene_id": clip.get("scene_id"), "title": scene.get("title") if scene else None, "asset_id": asset.get("id"), "name": asset.get("name")})
    manim_items = [x for x in rendered if x.get("engine") == "manim"]; html_items = [x for x in rendered if x.get("engine") == "html"]
    info = {"native_manim_scenes": manim_items, "native_html_scenes": html_items, "native_scenes": rendered, "framed_footage": framed}
    return out, info


def _vertical_variant(project_id: str, project: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    return _band_variant(project_id, project, full_w=1080, full_h=1920, vertical=True)


def _horizontal_variant(project_id: str, project: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    return _band_variant(project_id, project, full_w=1920, full_h=1080, vertical=False)

def _report(path: Path) -> str:
    p = subprocess.run([video_media.ffmpeg_exe(), "-hide_banner", "-i", str(path)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=45)
    return (p.stderr or "") + "\n" + (p.stdout or "")


def _tech_info(path: Path) -> dict[str, Any]:
    info = video_media.probe_media(path)
    report = _report(path)
    vm = re.search(r"Stream #.*?Video:\s*([A-Za-z0-9_]+)", report)
    am = re.search(r"Stream #.*?Audio:\s*([A-Za-z0-9_]+)", report)
    pm = re.search(r"Video:.*?\b(yuv\w+|yuva\w+|gbrp|rgb24)\b", report)
    sm = re.search(r"Audio:.*?,\s*(\d+)\s*Hz\s*,\s*([^,]+)", report)
    info["video_codec"] = (vm.group(1) if vm else "").lower()
    info["audio_codec"] = (am.group(1) if am else "").lower()
    info["pix_fmt"] = pm.group(1) if pm else ""
    info["audio_rate"] = int(sm.group(1)) if sm else None
    info["audio_layout"] = (sm.group(2).strip() if sm else "")
    try:
        data = path.read_bytes()[:8 * 1024 * 1024]
        info["faststart"] = bool(data.find(b"moov") >= 0 and data.find(b"mdat") >= 0 and data.find(b"moov") < data.find(b"mdat"))
    except Exception:
        info["faststart"] = False
    info["loudness"] = {}
    try:
        p = subprocess.run([video_media.ffmpeg_exe(), "-hide_banner", "-nostats", "-i", str(path), "-map", "0:a:0",
                            "-af", "loudnorm=print_format=json", "-f", "null", "-"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=120)
        matches = re.findall(r'\{\s*"input_i".*?\}', (p.stderr or "") + "\n" + (p.stdout or ""), re.S)
        if matches:
            loud = json.loads(matches[-1])
            info["loudness"] = {"integrated_lufs": float(loud.get("input_i") or 0), "true_peak_dbtp": float(loud.get("input_tp") or 0),
                                "lra": float(loud.get("input_lra") or 0)}
    except Exception:
        pass
    return info


def _checks_for(preset: dict[str, Any], tech: dict[str, Any], info: dict[str, Any], subtitle_count: int, cover_ok: bool) -> list[dict[str, Any]]:
    target = -14.0
    loud = tech.get("loudness") or {}
    checks = [
        {"id": "container", "label": "MP4 container · fast-start", "ok": bool(tech.get("faststart")), "detail": "moov atom before mdat" if tech.get("faststart") else "moov atom not at the start", "critical": True},
        {"id": "video_codec", "label": "H.264 video (High profile)", "ok": tech.get("video_codec") == "h264", "detail": str(tech.get("video_codec") or "missing"), "critical": True},
        {"id": "pix_fmt", "label": "yuv420p / 8-bit compatibility", "ok": tech.get("pix_fmt") == "yuv420p", "detail": str(tech.get("pix_fmt") or "missing"), "critical": True},
        {"id": "resolution", "label": "%d×%d (%s)" % (preset["width"], preset["height"], "16:9" if preset["orientation"] == "landscape" else "9:16"), "ok": tech.get("width") == preset["width"] and tech.get("height") == preset["height"], "detail": "%s×%s" % (tech.get("width"), tech.get("height")), "critical": True},
        {"id": "fps", "label": "%d fps constant cadence" % preset["fps"], "ok": abs(float(tech.get("fps") or 0) - preset["fps"]) < 0.05, "detail": "%s fps" % tech.get("fps"), "critical": True},
        {"id": "audio_codec", "label": "AAC stereo audio · 48 kHz", "ok": tech.get("audio_codec") == "aac" and tech.get("audio_rate") == 48000 and tech.get("audio_layout") in ("stereo", "2 channels"), "detail": "%s · %s Hz · %s" % (tech.get("audio_codec"), tech.get("audio_rate"), tech.get("audio_layout")), "critical": True},
        {"id": "duration", "label": "Timeline duration matches", "ok": abs(float(tech.get("duration") or 0) - float(info.get("duration") or 0)) < 0.12, "detail": "%.2fs reel / %.2fs timeline" % (float(tech.get("duration") or 0), float(info.get("duration") or 0)), "critical": True},
        {"id": "platform_duration", "label": "Within platform duration limit", "ok": float(tech.get("duration") or 0) <= float(preset.get("max_duration") or 999999) + 0.05, "detail": "%.1fs of %ds" % (float(tech.get("duration") or 0), int(preset.get("max_duration") or 0)), "critical": True},
        {"id": "loudness", "label": "Delivery loudness ≈ -14 LUFS", "ok": bool(loud) and abs(float(loud.get("integrated_lufs") or 0) - target) <= 2.0, "detail": ("%+.1f LUFS integrated" % float(loud.get("integrated_lufs"))) if loud else "not measured", "critical": True},
        {"id": "true_peak", "label": "True peak leaves headroom", "ok": bool(loud) and float(loud.get("true_peak_dbtp") or 0) <= -0.5, "detail": ("%+.1f dBTP" % float(loud.get("true_peak_dbtp"))) if loud else "not measured", "critical": False},
        {"id": "captions", "label": "Subtitle sidecars included", "ok": subtitle_count > 0, "detail": "%d caption files" % subtitle_count, "critical": False},
        {"id": "cover", "label": "Platform cover generated", "ok": cover_ok, "detail": "cover.jpg", "critical": False},
    ]
    return checks


def _fmt_tc_cn(sec: float) -> str:
    s = int(round(sec))
    return "%02d:%02d" % (s // 60, s % 60)


def _metadata(platform_id: str, project: dict[str, Any]) -> dict[str, Any]:
    preset = PLATFORMS[platform_id]
    plan = project.get("plan") or {}
    brief = project.get("brief") or {}
    title = str(plan.get("title") or project.get("name") or "Video").strip()
    logline = str(plan.get("logline") or brief.get("topic") or "").strip()
    scenes = plan.get("scenes") or []
    chapters = [{"start": round(float(s.get("start_sec") or 0), 3), "time": _fmt_tc_cn(float(s.get("start_sec") or 0)), "title": str(s.get("title") or "Scene %s" % s.get("index"))} for s in scenes]
    lines = [logline, ""] + ["%s  %s" % (c["time"], c["title"]) for c in chapters]
    notes = str(brief.get("source_notes") or "").strip()
    if notes:
        lines += ["", "资料与字形来源：" + notes]
    tags = list(preset.get("tags") or [])
    if tags and str(tags[0]).startswith("#"):
        lines += ["", " ".join(tags)]
    else:
        lines += ["", " ".join("#" + x.replace(" ", "") for x in tags)]
    lines += ["", "交付预设：%s · %d×%d · %dfps · H.264/AAC · 字幕样式与标题为可编辑草稿，发布前请按平台最新规范复核。" % (preset["label"], preset["width"], preset["height"], preset["fps"])]
    description = "\n".join(lines).strip()
    if len(description) > 4900:
        description = description[:4880].rstrip() + "\n…"
    return {
        "platform": platform_id, "platform_label": preset["label"], "locale": preset["locale"],
        "title": title[:int(preset.get("title_max") or 100)], "description": description,
        "tags": tags, "category": "Education", "content_language": "zh-CN",
        "chapters": chapters, "thumbnail": "cover.jpg", "video": None,
        "note": "Suggested metadata draft generated locally from your approved plan. Review before publishing.",
    }


def _wrap_text(draw, text: str, font, max_width: int) -> list[str]:
    lines, cur = [], ""
    for ch in text:
        if ch == "\n":
            lines.append(cur); cur = ""; continue
        if cur and draw.textlength(cur + ch, font=font) > max_width:
            lines.append(cur); cur = ch
        else:
            cur += ch
    if cur: lines.append(cur)
    return lines


def _make_cover(project: dict[str, Any], orientation: str, out_path: Path) -> None:
    from PIL import Image, ImageDraw, ImageFont
    W, H = (1280, 720) if orientation == "landscape" else (1080, 1920)
    plan = project.get("plan") or {}
    title = str(plan.get("title") or project.get("name") or "Video")
    logline = str(plan.get("logline") or (project.get("brief") or {}).get("topic") or "")
    img = Image.new("RGB", (W, H), "#102428"); px = img.load()
    c1 = (11, 31, 36); c2 = (24, 62, 61)
    for y in range(H):
        t = y / max(1, H - 1)
        rh, gh, bh = [int(c1[i] * (1 - t) + c2[i] * t) for i in range(3)]
        for x in range(W): px[x, y] = (rh, gh, bh)
    d = ImageDraw.Draw(img, "RGBA")
    # Soft vignette and abstract glyph panels.
    d.ellipse((W * 0.58, -H * 0.08, W * 1.16, H * 0.5), fill=(93, 190, 166, 22))
    d.ellipse((-W * 0.22, H * 0.68, W * 0.34, H * 1.25), fill=(245, 207, 132, 18))
    try:
        fb = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", int(W * 0.095 if orientation == "vertical" else 48))
        fs = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", int(W * 0.037 if orientation == "vertical" else 25))
        fg = ImageFont.truetype(r"C:\Windows\Fonts\simkai.ttf", int(W * 0.32 if orientation == "vertical" else 300))
        fm = ImageFont.truetype(r"C:\Windows\Fonts\segoeui.ttf", int(W * 0.025 if orientation == "vertical" else 18))
    except Exception:
        fb = fs = fg = fm = ImageFont.load_default()
    accent = (246, 222, 164, 255); cream = (248, 241, 224, 255); muted = (164, 202, 192, 255); teal = (138, 220, 198, 255)
    if orientation == "landscape":
        d.text((W * 0.065, H * 0.12), "VIDEO STUDIO  /  MANIM STORY", font=fm, fill=teal)
        x = int(W * 0.065); y = int(H * 0.25)
        for line in _wrap_text(d, title, fb, int(W * 0.58))[:3]:
            d.text((x, y), line, font=fb, fill=cream); y += int(fb.size * 1.32)
        y += 12
        for line in _wrap_text(d, logline, fs, int(W * 0.55))[:3]:
            d.text((x, y), line, font=fs, fill=muted); y += int(fs.size * 1.5)
        d.text((W * 0.065, H * 0.88), "医  ·  从箭袋到医治     |     120s", font=fm, fill=teal)
        d.text((W * 0.66, H * 0.12), "医", font=fg, fill=accent)
        d.rounded_rectangle((W * 0.67, H * 0.79, W * 0.94, H * 0.80), radius=3, fill=(240, 187, 119, 230))
    else:
        d.text((W * 0.09, H * 0.085), "VIDEO STUDIO  /  MANIM STORY", font=fm, fill=teal)
        bb = d.textbbox((0, 0), "医", font=fg)
        d.text(((W - (bb[2] - bb[0])) / 2 - bb[0], H * 0.20), "医", font=fg, fill=accent)
        d.rounded_rectangle((W * 0.30, H * 0.585, W * 0.70, H * 0.588), radius=3, fill=(240, 187, 119, 230))
        y = int(H * 0.635); x = int(W * 0.085)
        for line in _wrap_text(d, title, fb, int(W * 0.83))[:3]:
            d.text((x, y), line, font=fb, fill=cream); y += int(fb.size * 1.34)
        y += 22
        for line in _wrap_text(d, logline, fs, int(W * 0.82))[:4]:
            d.text((x, y), line, font=fs, fill=muted); y += int(fs.size * 1.52)
        d.text((W * 0.085, H * 0.93), "从箭袋，到医治。  120s", font=fm, fill=teal)
    img.save(str(out_path), "JPEG", quality=91, optimize=True)


def _tech_checks_markdown(platform: dict[str, Any], checks: list[dict[str, Any]], meta: dict[str, Any], info: dict[str, Any]) -> str:
    lines = ["# %s delivery report" % platform["label"], "", "- **Technical preset:** %d×%d · %dfps · H.264 High / AAC · yuv420p MP4" %
             (platform["width"], platform["height"], platform["fps"]), "- **Status:** %s" % ("READY — checks passed" if all(c["ok"] or not c.get("critical") for c in checks) else "REVIEW NEEDED"),
             "- **Title:** %s" % meta["title"], ""]
    lines += ["| Check | Result | Detail |", "|---|---|---|"]
    for c in checks:
        lines.append("| %s | %s | %s |" % (c["label"], "PASS" if c["ok"] else ("FAIL" if c.get("critical") else "NOTE"), str(c["detail"]).replace("|", "/")))
    lines += ["", "Technical delivery presets are local best-practice targets, not an official platform certification. Check current platform specifications before publishing.", ""]
    return "\n".join(lines)


def export_platforms(project_id: str, platform_ids: list[str] | None = None, language: str | None = None) -> dict[str, Any]:
    """Render orientation masters once, then materialise per-platform packages and records."""
    pids = [p for p in (platform_ids or PLATFORM_ORDER) if p in PLATFORMS]
    if not pids:
        raise vs.VideoStudioError("Choose at least one supported platform.")
    with vs._lock_for("project:" + project_id):
        project = copy.deepcopy(vs._read_project_unlocked(project_id))
    if not any((t.get("clips") or []) for t in (project.get("timeline") or {}).get("tracks") or []):
        raise vs.VideoStudioError("The timeline is empty. Add media before building platform packages.")
    sub = vsub.get_subtitles(project)
    lang = vsub.normalize_language(language or sub.get("language"), project=project)
    orig = vsub.original_language(project)
    other = "en" if orig == "zh" else "zh"
    if lang in (other, "bilingual") and sub.get("cues") and any(not (c.get("texts") or {}).get(other) for c in sub["cues"]):
        raise vs.VideoStudioError("The %s subtitle translation is incomplete. Generate subtitles in that language first." % ("English" if other == "en" else "Chinese"))
    project["subtitles"] = {**sub, "language": lang}
    base = vs._project_dir(project_id)
    did = "dlv_" + uuid.uuid4().hex[:12]
    ddir = base / "deliveries" / did
    (ddir / "_masters").mkdir(parents=True, exist_ok=True)
    needs = sorted({PLATFORMS[p]["orientation"] for p in pids})
    masters: dict[str, dict[str, Any]] = {}
    started = time.time()
    for orient in needs:
        if orient == "vertical":
            variant, vinfo = _vertical_variant(project_id, project)
        else:
            variant, vinfo = _horizontal_variant(project_id, project)
        variant["format"] = {"width": variant["format"]["width"], "height": variant["format"]["height"], "fps": 30,
                             "audio_sample_rate": 48000, "audio_channels": 2}
        master = ddir / "_masters" / (orient + ".mp4")
        try:
            info = video_media.render_timeline(variant, base, master, delivery=True)
        except Exception as exc:
            raise vs.VideoStudioError("Platform master render failed (%s): %s" % (orient, str(getattr(exc, "message", None) or exc)[:900]), kind="media")
        tech = _tech_info(master)
        masters[orient] = {"path": master, "info": info, "tech": tech, "variant_info": vinfo}
    records: list[dict[str, Any]] = []
    for plat_id in pids:
        preset = PLATFORMS[plat_id]; orient = preset["orientation"]; mmaster = masters[orient]
        pkg = ddir / plat_id; pkg.mkdir(parents=True, exist_ok=True)
        stem = "video_%s_%sx%s" % (plat_id, preset["width"], preset["height"])
        mp4 = pkg / (stem + ".mp4"); _link_or_copy(mmaster["path"], mp4)
        files: list[dict[str, Any]] = []
        def add_file(path: Path, label: str) -> None:
            if path.is_file() and path.stat().st_size > 0:
                files.append({"name": path.name, "label": label, "relpath": str(path.relative_to(base)).replace("\\", "/"),
                              "bytes": path.stat().st_size, "mime": "video/mp4" if path.suffix == ".mp4" else ("image/jpeg" if path.suffix == ".jpg" else "text/plain" if path.suffix == ".txt" else "application/json")})
        add_file(mp4, "MP4 · %d×%d" % (preset["width"], preset["height"]))
        caption_count = 0
        for cap_lang in ("zh", "en", "bilingual"):
            for fmt in ("srt", "vtt"):
                txt = vsub.build_sidecar(sub.get("cues") or [], cap_lang, orig, fmt)
                # Only write a language file when it actually contains a cue block.
                if "-->" not in txt:
                    continue
                cp = pkg / ("captions.%s.%s" % (cap_lang, fmt)); _atomic_text(cp, txt); add_file(cp, "Captions · %s · %s" % (cap_lang.upper(), fmt.upper())); caption_count += 1
        cover = pkg / "cover.jpg"
        try:
            _make_cover(project, orient, cover); cover_ok = cover.is_file() and cover.stat().st_size > 1000
        except Exception:
            cover_ok = False
            try: cover.unlink()
            except Exception: pass
        if cover_ok: add_file(cover, "Platform cover")
        meta = _metadata(plat_id, project); meta["video"] = mp4.name
        mp = pkg / "metadata.json"; _atomic_text(mp, json.dumps(meta, ensure_ascii=False, indent=2)); add_file(mp, "Metadata · JSON")
        dp = pkg / "description.txt"; _atomic_text(dp, meta["description"]); add_file(dp, "Title + description + tags draft")
        tech = mmaster["tech"]
        checks = _checks_for(preset, tech, {**mmaster["info"], "duration": mmaster["info"].get("duration")}, caption_count, cover_ok)
        ready = all(c["ok"] or not c.get("critical") for c in checks)
        vp = pkg / "validation.json"
        _atomic_text(vp, json.dumps({"platform": plat_id, "preset": {"width": preset["width"], "height": preset["height"], "fps": preset["fps"], "loudness_lufs": -14.0},
                                     "ready": ready, "checks": checks, "measured": tech}, ensure_ascii=False, indent=2))
        add_file(vp, "Validation · JSON")
        rp = pkg / "validation.md"; _atomic_text(rp, _tech_checks_markdown(preset, checks, meta, tech)); add_file(rp, "Validation report · MD")
        native = mmaster["variant_info"].get("native_manim_scenes") or []
        native_html = mmaster["variant_info"].get("native_html_scenes") or []
        framed = mmaster["variant_info"].get("framed_footage") or []
        warnings = []
        if not ready: warnings.append("Some critical delivery checks need review — see validation.md.")
        if orient == "vertical":
            warnings.append("Native content re-layout: %d Manim + %d HTML scenes; framed generated footage: %d (blurred backdrop, no subject cropped); black caption band reserved." % (len(native), len(native_html), len(framed)))
        if preset.get("max_duration", 0) and mmaster["tech"].get("duration", 0) < 1:
            warnings.append("Duration was not detected.")
        records.append({"id": did + "_" + plat_id, "delivery_id": did, "created_at": vs._now(), "platform_id": plat_id, "label": preset["label"], "label_zh": preset["label_zh"],
                        "orientation": orient, "format": {"width": preset["width"], "height": preset["height"], "fps": preset["fps"], "aspect": "16:9" if orient == "landscape" else "9:16"},
                        "subtitle_language": lang, "subtitle_count": len(sub.get("cues") or []), "burned_subtitles": bool(sub.get("enabled") and sub.get("burn_in") and sub.get("cues")),
                        "status": "ready" if ready else "review", "checks": checks, "warnings": warnings,
                        "files": files, "package_dir": str(pkg.relative_to(base)).replace("\\", "/"),
                        "mp4_name": mp4.name, "cover_name": "cover.jpg" if cover_ok else None,
                        "metadata": {k: meta.get(k) for k in ("title", "tags", "locale", "chapters")},
                        "measured": {k: tech.get(k) for k in ("duration", "width", "height", "fps", "video_codec", "audio_codec", "pix_fmt", "bytes", "loudness")},
                        "vertical_design": {"native_manim_scenes": len(native), "native_html_scenes": len(native_html), "native_scenes": len(native) + len(native_html), "framed_footage": len(framed)},
                        "render_seconds": round(time.time() - started, 1)})
    with vs._lock_for("project:" + project_id):
        live = vs._read_project_unlocked(project_id)
        live.setdefault("deliveries", [])
        live["deliveries"] = records + [d for d in live["deliveries"] if isinstance(d, dict)]
        live["deliveries"] = live["deliveries"][:32]
        vs._create_version_in(live, "Platform delivery · %d package(s)" % len(records), "Local platform packaging · %s · subtitles %s" % (", ".join(pids), lang), "export")
        vs._append_chat_in(live, "assistant", "已生成 %d 个平台交付包（%s）。每个包包含 MP4、封面、字幕/SRT/VTT、平台元数据草稿与技术验证报告；所有渲染均在本机完成，未产生新 API 费用。" %
                           (len(records), "、".join(PLATFORMS[p]["label_zh"] for p in pids)), {"kind": "platform_delivery", "delivery_id": did})
        vs._write_project_unlocked(live)
    return vs.get_project(project_id)


def delivery_file_path(project_id: str, delivery_id: str, name: str) -> tuple[Path, str]:
    """Resolve a package file only through a saved delivery record (no arbitrary paths)."""
    project = vs.get_project(project_id)
    rec = next((d for d in project.get("deliveries") or [] if isinstance(d, dict) and d.get("id") == delivery_id), None)
    if not rec:
        raise vs.VideoStudioError("Delivery package not found.", kind="not_found", status=404)
    item = next((f for f in rec.get("files") or [] if f.get("name") == name), None)
    if not item:
        raise vs.VideoStudioError("File not found in this delivery package.", kind="not_found", status=404)
    base = vs._project_dir(project_id).resolve()
    path = (base / str(item.get("relpath") or "")).resolve()
    if base not in path.parents or not path.is_file():
        raise vs.VideoStudioError("Delivery file is missing on disk.", kind="not_found", status=404)
    return path, str(item.get("mime") or "application/octet-stream")
