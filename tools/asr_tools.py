"""Agent audio transcription helpers: ffmpeg normalization, 110-second slicing, ASR calls."""
from __future__ import annotations

import io
import math
import tempfile
import wave
from pathlib import Path

import asr_api
import usage_costs
from tools import file_tools, media_tools
from tools.tool_result import ToolResult

MAX_SECONDS = 1800          # one tool call is capped at 30 minutes of audio
SEGMENT_SECONDS = 110       # below the 120-second API limit
SAMPLE_RATE = 16000


def _fmt_ts(seconds):
    seconds = max(0, int(seconds))
    return "%02d:%02d" % (seconds // 60, seconds % 60)


def _wav_bytes(frames, rate=SAMPLE_RATE):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(frames)
    return buf.getvalue()


def _read_wav(data):
    try:
        with wave.open(io.BytesIO(data), "rb") as w:
            rate = w.getframerate()
            frames = w.readframes(w.getnframes())
            return rate, frames
    except (wave.Error, EOFError) as e:
        raise asr_api.AsrApiError(400, "Invalid WAV audio: %s" % e)


def _direct_fallback(path, data, max_seconds):
    """Use a short WAV/Ogg directly when ffmpeg is unavailable."""
    meta = asr_api.validate_audio(data, path.name)
    if meta["duration_ms"] and meta["duration_ms"] > max_seconds * 1000:
        raise asr_api.AsrApiError(
            400, "ffmpeg is not available to split audio longer than %d seconds" % max_seconds)
    result = asr_api.transcribe_bytes(data, path.name)
    duration_ms = int(result.get("duration_ms") or meta.get("duration_ms") or 0)
    return {
        "text": result["text"],
        "plain_text": result["text"],
        "segments": [{"start": 0.0, "end": duration_ms / 1000.0,
                      "text": result["text"], "duration_ms": duration_ms}],
        "duration_seconds": duration_ms / 1000.0,
        "billed_seconds": asr_api.billed_seconds(duration_ms),
        "cost_usd": asr_api.estimate_cost_usd(duration_ms),
        "promo_cost_usd": asr_api.estimate_cost_usd(duration_ms, promo=True),
        "source": str(path.name),
    }


def transcribe_path(path, *, start_seconds=0.0, end_seconds=None, timestamps=True,
                    max_seconds=MAX_SECONDS):
    """Convert/slice any ffmpeg-readable audio (or video) and transcribe it.

    Returns a dict with timestamped `text`, `plain_text`, segments, duration and cost.
    Raises asr_api.AsrApiError with a user-facing message on failure.
    """
    path = Path(path)
    data = path.read_bytes()
    if not data:
        raise asr_api.AsrApiError(400, "Audio file is empty")
    try:
        start = max(0.0, float(start_seconds or 0))
    except (TypeError, ValueError):
        raise asr_api.AsrApiError(400, "start_seconds must be a number")
    try:
        end = float(end_seconds) if end_seconds not in (None, "") else None
    except (TypeError, ValueError):
        raise asr_api.AsrApiError(400, "end_seconds must be a number")
    try:
        exe = media_tools._ffmpeg()
    except ValueError:
        return _direct_fallback(path, data, max_seconds)

    with tempfile.TemporaryDirectory(prefix="dsh-asr-") as td:
        wav_path = Path(td) / "normalized.wav"
        code, log = media_tools._run([
            exe, "-y", "-hide_banner", "-loglevel", "error", "-i", str(path),
            "-vn", "-ac", "1", "-ar", str(SAMPLE_RATE), "-sample_fmt", "s16",
            "-f", "wav", str(wav_path),
        ], timeout=900)
        if code != 0 or not wav_path.exists() or wav_path.stat().st_size <= 44:
            tail = "\n".join((log or "").strip().splitlines()[-8:])
            raise asr_api.AsrApiError(400, "Could not decode this audio file:\n" + tail[:1200])
        data = wav_path.read_bytes()

    rate, frames = _read_wav(data)
    total = len(frames) / float(2 * rate) if rate else 0.0
    if end is None or end > total:
        end = total
    if end <= start + 0.05:
        raise asr_api.AsrApiError(400, "The selected audio range is empty")
    selected = end - start
    if selected > max_seconds:
        raise asr_api.AsrApiError(
            400, "Audio is %.1f minutes; one transcription call is capped at %d minutes"
                 % (selected / 60.0, max_seconds // 60))
    start_frame = int(round(start * rate))
    end_frame = min(len(frames) // 2, int(round(end * rate)))
    segment_frames = SEGMENT_SECONDS * rate
    segments = []
    pos = start_frame
    while pos < end_frame:
        stop = min(end_frame, pos + segment_frames)
        chunk = frames[pos * 2:stop * 2]
        seg_start = pos / float(rate)
        seg_end = stop / float(rate)
        result = asr_api.transcribe_bytes(_wav_bytes(chunk, rate),
                                          "segment-%02d.wav" % (len(segments) + 1))
        duration_ms = int(result.get("duration_ms") or (seg_end - seg_start) * 1000)
        segments.append({
            "start": round(seg_start, 3),
            "end": round(seg_end, 3),
            "text": result["text"],
            "duration_ms": duration_ms,
        })
        pos = stop

    if not segments:
        raise asr_api.AsrApiError(400, "No audio was found in the selected range")
    plain = " ".join(s["text"] for s in segments)
    if timestamps and len(segments) > 1:
        text = "\n\n".join("[%s–%s] %s" % (_fmt_ts(s["start"]), _fmt_ts(s["end"]), s["text"])
                           for s in segments)
    else:
        text = plain
    billed = sum(asr_api.billed_seconds(s["duration_ms"]) for s in segments)
    total_ms = int(round((end_frame - start_frame) * 1000.0 / (rate or 1)))
    return {
        "text": text,
        "plain_text": plain,
        "segments": segments,
        "duration_seconds": round((end_frame - start_frame) / float(rate or 1), 2),
        "billed_seconds": billed,
        "cost_usd": asr_api.estimate_cost_usd(total_ms),
        "promo_cost_usd": asr_api.estimate_cost_usd(total_ms, promo=True),
        "source": str(path.name),
    }


def tool_speech_to_text(root, args):
    """Agent tool: transcribe an audio/video file from the working folder."""
    args = args or {}
    rel = str(args.get("path") or "").strip()
    if not rel:
        raise ValueError("path is required")
    path = file_tools._safe_resolve(root, rel)
    if not path.is_file():
        raise ValueError("Audio file not found: " + rel)
    result = transcribe_path(
        path,
        start_seconds=args.get("start_seconds") or 0,
        end_seconds=args.get("end_seconds"),
        timestamps=args.get("timestamps", True),
    )
    header = ("Transcript of %s (%.1f s audio, %d billed seconds, about $%.4f at list price):"
              % (rel, result["duration_seconds"], result["billed_seconds"],
                 result["cost_usd"]))
    return ToolResult(header + "\n\n" + result["text"],
                      usage=[usage_costs.asr_record(result["billed_seconds"])])
