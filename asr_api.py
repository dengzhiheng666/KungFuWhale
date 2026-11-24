"""DeepSeek Speech-to-Text client.

Implements the documented `POST /v1/tools/asr` endpoint: one 16-bit PCM WAV or Ogg Opus
file per request, at most 8 MiB / 120 seconds, language detected automatically. Network-free
so the proxy and agent tool can be unit-tested with mocks.
"""
from __future__ import annotations

import io
import json
import math
import time
import urllib.error
import urllib.request
import uuid
import wave

MAX_BYTES = 8 * 1024 * 1024
MAX_DURATION_MS = 120000
ALLOWED_RATES = (8000, 16000, 22050, 24000, 32000, 44100, 48000)
_PRICE_PER_HOUR = 0.116
_PRICE_PER_HOUR_PROMO = 0.058


class AsrApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = int(status or 400)
        self.message = message


def billed_seconds(duration_ms):
    """ASR bills by whole seconds; any fraction counts as one second."""
    ms = max(0, int(duration_ms or 0))
    return int(math.ceil(ms / 1000.0))


def estimate_cost_usd(duration_ms, promo=False):
    rate = _PRICE_PER_HOUR_PROMO if promo else _PRICE_PER_HOUR
    return (billed_seconds(duration_ms) / 3600.0) * rate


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
        raise AsrApiError(400, "DeepSeek API key is not set")
    return key, (base or "https://api.deepseek.com").rstrip("/")


def validate_audio(data, filename="audio.wav"):
    """Validate one ASR upload and return metadata.

    WAV duration/channels/rate are checked precisely. Ogg Opus duration is verified by the
    caller (the service converts and slices audio before uploading).
    """
    data = bytes(data or b"")
    if not data:
        raise AsrApiError(400, "Audio file is empty")
    if len(data) > MAX_BYTES:
        raise AsrApiError(413, "Audio file is larger than 8 MiB")
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        try:
            with wave.open(io.BytesIO(data), "rb") as w:
                channels = w.getnchannels()
                width = w.getsampwidth()
                rate = w.getframerate()
                frames = w.getnframes()
                duration_ms = int(round(frames * 1000.0 / (rate or 1)))
        except (wave.Error, EOFError) as e:
            raise AsrApiError(400, "Invalid WAV audio: %s" % e)
        if width != 2:
            raise AsrApiError(400, "WAV audio must be 16-bit PCM")
        if channels not in (1, 2):
            raise AsrApiError(400, "WAV audio must be mono or stereo")
        if rate not in ALLOWED_RATES:
            raise AsrApiError(400, "WAV sample rate %d Hz is not supported" % rate)
        if duration_ms > MAX_DURATION_MS + 500:
            raise AsrApiError(400, "Audio is longer than 120 seconds")
        return {"format": "wav", "duration_ms": duration_ms, "sample_rate": rate,
                "channels": channels}
    if data[:4] == b"OggS":
        return {"format": "ogg", "duration_ms": None, "sample_rate": None, "channels": None}
    raise AsrApiError(400, "Audio must be 16-bit PCM WAV or Ogg Opus")


def _multipart(data, filename, content_type):
    boundary = "----dsh-asr-" + uuid.uuid4().hex
    safe = str(filename or "audio.wav").replace('"', "_").replace("\r", "").replace("\n", "")
    body = b"".join([
        ("--%s\r\n" % boundary).encode("utf-8"),
        ('Content-Disposition: form-data; name="file"; filename="%s"\r\n' % safe).encode("utf-8"),
        ("Content-Type: %s\r\n\r\n" % content_type).encode("utf-8"),
        data,
        b"\r\n",
        ("--%s--\r\n" % boundary).encode("utf-8"),
    ])
    return body, "multipart/form-data; boundary=" + boundary


def _error_message(raw):
    text = (raw or "").strip()
    try:
        obj = json.loads(text)
    except Exception:
        return text[:500] or "Speech recognition failed"
    err = obj.get("error") if isinstance(obj, dict) else None
    if isinstance(err, dict) and err.get("message"):
        return str(err["message"])
    if isinstance(err, str):
        return err
    if isinstance(obj, dict) and obj.get("message"):
        return str(obj["message"])
    return text[:500] or "Speech recognition failed"


def transcribe_bytes(data, filename="audio.wav", *, api_key=None, base_url=None, timeout=300,
                     retries=2):
    """Transcribe one validated WAV/Ogg file and return {text, duration_ms, request_id}."""
    meta = validate_audio(data, filename)
    body, content_type = _multipart(data, filename, "audio/wav" if meta["format"] == "wav" else "audio/ogg")
    if len(body) > MAX_BYTES + 4096:
        raise AsrApiError(413, "Audio file is larger than 8 MiB")
    key, base = _credentials(api_key, base_url)
    headers = {
        "Authorization": "Bearer " + key,
        "Content-Type": content_type,
        "Accept": "application/json",
    }
    attempt = 0
    while True:
        req = urllib.request.Request(base + "/v1/tools/asr", data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8", "replace")
            obj = json.loads(raw) if raw else {}
            text = str((obj or {}).get("text") or "").strip()
            if not text:
                raise AsrApiError(502, "The ASR service returned an empty transcript")
            return {
                "text": text,
                "duration_ms": int((obj or {}).get("duration_ms") or meta.get("duration_ms") or 0),
                "request_id": (obj or {}).get("request_id") or "",
            }
        except urllib.error.HTTPError as e:
            try:
                raw = e.read().decode("utf-8", "replace")
            except Exception:
                raw = ""
            if e.code in (429, 503, 504) and attempt < retries:
                attempt += 1
                time.sleep(1.5 * attempt)
                continue
            raise AsrApiError(e.code, _error_message(raw))
        except urllib.error.URLError as e:
            if attempt < retries:
                attempt += 1
                time.sleep(1.5 * attempt)
                continue
            raise AsrApiError(502, "Cannot reach the ASR service: %s" % (e.reason or e))
        except ValueError as e:
            raise AsrApiError(502, "Invalid response from the ASR service: %s" % e)
