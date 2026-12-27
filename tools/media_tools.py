"""Agent media tools: DeepSeek TTS narration and ffmpeg video composition."""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import time
import uuid
import wave
from pathlib import Path

import tts_api
import usage_costs
from tools import file_tools
from tools.tool_result import ToolResult


def _resolve(root, rel):
    return file_tools._safe_resolve(root, (rel or "").strip())


def _rel(root, path):
    try:
        return str(Path(path).resolve().relative_to(Path(root).resolve())).replace("\\", "/")
    except Exception:
        return str(path)


def _ffmpeg():
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and Path(exe).exists():
            return exe
    except Exception:
        pass
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    raise ValueError(
        "ffmpeg is not available. Install it (or `pip install imageio-ffmpeg`) to compose media.")


def _run(cmd, timeout=900):
    kwargs = {}
    if os.name == "nt" and hasattr(subprocess, "CREATE_NO_WINDOW"):
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=timeout, **kwargs)
    return p.returncode, (p.stderr or "") + (p.stdout or "")


def _wav_duration(path):
    try:
        with wave.open(str(path), "rb") as w:
            rate = w.getframerate() or 24000
            return w.getnframes() / float(rate)
    except Exception:
        return 0.0


def _media_duration(path):
    if str(path).lower().endswith(".wav"):
        dur = _wav_duration(path)
        if dur:
            return dur
    exe = _ffmpeg()
    _, log = _run([exe, "-hide_banner", "-i", str(path)], timeout=60)
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", log)
    if not m:
        return 0.0
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def _even(value, default):
    try:
        n = int(value)
    except (TypeError, ValueError):
        return default
    if n < 16:
        return default
    return n - (n % 2)


def _write_speech(text, voice_id, target, fmt="wav"):
    target = Path(target)
    result = tts_api.synthesize(text, voice_id=voice_id, fmt="wav", filter_markdown=True)
    target.parent.mkdir(parents=True, exist_ok=True)
    wav_target = target if target.suffix.lower() == ".wav" else target.with_suffix(".wav")
    wav_target.write_bytes(result["audio"])
    if fmt == "mp3":
        exe = _ffmpeg()
        mp3 = target.with_suffix(".mp3")
        code, _log = _run([exe, "-y", "-i", str(wav_target), "-codec:a", "libmp3lame", "-q:a", "2", str(mp3)])
        if code == 0 and mp3.exists():
            if wav_target != target and wav_target.exists():
                try:
                    wav_target.unlink()
                except OSError:
                    pass
            return mp3, result
        # Keep the WAV when the MP3 conversion fails.
        return wav_target, result
    return wav_target, result


def tool_text_to_speech(root, args):
    """Generate narration audio and write it under the working folder."""
    root = Path(root)
    text = str((args or {}).get("text") or "").strip()
    if not text:
        raise ValueError("text is required")
    voice = str((args or {}).get("voice_id") or tts_api.DEFAULT_VOICE).strip()
    if voice not in tts_api.VOICES:
        raise ValueError("voice_id must be one of: " + ", ".join(tts_api.VOICES))
    fmt = str((args or {}).get("format") or "wav").strip().lower()
    if fmt not in ("wav", "mp3"):
        raise ValueError("format must be wav or mp3")
    billed = tts_api.billed_chars(text)
    if billed > tts_api.MAX_BILLED_CHARS:
        raise ValueError("text is too long (%d billed characters, max %d)"
                         % (billed, tts_api.MAX_BILLED_CHARS))
    out_arg = str((args or {}).get("output") or "").strip()
    if out_arg:
        target = _resolve(root, out_arg)
        if target.suffix.lower() not in (".wav", ".mp3"):
            target = target.with_suffix(".wav")
    else:
        # Unique suffix: concurrent KFW sessions may call TTS in the same second.
        target = root / "media" / (
            "speech-%s-%s.%s" % (time.strftime("%Y%m%d-%H%M%S"), uuid.uuid4().hex[:8], "mp3" if fmt == "mp3" else "wav"))
    target.parent.mkdir(parents=True, exist_ok=True)
    path, result = _write_speech(text, voice, target, fmt=fmt)
    rel = _rel(root, path)
    artifact = {
        "kind": "audio",
        "path": str(path.resolve()),
        "rel": rel,
        "name": path.name,
        "title": "Generated narration",
        "duration": result["duration"],
        "voice_id": voice,
    }
    text_out = (
        "Generated speech (%d billed characters, %.1f s, voice: %s): %s"
        % (result["billed"], result["duration"], voice, rel)
    )
    return ToolResult(text_out, artifact, usage=[usage_costs.tts_record(result["billed"])])


