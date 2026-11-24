"""DeepSeek Text-to-Speech client.

Implements the documented full-text endpoint (`POST /v1/tools/tts`), including the
10,000 billed-character cap, 64 KiB request-body cap, WAV merging for long text, and
user-facing error mapping. Network-free so it can be unit-tested with mocks.
"""
from __future__ import annotations

import io
import json
import re
import urllib.error
import urllib.request
import wave

VOICES = ("stella", "tide")
FORMATS = ("wav", "pcm")
MAX_BILLED_CHARS = 10000
MAX_BODY_BYTES = 64 * 1024
DEFAULT_VOICE = "stella"

# Billing: USD per 10,000 billed characters (list / limited-time 50% off).
_PRICE_LIST = 0.45
_PRICE_PROMO = 0.225

_CJK_RANGES = (
    (0x3400, 0x4DBF),
    (0x4E00, 0x9FFF),
    (0xF900, 0xFAFF),
    (0x20000, 0x2FA1F),
)


class TtsApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = int(status or 400)
        self.message = message


def _is_cjk(ch):
    code = ord(ch)
    for lo, hi in _CJK_RANGES:
        if lo <= code <= hi:
            return True
    return False


def billed_chars(text):
    """Chinese characters count as 2, everything else as 1 (per the TTS guide)."""
    total = 0
    for ch in str(text or ""):
        total += 2 if _is_cjk(ch) else 1
    return total


def estimate_cost_usd(billed, promo=False):
    rate = _PRICE_PROMO if promo else _PRICE_LIST
    return (max(0, int(billed)) / 10000.0) * rate


def _fits(text, max_billed, max_bytes):
    return billed_chars(text) <= max_billed and len(text.encode("utf-8")) <= max_bytes


def split_for_tts(text, max_billed=9000, max_bytes=60000):
    """Split at sentence boundaries while staying inside the billed/body limits."""
    text = str(text or "").strip()
    if not text:
        return []
    pieces = re.split(r"(?<=[。！？!?；;.\n])", text)
    chunks = []
    current = ""
    for piece in pieces:
        if not piece:
            continue
        candidate = current + piece
        if _fits(candidate, max_billed, max_bytes):
            current = candidate
            continue
        if current:
            chunks.append(current)
            current = ""
        if _fits(piece, max_billed, max_bytes):
            current = piece
            continue
        buf = ""
        for ch in piece:
            if _fits(buf + ch, max_billed, max_bytes):
                buf += ch
            else:
                if buf:
                    chunks.append(buf)
                buf = ch
        current = buf
    if current:
        chunks.append(current)
    return chunks


def _credentials(api_key=None, base_url=None):
    key = (api_key or "").strip()
    base = (base_url or "").strip()
    if not key or not base:
        try:
            import config
        except Exception:  # pragma: no cover
            config = None
        if config is not None:
            cfg = config.BACKENDS.get("deepseek") or {}
            key = key or (cfg.get("api_key") or "").strip() or getattr(config, "DEEPSEEK_API_KEY", "").strip()
            base = base or (cfg.get("base_url") or getattr(config, "DEEPSEEK_BASE_URL", "")).strip()
    if not key:
        raise TtsApiError(400, "DeepSeek API key is not set")
    return key, (base or "https://api.deepseek.com").rstrip("/")


def _error_message(raw):
    text = (raw or "").strip()
    try:
        obj = json.loads(text)
    except Exception:
        return text[:500] or "Speech synthesis failed"
    err = obj.get("error") if isinstance(obj, dict) else None
    if isinstance(err, dict) and err.get("message"):
        return str(err["message"])
    if isinstance(err, str):
        return err
    if isinstance(obj, dict) and obj.get("message"):
        return str(obj["message"])
    return text[:500] or "Speech synthesis failed"


