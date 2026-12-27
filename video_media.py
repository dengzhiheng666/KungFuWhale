# -*- coding: utf-8 -*-
"""Local media helpers for Video Studio: probing, frame extraction, SFX and MP4 export."""
from __future__ import annotations

import base64
import math
import random
import re
import shutil
import subprocess
import tempfile
import time
import wave
from pathlib import Path
from typing import Any

try:
    import imageio_ffmpeg
except Exception:  # pragma: no cover
    imageio_ffmpeg = None


class MediaError(Exception):
    pass


def ffmpeg_exe() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    if imageio_ffmpeg is not None:
        try:
            candidate = imageio_ffmpeg.get_ffmpeg_exe()
            if candidate and Path(candidate).is_file():
                return candidate
        except Exception:
            pass
    raise MediaError("FFmpeg is not available. Install imageio-ffmpeg or put ffmpeg on PATH.")


def _run(cmd: list[str], timeout: int = 60) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)


def probe_media(path: str | Path) -> dict[str, Any]:
    """Return media metadata using the bundled FFmpeg's stream report."""
    p = Path(path)
    info: dict[str, Any] = {"duration": 0.0, "width": None, "height": None, "fps": None,
                            "has_video": False, "has_audio": False, "bytes": 0, "kind": "other"}
    try:
        info["bytes"] = p.stat().st_size
    except OSError:
        raise MediaError("Media file not found.")
    try:
        proc = _run([ffmpeg_exe(), "-hide_banner", "-i", str(p)], timeout=30)
    except Exception as exc:
        raise MediaError("Could not inspect media: %s" % exc)
    report = (proc.stderr or "") + "\n" + (proc.stdout or "")
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", report)
    if m:
        info["duration"] = round(int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)), 3)
    vm = re.search(r"Stream #.*?Video:.*?(\d{2,5})x(\d{2,5})", report)
    if vm:
        info["has_video"] = True
        info["width"], info["height"] = int(vm.group(1)), int(vm.group(2))
        fm = re.search(r"(\d+(?:\.\d+)?)\s+fps", report)
        if fm:
            info["fps"] = round(float(fm.group(1)), 3)
    if re.search(r"Stream #.*?Audio:", report):
        info["has_audio"] = True
    if info["has_video"] and info["has_audio"]:
        info["kind"] = "video"
    elif info["has_video"]:
        # FFmpeg also reports a still image as one video frame.
        info["kind"] = "image" if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp") else "video"
    elif info["has_audio"]:
        info["kind"] = "audio"
    if info["kind"] in ("image", "audio") and not info["duration"]:
        info["duration"] = None
    if info["kind"] in ("image", "audio") and not info["has_video"] and p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"):
        info["kind"] = "image"
        info["has_video"] = False
    return info