def _audio_filter(audio_idx, music_idx, music_volume):
    if audio_idx is not None and music_idx is not None:
        return ("[%d:a]volume=1.0[na];[%d:a]volume=%.3f[ma];"
                "[na][ma]amix=inputs=2:duration=first:dropout_transition=2[aout]"
                % (audio_idx, music_idx, music_volume))
    if audio_idx is not None:
        return "[%d:a]anull[aout]" % audio_idx
    return "[%d:a]volume=%.3f[aout]" % (music_idx, music_volume)


def tool_compose_media(root, args):
    """Compose an MP4 from images or a video plus narration and optional music."""
    root = Path(root)
    args = args or {}
    images = args.get("images") or []
    if isinstance(images, str):
        images = [images]
    if not isinstance(images, list):
        raise ValueError("images must be a list of workspace paths")
    video_arg = str(args.get("video") or "").strip()
    narration = str(args.get("narration") or "").strip()
    audio_arg = str(args.get("audio") or "").strip()
    music_arg = str(args.get("music") or "").strip()
    if not images and not video_arg:
        raise ValueError("provide images (storyboard) or a video to compose")
    if not narration and not audio_arg and not music_arg:
        raise ValueError("provide narration, an audio file, or background music")
    voice = str(args.get("voice_id") or tts_api.DEFAULT_VOICE).strip()
    if voice not in tts_api.VOICES:
        raise ValueError("voice_id must be one of: " + ", ".join(tts_api.VOICES))
    width = _even(args.get("width"), 1280)
    height = _even(args.get("height"), 720)
    fps = _even(args.get("fps"), 30)
    try:
        music_volume = max(0.0, min(1.0, float(args.get("music_volume", 0.22))))
    except (TypeError, ValueError):
        music_volume = 0.22
    output = str(args.get("output") or "").strip()
    if output:
        out_path = _resolve(root, output)
    else:
        out_path = root / "media" / ("video-%s-%s.mp4" % (time.strftime("%Y%m%d-%H%M%S"), uuid.uuid4().hex[:8]))
    if out_path.suffix.lower() != ".mp4":
        out_path = out_path.with_suffix(".mp4")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    exe = _ffmpeg()
    temp_files = []
    audio_path = None
    narration_info = None
    try:
        if narration and not audio_arg:
            fd, tmp = tempfile.mkstemp(prefix="dsh-tts-", suffix=".wav")
            os.close(fd)
            temp_files.append(tmp)
            audio_path, narration_info = _write_speech(narration, voice, Path(tmp), fmt="wav")
        elif audio_arg:
            audio_path = _resolve(root, audio_arg)
            if not audio_path.is_file():
                raise ValueError("audio file not found: " + audio_arg)
        music_path = None
        if music_arg:
            music_path = _resolve(root, music_arg)
            if not music_path.is_file():
                raise ValueError("music file not found: " + music_arg)

        cmd = [exe, "-y", "-hide_banner"]
        if images:
            resolved = []
            for item in images[:40]:
                p = _resolve(root, str(item))
                if not p.is_file():
                    raise ValueError("image not found: " + str(item))
                resolved.append(p)
            audio_dur = _media_duration(audio_path) if audio_path else (
                _media_duration(music_path) if music_path else 0.0)
            try:
                per = float(args.get("seconds_per_image") or 0)
            except (TypeError, ValueError):
                per = 0.0
            if per <= 0:
                per = max(1.2, (audio_dur / len(resolved))) if audio_dur else 4.0
            if audio_dur and per * len(resolved) < audio_dur:
                # Never cut the narration just because a short per-image time was requested.
                per = audio_dur / len(resolved)
            per = round(per, 3)
            for p in resolved:
                cmd += ["-loop", "1", "-t", "%.3f" % per, "-i", str(p)]
            audio_idx = len(resolved) if audio_path else None
            if audio_path:
                cmd += ["-i", str(audio_path)]
            music_idx = None
            if music_path:
                music_idx = len(resolved) + (1 if audio_path else 0)
                cmd += ["-i", str(music_path)]
            filters = []
            for i in range(len(resolved)):
                filters.append(
                    "[%d:v]scale=%d:%d:force_original_aspect_ratio=decrease,"
                    "pad=%d:%d:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=%d[v%d]"
                    % (i, width, height, width, height, fps, i))
            concat_inputs = "".join("[v%d]" % i for i in range(len(resolved)))
            filters.append("%sconcat=n=%d:v=1:a=0[v]" % (concat_inputs, len(resolved)))
            if audio_idx is not None or music_idx is not None:
                filters.append(_audio_filter(audio_idx, music_idx, music_volume))
            cmd += ["-filter_complex", ";".join(filters), "-map", "[v]"]
            if audio_idx is not None or music_idx is not None:
                cmd += ["-map", "[aout]"]
            if audio_path or music_path:
                cmd += ["-shortest"]
        else:
            video_path = _resolve(root, video_arg)
            if not video_path.is_file():
                raise ValueError("video not found: " + video_arg)
            cmd += ["-i", str(video_path)]
            audio_idx = None
            if audio_path:
                audio_idx = 1
                cmd += ["-i", str(audio_path)]
            music_idx = None
            if music_path:
                music_idx = 1 + (1 if audio_path else 0)
                cmd += ["-i", str(music_path)]
            filters = ["[0:v]scale=%d:%d:force_original_aspect_ratio=decrease,"
                       "pad=%d:%d:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=%d[v]"
                       % (width, height, width, height, fps)]
            if audio_idx is not None or music_idx is not None:
                filters.append(_audio_filter(audio_idx, music_idx, music_volume))
            cmd += ["-filter_complex", ";".join(filters), "-map", "[v]"]
            if audio_idx is not None or music_idx is not None:
                cmd += ["-map", "[aout]"]
            else:
                cmd += ["-map", "0:a?"]
            if audio_idx is not None or music_idx is not None:
                cmd += ["-shortest"]

        cmd += [
            "-c:v", "libx264", "-preset", "medium", "-crf", "20",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart", str(out_path),
        ]
        code, log = _run(cmd, timeout=900)
        if code != 0 or not out_path.exists() or out_path.stat().st_size == 0:
            tail = "\n".join((log or "").strip().splitlines()[-12:])
            raise ValueError("ffmpeg failed to compose the video:\n" + tail[:1800])
    finally:
        for tmp in temp_files:
            try:
                os.unlink(tmp)
            except OSError:
                pass

    duration = _media_duration(out_path)
    rel = _rel(root, out_path)
    artifact = {
        "kind": "video",
        "path": str(out_path.resolve()),
        "rel": rel,
        "name": out_path.name,
        "title": "Generated video",
        "duration": round(duration, 2),
    }
    detail = "Composed video: %s (%.1f s, %dx%d)" % (rel, duration, width, height)
    if narration_info:
        detail += ", narration %.1f s with voice %s" % (narration_info["duration"], voice)
    elif audio_path:
        detail += ", audio: " + _rel(root, audio_path)
    if music_arg:
        detail += ", music: " + music_arg
    usages = [usage_costs.tts_record(narration_info["billed"])] if narration_info else []
    return ToolResult(detail, artifact, usage=usages)