def synthesize_chunk(text, voice_id="stella", fmt="wav", filter_markdown=True, *,
                     api_key=None, base_url=None, timeout=300):
    """Synthesize one chunk and return raw audio bytes in the requested format."""
    if voice_id not in VOICES:
        raise TtsApiError(400, "Unsupported voice: %s" % voice_id)
    if fmt not in FORMATS:
        raise TtsApiError(400, "Unsupported format: %s" % fmt)
    if not str(text or "").strip():
        raise TtsApiError(400, "Text is empty")
    payload = json.dumps({
        "text": text,
        "voice_id": voice_id,
        "format": fmt,
        "filter_markdown": bool(filter_markdown),
    }, ensure_ascii=False).encode("utf-8")
    if len(payload) > MAX_BODY_BYTES:
        raise TtsApiError(400, "TTS request body exceeds 64 KiB")
    key, base = _credentials(api_key, base_url)
    req = urllib.request.Request(
        base + "/v1/tools/tts",
        data=payload,
        headers={
            "Authorization": "Bearer " + key,
            "Content-Type": "application/json",
            "Accept": "audio/wav" if fmt == "wav" else "audio/pcm",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read()
            if not data:
                raise TtsApiError(502, "The TTS service returned no audio")
            return data
    except urllib.error.HTTPError as e:
        try:
            raw = e.read().decode("utf-8", "replace")
        except Exception:
            raw = ""
        raise TtsApiError(e.code, _error_message(raw))
    except urllib.error.URLError as e:
        raise TtsApiError(502, "Cannot reach the TTS service: %s" % (e.reason or e))


def merge_wav(chunks):
    """Concatenate WAV byte chunks into one WAV; returns (bytes, duration_seconds)."""
    if not chunks:
        raise TtsApiError(502, "No audio chunks to merge")
    out = io.BytesIO()
    params = None
    frames = 0
    for chunk in chunks:
        try:
            with wave.open(io.BytesIO(chunk), "rb") as w:
                if params is None:
                    params = w.getparams()
                    writer = wave.open(out, "wb")
                    writer.setnchannels(params.nchannels)
                    writer.setsampwidth(params.sampwidth)
                    writer.setframerate(params.framerate)
                elif (w.getnchannels(), w.getsampwidth(), w.getframerate()) != (
                        params.nchannels, params.sampwidth, params.framerate):
                    raise TtsApiError(502, "Audio chunks have mismatched formats")
                data = w.readframes(w.getnframes())
                writer.writeframes(data)
                frames += w.getnframes()
        except wave.Error as e:
            raise TtsApiError(502, "Invalid WAV audio from TTS: %s" % e)
    writer.close()
    duration = frames / float(params.framerate) if params and params.framerate else 0.0
    return out.getvalue(), duration


def synthesize(text, voice_id=DEFAULT_VOICE, fmt="wav", filter_markdown=True, *,
               api_key=None, base_url=None, timeout=300):
    """Synthesize text (up to 10,000 billed characters) into one audio byte string.

    Returns {"audio": bytes, "mime": str, "billed": int, "chunks": int,
             "duration": float, "voice_id": str, "format": str}.
    """
    text = str(text or "").strip()
    if not text:
        raise TtsApiError(400, "Text is empty")
    billed = billed_chars(text)
    if billed > MAX_BILLED_CHARS:
        raise TtsApiError(400, "Text is too long for one TTS request (%d billed characters, max %d)"
                          % (billed, MAX_BILLED_CHARS))
    chunks = split_for_tts(text) or [text]
    audio_chunks = [
        synthesize_chunk(chunk, voice_id=voice_id, fmt=fmt, filter_markdown=filter_markdown,
                         api_key=api_key, base_url=base_url, timeout=timeout)
        for chunk in chunks
    ]
    duration = 0.0
    if fmt == "wav":
        audio, duration = merge_wav(audio_chunks)
        mime = "audio/wav"
    else:
        audio = b"".join(audio_chunks)
        mime = "audio/pcm"  # 16-bit signed mono @ 24 kHz
        duration = len(audio) / float(24000 * 2)
    return {
        "audio": audio,
        "mime": mime,
        "billed": billed,
        "chunks": len(chunks),
        "duration": round(duration, 3),
        "voice_id": voice_id,
        "format": fmt,
    }