def extract_frame_data_url(path: str | Path, at_sec: float = 1.0, width: int = 640) -> str:
    """Extract a JPEG frame for inspection / DeepSeek Flash vision review."""
    with tempfile.TemporaryDirectory(prefix="kfw-vframe-") as tmp:
        out = Path(tmp) / "frame.jpg"
        cmd = [ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y"]
        if Path(path).suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
            cmd += ["-i", str(path)]
        else:
            cmd += ["-ss", "%.3f" % max(0.0, float(at_sec)), "-i", str(path)]
        cmd += ["-frames:v", "1", "-vf", "scale=%d:-2" % int(width), "-q:v", "4", str(out)]
        proc = _run(cmd, timeout=45)
        if proc.returncode != 0 or not out.is_file():
            raise MediaError("Could not extract a frame from this media.")
        return "data:image/jpeg;base64," + base64.b64encode(out.read_bytes()).decode("ascii")


def _write_wav(path: Path, samples: list[float], rate: int = 48000) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        frames = bytearray()
        for v in samples:
            clamped = max(-1.0, min(1.0, v))
            frames += int(clamped * 32767).to_bytes(2, "little", signed=True)
        wf.writeframes(bytes(frames))


def generate_sfx(kind: str, out_path: str | Path, duration: float | None = None) -> dict[str, Any]:
    """Create tiny locally synthesized SFX without any paid API call.

    Supported: ``marker_scribble`` (dry whiteboard marker strokes), ``soft_chime``.
    """
    kind = str(kind or "").strip().lower()
    rate = 48000
    rng = random.Random(7319 if kind == "marker_scribble" else 9311)
    if kind == "marker_scribble":
        dur = float(duration or 2.0)
        dur = max(0.8, min(8.0, dur))
        n = int(rate * dur)
        samples = [0.0] * n
        # Three or four short strokes with tiny gaps, made from a squeaky band-limited
        # noise + a small low-frequency rumble. Low volume; sits nicely under dialogue.
        strokes = []
        cursor = 0.08
        while cursor < dur - 0.18:
            length = min(rng.uniform(0.25, 0.48), dur - cursor - 0.07)
            strokes.append((cursor, length))
            cursor += length + rng.uniform(0.08, 0.16)
        low_state = 0.0
        high_state = 0.0
        for start, length in strokes:
            a = int(start * rate); count = int(length * rate)
            phase = 0.0
            for j in range(count):
                idx = a + j
                if idx >= n:
                    break
                t = j / max(1, count - 1)
                env = min(1.0, (t * count) / (0.025 * rate), ((1 - t) * count) / (0.065 * rate))
                # Modulated squeak band with papery friction.
                phase += 2 * math.pi * (rng.uniform(950, 1450) + 400 * math.sin(t * math.pi)) / rate
                white = rng.uniform(-1, 1)
                high_state = 0.62 * high_state + 0.38 * white
                band = high_state - low_state
                low_state = 0.985 * low_state + 0.015 * white
                grit = 0.55 + 0.45 * math.sin(2 * math.pi * rng.uniform(27, 41) * (j / rate))
                samples[idx] = (0.085 * env * grit * (band * 0.7 + 0.26 * math.sin(phase))) * 0.9
        # Normalise peak to -8 dBFS so mixing stays comfortable.
        peak = max(1e-9, max(abs(x) for x in samples))
        gain = 0.40 / peak
        samples = [x * gain for x in samples]
    elif kind == "soft_chime":
        dur = float(duration or 1.4)
        dur = max(0.4, min(5.0, dur))
        n = int(rate * dur)
        samples = [0.0] * n
        notes = [(880.0, 0.00, 0.9), (1318.51, 0.12, 0.7), (1760.0, 0.24, 0.45)]
        for freq, start, amp in notes:
            for i in range(int(start * rate), n):
                t = (i - int(start * rate)) / rate
                env = math.exp(-4.8 * t) * min(1.0, t / 0.008)
                samples[i] += 0.14 * amp * env * (math.sin(2 * math.pi * freq * t) + 0.16 * math.sin(2 * math.pi * freq * 2.01 * t))
        peak = max(1e-9, max(abs(x) for x in samples))
        samples = [0.34 * x / peak for x in samples]
    else:
        raise MediaError("Unknown sound effect: %s" % kind)
    dest = Path(out_path)
    _write_wav(dest, samples, rate)
    return {"kind": kind, "path": str(dest), "duration": round(len(samples) / rate, 3), "sample_rate": rate}


def _find_font(bold: bool = True) -> str | None:
    if bold:
        names = ["msyhbd.ttc", "msyh.ttc", "simhei.ttf", "simsun.ttc", "NotoSansCJK-Bold.ttc", "Arial.ttf"]
    else:
        names = ["msyh.ttc", "simhei.ttf", "simsun.ttc", "Arial.ttf"]
    win = Path(os_path("WINDIR", "C:/Windows")) / "Fonts"
    candidates = [win / n for n in names]
    candidates += [Path("/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc"),
                   Path("/System/Library/Fonts/PingFang.ttc")]
    for c in candidates:
        if c.is_file():
            return str(c)
    return None


def os_path(name: str, default: str) -> str:
    import os
    return os.environ.get(name, default)


def render_title_png(text: str, width: int, height: int, out_path: Path, *,
                     position: str = "center", size_ratio: float = 0.085,
                     color: str = "#ffffff", background: str = "rgba(12,14,18,0.66)",
                     font_weight: str = "bold") -> Path:
    """Render a crisp title/caption card as a transparent PNG at project resolution."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except Exception as exc:
        raise MediaError("Pillow is needed for title cards: %s" % exc)
    text = str(text or "").strip()
    if not text:
        raise MediaError("Title text is empty.")
    W, H = max(64, int(width)), max(64, int(height))
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    fs = max(18, int(H * float(size_ratio)))
    font_path = _find_font(font_weight != "normal")
    try:
        font = ImageFont.truetype(font_path, fs) if font_path else ImageFont.load_default()
    except Exception:
        font = ImageFont.load_default()
    # Wrap by character budget measured with the real font; works for CJK and English.
    max_text_w = int(W * 0.82)
    def text_w(s: str) -> float:
        try:
            return float(draw.textlength(s, font=font))
        except Exception:
            return float(len(s) * fs * 0.6)
    lines: list[str] = []
    for paragraph in text.splitlines() or [text]:
        if not paragraph.strip():
            lines.append("")
            continue
        line = ""
        for ch in paragraph.strip():
            if text_w(line + ch) > max_text_w and line:
                lines.append(line)
                line = ch
            else:
                line += ch
        if line:
            lines.append(line)
    lines = lines[:6]
    line_h = int(fs * 1.32)
    block_h = line_h * len(lines)
    pad_x, pad_y = int(fs * 0.55), int(fs * 0.36)
    max_line_w = max((text_w(l) for l in lines), default=1.0)
    box_w = int(max_line_w + pad_x * 2)
    box_h = block_h + pad_y * 2
    if position == "bottom":
        cy = H - int(H * 0.13) - box_h // 2
    elif position == "top":
        cy = int(H * 0.12) + box_h // 2
    else:
        cy = H // 2
    cx = W // 2
    x0, y0 = cx - box_w // 2, cy - box_h // 2
    try:
        draw.rounded_rectangle((x0, y0, x0 + box_w, y0 + box_h), radius=max(10, fs // 4), fill=background)
    except Exception:
        draw.rectangle((x0, y0, x0 + box_w, y0 + box_h), fill=(12, 14, 18, 170))
    def parse_color(c: str):
        c = str(c or "#ffffff").lstrip("#")
        if len(c) == 3:
            c = "".join(ch * 2 for ch in c)
        if len(c) >= 6:
            return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), 255)
        return (255, 255, 255, 255)
    fill = parse_color(color)
    for i, line in enumerate(lines):
        tw = text_w(line)
        draw.text((cx - tw / 2, y0 + pad_y + i * line_h), line, font=font, fill=fill)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)
    return out_path


def _ffmpeg_input_for_clip(clip: dict[str, Any], asset_path: Path) -> list[str]:
    if clip.get("asset_kind") == "image":
        return ["-loop", "1", "-t", "%.3f" % max(0.05, float(clip.get("duration") or 1)), "-i", str(asset_path)]
    args = []
    source_start = max(0.0, float(clip.get("source_start") or 0))
    if source_start > 0:
        args += ["-ss", "%.3f" % source_start]
    args += ["-i", str(asset_path)]
    return args


def render_timeline(project: dict[str, Any], project_dir: str | Path, out_path: str | Path,
                    progress: Any = None, *, delivery: bool = False, target_lufs: float | None = None,
                    crf: int | None = None, preset: str | None = None, audio_bitrate: str | None = None,
                    burn_subtitles: bool | None = None) -> dict[str, Any]:
    """Compile the timeline to an MP4 with FFmpeg.

    Phase-1 coverage: multi-track video/image layer compositing with normalized crop,
    opacity; title PNG overlays; voice/music/SFX mix; frame-accurate cuts and placement.
    All glyph-like content is rendered locally as vector/raster typography, never by a
    generative video model.
    """
    exe = ffmpeg_exe()
    base = Path(project_dir).resolve()
    fmt = project.get("format") or {}
    FULL_W = int(fmt.get("width") or 1920); FULL_H = int(fmt.get("height") or 1080)
    FULL_W -= FULL_W % 2; FULL_H -= FULL_H % 2
    layout = project.get("layout") if isinstance(project.get("layout"), dict) else {}
    try:
        band_pct = max(0.0, min(40.0, float(layout.get("caption_band_pct", 0.0) or 0.0)))
    except Exception:
        band_pct = 0.0
    BAND_PX = int(round(FULL_H * band_pct / 100.0))
    if BAND_PX % 2: BAND_PX += 1
    BAND_PX = max(0, min(FULL_H - 64, BAND_PX))
    W = FULL_W; H = max(64, FULL_H - BAND_PX)
    if H % 2: H -= 1
    fps = max(1, int(fmt.get("fps") or 30))
    timeline = project.get("timeline") or {}
    tracks = timeline.get("tracks") or []
    assets = {a["id"]: a for a in project.get("assets") or []}
    video_clips: list[tuple[dict[str, Any], dict[str, Any]]] = []
    audio_clips: list[tuple[dict[str, Any], dict[str, Any]]] = []
    title_clips: list[dict[str, Any]] = []
    for tr in tracks:
        if tr.get("hidden") or (tr.get("type") == "audio" and tr.get("muted")):
            continue
        for clip in tr.get("clips") or []:
            if tr.get("type") == "title":
                title_clips.append(clip)
                continue
            asset = assets.get(clip.get("asset_id") or "")
            if not asset:
                continue
            if tr.get("type") == "video":
                clip["_track_id"] = tr.get("id")
                video_clips.append((clip, asset))
            elif tr.get("type") == "audio":
                clip["_track_id"] = tr.get("id"); clip["_track_type"] = "audio"
                audio_clips.append((clip, asset))
    end_times = [float(c.get("start") or 0) + float(c.get("duration") or 0)
                 for c, _ in video_clips + audio_clips] + [
                     float(c.get("start") or 0) + float(c.get("duration") or 0) for c in title_clips
                 ]
    duration = max(end_times) if end_times else float((project.get("plan") or {}).get("duration_sec") or 0)
    if duration <= 0.05:
        raise MediaError("The timeline is empty. Add a video, image, title or voice clip first.")
    duration = round(duration, 3)
    output = Path(out_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    title_dir = Path(tempfile.mkdtemp(prefix="kfw-vtitles-"))
    cmd = [exe, "-hide_banner", "-loglevel", "error", "-y"]
    input_count = 0
    clip_inputs: list[tuple[int, dict[str, Any], float]] = []
    video_audio_inputs: list[tuple[int, dict[str, Any], float]] = []
    audio_inputs: list[tuple[int, dict[str, Any], float]] = []
    title_inputs: list[tuple[int, dict[str, Any], Path]] = []
    caption_inputs: list[tuple[int, dict[str, Any], Path]] = []
    # Video/image inputs.
    for clip, asset in sorted(video_clips, key=lambda x: float(x[0].get("start") or 0)):
        ap = (base / str(asset.get("file") or "")).resolve()
        if base not in ap.parents and ap != base:
            raise MediaError("Asset path escaped the project folder.")
        if not ap.is_file():
            raise MediaError("Missing media: %s" % asset.get("name") or ap.name)
        clip["asset_kind"] = asset.get("kind")
        cmd += _ffmpeg_input_for_clip(clip, ap)
        clip_inputs.append((input_count, clip, float(clip.get("duration") or 0)))
        # A video clip's own audio bed (for example the natural sound or dialogue
        # produced by MiniMax H3) is part of the edit too; its per-clip volume is
        # honoured just like the dedicated Voice/Music/SFX tracks.
        if asset.get("has_audio") and asset.get("kind") != "image" and float(clip.get("volume") if clip.get("volume") is not None else 1.0) > 0:
            video_audio_inputs.append((input_count, clip, float(clip.get("duration") or 0)))
        input_count += 1
    # Title PNG inputs.
    for i, clip in enumerate(sorted(title_clips, key=lambda c: float(c.get("start") or 0))):
        style = clip.get("style") or {}
        png = title_dir / ("title_%02d.png" % i)
        render_title_png(str(clip.get("text") or clip.get("name") or ""), W, H, png,
                         position=str(style.get("position") or "center"),
                         size_ratio=float(style.get("size_ratio") or 0.085),
                         color=str(style.get("color") or "#ffffff"),
                         background=str(style.get("background") or "rgba(12,14,18,0.66)"),
                         font_weight=str(style.get("font_weight") or "bold"))
        dur = max(0.05, float(clip.get("duration") or 2))
        cmd += ["-loop", "1", "-t", "%.3f" % dur, "-i", str(png)]
        title_inputs.append((input_count, clip, png))
        input_count += 1
    # Project subtitle cues: render transparent Pillow PNGs and burn them above the picture/titles.
    sub = project.get("subtitles") if isinstance(project.get("subtitles"), dict) else {}
    want_burn = bool(sub.get("enabled") and sub.get("burn_in") and sub.get("cues")) if burn_subtitles is None else bool(burn_subtitles)
    if want_burn:
        import video_subtitles as vsub
        norm = vsub.get_subtitles(project)
        if norm.get("cues"):
            for i, cue in enumerate(norm["cues"]):
                png = title_dir / ("caption_%03d.png" % i)
                try:
                    made = vsub.render_overlay_png(cue, norm["style"], norm["language"], norm["original_language"], FULL_W, FULL_H, png, band_pct=band_pct)
                except Exception as exc:
                    raise MediaError("Could not render subtitle cue %s: %s" % (cue.get("id"), str(exc)[:300]))
                if not made:
                    continue
                clip = {"id": "caption-" + str(cue.get("id")), "start": float(cue["start"]), "duration": max(0.05, float(cue["end"]) - float(cue["start"]))}
                cmd += ["-loop", "1", "-t", "%.3f" % clip["duration"], "-i", str(png)]
                caption_inputs.append((input_count, clip, png))
                input_count += 1
        title_inputs += caption_inputs
    # Audio inputs.
    for clip, asset in sorted(audio_clips, key=lambda x: float(x[0].get("start") or 0)):
        ap = (base / str(asset.get("file") or "")).resolve()
        if base not in ap.parents and ap != base:
            raise MediaError("Asset path escaped the project folder.")
        if not ap.is_file():
            raise MediaError("Missing audio: %s" % (asset.get("name") or ap.name))
        start = float(clip.get("source_start") or 0)
        cmd += (["-ss", "%.3f" % start] if start > 0 else []) + ["-i", str(ap)]
        audio_inputs.append((input_count, clip, float(clip.get("duration") or 0)))
        input_count += 1
    # Video clips may carry their own audio stream; mix it with the separate
    # audio-track clips. Use the same input index (FFmpeg splits its a/v streams).
    audio_sources = audio_inputs + video_audio_inputs
    # Silent fallback audio input if needed.
    silent_index = None
    if not audio_sources:
        silent_index = input_count
        cmd += ["-f", "lavfi", "-t", "%.3f" % duration, "-i", "anullsrc=channel_layout=stereo:sample_rate=48000"]
        input_count += 1

    filters: list[str] = []
    # Base black canvas.
    filters.append("color=c=%s:s=%dx%d:r=%d:d=%.3f[base0]" % (("#" + re.sub(r"[^0-9a-fA-F]", "", str(layout.get("band_background") or "#000000"))[:6].ljust(6, "0")) if band_pct > 0 else "black", FULL_W, FULL_H, fps, duration))
    v_cur = "base0"
    overlay_count = 0
    for inp, clip, dur in clip_inputs:
        dur = max(0.02, min(dur, duration))
        start = max(0.0, float(clip.get("start") or 0))
        asset_kind = str(clip.get("asset_kind") or "video")
        speed = max(0.25, min(4.0, float(clip.get("speed") or 1.0))) if asset_kind != "image" else 1.0
        freeze = clip.get("freeze_at") if asset_kind == "video" else None
        base_chain: list[str] = []
        if freeze is not None:
            try: fz = max(0.0, float(freeze))
            except Exception: fz = 0.0
            base_chain += ["trim=start=%.3f:duration=0.05" % fz, "tpad=stop_mode=clone:stop_duration=%.3f" % max(0.1, dur + 0.1),
                           "trim=duration=%.3f" % dur, "setpts=PTS-STARTPTS", "fps=%d" % fps]
        else:
            src_take = dur * speed
            base_chain += ["trim=duration=%.3f" % max(0.02, src_take), "setpts=PTS-STARTPTS"]
            if speed != 1.0: base_chain += ["setpts=PTS/%.5f" % speed]
            base_chain += ["fps=%d" % fps]
        crop = clip.get("crop") or {}
        cx = min(1.0, max(0.0, float(crop.get("x") or 0.0))); cy = min(1.0, max(0.0, float(crop.get("y") or 0.0)))
        cw = min(1.0 - cx, max(0.01, float(crop.get("w") if crop.get("w") is not None else crop.get("width") or 1.0)))
        ch = min(1.0 - cy, max(0.01, float(crop.get("h") if crop.get("h") is not None else crop.get("height") or 1.0)))
        opacity = min(1.0, max(0.0, float(clip.get("opacity", 1.0) if clip.get("opacity") is not None else 1.0)))
        fit = str(clip.get("fit") or "cover"); pip_on = bool(clip.get("pip"))
        td = max(0.05, min(2.0, float(clip.get("transition_dur") or 0.3))); td = min(td, max(0.05, dur / 2.0))
        tin = str(clip.get("transition_in") or "none").lower(); tout = str(clip.get("transition_out") or "none").lower()
        fades: list[str] = []
        if tin == "fade": fades.append("fade=t=in:st=0:d=%.3f:alpha=1" % td)
        if tout == "fade": fades.append("fade=t=out:st=%.3f:d=%.3f:alpha=1" % (max(0.0, dur - td), td))
        def slide_expr():
            in_expr = "(W-w)*(1-(t-%.4f)/%.4f)" % (start, td); out_expr = "0-(w)*(t-%.4f)/%.4f" % (start + dur - td, td)
            if tin == "slide" and tout == "slide":
                return "if(lt(t,%.4f),%s,if(gt(t,%.4f),%s,0))" % (start + td, in_expr, start + dur - td, out_expr)
            if tin == "slide": return "if(lt(t,%.4f),%s,0)" % (start + td, in_expr)
            if tout == "slide": return "if(gt(t,%.4f),%s,0)" % (start + dur - td, out_expr)
            return "0"
        brightness = max(-1.0, min(1.0, float(clip.get("brightness") or 0.0)))
        contrast = max(0.2, min(2.5, float(clip.get("contrast") if clip.get("contrast") is not None else 1.0)))
        saturation = max(0.0, min(3.0, float(clip.get("saturation") if clip.get("saturation") is not None else 1.0)))
        color_chain = [] if (abs(brightness) < 0.0001 and abs(contrast - 1.0) < 0.0001 and abs(saturation - 1.0) < 0.0001) else ["eq=brightness=%.4f:contrast=%.4f:saturation=%.4f" % (brightness, contrast, saturation)]
        if pip_on and fit != "blur":
            # Picture-in-picture: keep the whole foreground picture at a chosen canvas position.
            pw = max(0.1, min(0.8, float(clip.get("pip_width_pct") or 32.0) / 100.0)); px = max(0.0, min(90.0, float(clip.get("pip_x_pct") if clip.get("pip_x_pct") is not None else 64.0))) / 100.0
            py = max(0.0, min(90.0, float(clip.get("pip_y_pct") if clip.get("pip_y_pct") is not None else 6.0))) / 100.0
            fs = int(max(2, round(W * pw / 2.0)) * 2)
            chain = base_chain + ["scale=%d:-2:flags=lanczos" % fs, "setsar=1"] + color_chain + ["format=rgba", "colorchannelmixer=aa=%.4f" % opacity] + fades + ["setpts=PTS-STARTPTS+%.4f/TB" % start]
            vl = "vc%d" % overlay_count
            filters.append("[%d:v]%s[%s]" % (inp, ",".join(chain), vl))
            vn = "v%d" % (overlay_count + 1)
            filters.append("[%s][%s]overlay=%d:%d:eof_action=pass:shortest=0:enable='between(t,%.4f,%.4f)'[%s]" %
                           (v_cur, vl, int(W * px), int(H * py), start, start + dur, vn))
            v_cur = vn; overlay_count += 1; continue
        if fit == "blur":
            # Cinematic framed fit: blurred cover backdrop + the full original picture on top.
            bg = "vbg%d" % overlay_count; fg = "vfg%d" % overlay_count
            filters.append("[%d:v]%s,split=2[%s][%s]" % (inp, ",".join(base_chain), bg, fg))
            filters.append("[%s]scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,gblur=sigma=32:steps=2,eq=brightness=-0.12:saturation=0.86[%so]" % (bg, W, H, W, H, bg))
            filters.append("[%s]scale=%d:%d:force_original_aspect_ratio=decrease[%so]" % (fg, W, H, fg))
            vl = "vc%d" % overlay_count
            filters.append("[%so][%so]overlay=(W-w)/2:(H-h)/2:shortest=1,format=rgba%s,colorchannelmixer=aa=%.4f%s,setpts=PTS-STARTPTS+%.4f/TB[%s]" %
                           (bg, fg, ("," + ",".join(color_chain)) if color_chain else "", opacity, ("," + ",".join(fades)) if fades else "", start, vl))
            vn = "v%d" % (overlay_count + 1)
            filters.append("[%s][%s]overlay='%s':0:eof_action=pass:shortest=0:enable='between(t,%.4f,%.4f)'[%s]" % (v_cur, vl, slide_expr(), start, start + dur, vn))
            v_cur = vn; overlay_count += 1; continue
        chain = list(base_chain)
        if cw < 0.999 or ch < 0.999 or cx > 0.001 or cy > 0.001:
            chain += ["crop=iw*%.5f:ih*%.5f:iw*%.5f:ih*%.5f" % (cw, ch, cx, cy)]
        if fit == "contain":
            chain += ["scale=%d:%d:force_original_aspect_ratio=decrease" % (W, H), "pad=%d:%d:(ow-iw)/2:(oh-ih)/2:color=black" % (W, H)]
        else:
            chain += ["scale=%d:%d:force_original_aspect_ratio=increase" % (W, H), "crop=%d:%d" % (W, H)]
        chain += color_chain
        zoom = max(1.0, min(4.0, float(clip.get("zoom") or 1.0))); pan_x = max(-1.0, min(1.0, float(clip.get("pan_x") or 0.0))); pan_y = max(-1.0, min(1.0, float(clip.get("pan_y") or 0.0)))
        if zoom > 1.001 or abs(pan_x) > 0.001 or abs(pan_y) > 0.001:
            zw = int(max(2, round(W * zoom / 2.0)) * 2); zh = int(max(2, round(H * zoom / 2.0)) * 2)
            chain += ["scale=%d:%d" % (zw, zh), "crop=%d:%d:(iw-ow)*%.4f:(ih-oh)*%.4f" % (W, H, max(0.0, min(1.0, 0.5 + pan_x * 0.5)), max(0.0, min(1.0, 0.5 + pan_y * 0.5)))]
        chain += ["setsar=1", "format=rgba", "colorchannelmixer=aa=%.4f" % opacity] + fades + ["setpts=PTS-STARTPTS+%.4f/TB" % start]
        vl = "vc%d" % overlay_count
        filters.append("[%d:v]%s[%s]" % (inp, ",".join(chain), vl))
        vn = "v%d" % (overlay_count + 1)
        filters.append("[%s][%s]overlay='%s':0:eof_action=pass:shortest=0:enable='between(t,%.4f,%.4f)'[%s]" %
                       (v_cur, vl, slide_expr(), start, start + dur, vn))
        v_cur = vn
        overlay_count += 1
    # Title overlays (full-canvas transparent PNG).
    for inp, clip, _png in title_inputs:
        start = max(0.0, float(clip.get("start") or 0))
        dur = max(0.05, float(clip.get("duration") or 2))
        tl = "tc%d" % overlay_count
        filters.append("[%d:v]trim=duration=%.3f,setpts=PTS-STARTPTS+%.4f/TB,format=rgba[%s]" %
                       (inp, dur, start, tl))
        vn = "v%d" % (overlay_count + 1)
        filters.append("[%s][%s]overlay=0:0:eof_action=pass:shortest=0:enable='between(t,%.4f,%.4f)'[%s]" %
                       (v_cur, tl, start, start + dur, vn))
        v_cur = vn
        overlay_count += 1
    filters.append("[%s]format=yuv420p,trim=duration=%.3f[vout]" % (v_cur, duration))
    # Audio: trim + delay + volume, then mix. Delivery renders add EBU R128 loudness normalisation.
    if target_lufs is not None:
        lufs = float(target_lufs)
    elif delivery:
        lufs = -14.0
    elif isinstance(project.get("mix"), dict) and project["mix"].get("normalize_loudness"):
        lufs = float(project["mix"].get("target_lufs") or -14.0)
    else:
        lufs = None
    mix_tail = ",alimiter=limit=0.97"
    if lufs is not None:
        mix_tail += ",loudnorm=I=%.1f:TP=-1.0:LRA=11" % lufs
    mix_cfg = project.get("mix") if isinstance(project.get("mix"), dict) else {}
    voice_spans = []
    for tr in tracks:
        if tr.get("type") == "audio" and tr.get("id") == "voice" and not tr.get("muted") and not tr.get("hidden"):
            for c in tr.get("clips") or []:
                if not c.get("muted"):
                    voice_spans.append((float(c.get("start") or 0), float(c.get("start") or 0) + float(c.get("duration") or 0)))
    if audio_sources:
        labels = []
        for i, (inp, clip, dur) in enumerate(audio_sources):
            raw_dur = max(0.02, min(float(dur or 0) or duration, duration)); start = max(0.0, float(clip.get("start") or 0))
            if clip.get("muted"):
                continue
            vol = max(0.0, float(clip.get("volume") if clip.get("volume") is not None else 1.0))
            if clip.get("_track_type") != "audio" and clip.get("asset_kind") == "video" and vol <= 0:
                continue
            speed = max(0.25, min(4.0, float(clip.get("speed") or 1.0))); pitch = max(-12.0, min(12.0, float(clip.get("pitch") or 0.0)))
            fade_in = max(0.0, min(raw_dur, float(clip.get("fade_in") or 0.0))); fade_out = max(0.0, min(raw_dur, float(clip.get("fade_out") or 0.0)))
            delay = int(round(start * 1000)); al = "a%d" % len(labels)
            chain = ["atrim=duration=%.3f" % max(0.02, raw_dur * speed), "asetpts=PTS-STARTPTS"]
            if speed != 1.0:
                # atempo preserves pitch for speed changes; pitch semitones are applied separately below.
                chain += ["atempo=%.5f" % speed]
            chain += ["aformat=sample_rates=48000:channel_layouts=stereo"]
            if abs(pitch) > 0.001:
                factor = 2.0 ** (pitch / 12.0)
                chain += ["asetrate=%d" % int(round(48000 * factor)), "aresample=48000", "atempo=%.5f" % (1.0 / factor)]
            chain += ["apad", "atrim=duration=%.3f" % raw_dur, "asetpts=PTS-STARTPTS"]
            if fade_in > 0.001: chain += ["afade=t=in:st=0:d=%.3f" % fade_in]
            if fade_out > 0.001: chain += ["afade=t=out:st=%.3f:d=%.3f" % (max(0.0, raw_dur - fade_out), fade_out)]
            is_music = (clip.get("_track_id") == "music" or clip.get("role") == "music" or clip.get("asset_kind") == "music")
            auto_duck = bool(clip.get("duck_under_voice") or (mix_cfg.get("auto_duck") and is_music))
            if auto_duck and voice_spans and vol > 0.0:
                # Lower music under narration; expression is evaluated per frame (local pre-delay time).
                spans = [(max(0.0, a - start), b - start) for a, b in voice_spans if b > start and a < start + raw_dur]
                expr = "1"
                for va, vb in reversed(spans):
                    expr = "if(between(t,%.4f,%.4f),%.4f,%s)" % (va, vb, min(0.35, max(0.05, float(mix_cfg.get("duck_gain") or 0.2))), expr)
                chain += ["volume='%s':eval=frame" % expr]
            chain += ["volume=%.4f" % vol, "adelay=%d|%d" % (delay, delay)]
            filters.append("[%d:a]%s[%s]" % (inp, ",".join(chain), al)); labels.append("[%s]" % al)
        if not labels:
            filters.append("[%d:a]anull[aout]" % silent_index)
        elif len(labels) == 1:
            filters.append("%samix=inputs=1:normalize=0%s[aout]" % (labels[0], mix_tail))
        else:
            filters.append("%samix=inputs=%d:normalize=0:dropout_transition=0%s[aout]" % ("".join(labels), len(labels), mix_tail))
    else:
        filters.append("[%d:a]anull[aout]" % silent_index)
    filter_file = title_dir / "filter_complex.txt"
    filter_file.write_text(";\n".join(filters), encoding="utf-8")
    # FFmpeg 9 replaced -filter_complex_script with the generic “load option value from file” syntax.
    use_preset = preset or ("medium" if delivery else "veryfast")
    use_crf = crf if crf is not None else (18 if delivery else 20)
    use_audio_br = audio_bitrate or ("192k" if delivery else "192k")
    cmd += ["-/filter_complex", str(filter_file), "-map", "[vout]", "-map", "[aout]",
            "-t", "%.3f" % duration, "-r", str(fps),
            "-c:v", "libx264", "-preset", use_preset, "-crf", str(use_crf), "-pix_fmt", "yuv420p"]
    if delivery:
        cmd += ["-profile:v", "high", "-level", "4.1", "-maxrate", "12M", "-bufsize", "24M", "-g", str(fps * 2)]
    cmd += ["-c:a", "aac", "-b:a", use_audio_br, "-ar", "48000", "-ac", "2",
            "-movflags", "+faststart", str(output)]
    started = time.perf_counter()
    try:
        proc = _run(cmd, timeout=900)
    finally:
        # keep temp dir cleanup bounded; frame extraction no longer needs it.
        pass
    if proc.returncode != 0 or not output.is_file() or output.stat().st_size == 0:
        detail = (proc.stderr or proc.stdout or "FFmpeg failed")[-1500:]
        shutil.rmtree(title_dir, ignore_errors=True)
        raise MediaError("Could not render the video: " + detail)
    shutil.rmtree(title_dir, ignore_errors=True)
    info = probe_media(output)
    info.update({"render_seconds": round(time.perf_counter() - started, 2), "filters": filters})
    return info
