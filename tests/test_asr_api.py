# -*- coding: utf-8 -*-
"""Tests for the DeepSeek ASR client (network mocked)."""
import io
import json
import urllib.error
import wave

import pytest

import asr_api


def _wav(seconds=1.0, rate=16000, channels=1, width=2):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(width)
        w.setframerate(rate)
        frames = int(rate * seconds)
        w.writeframes((b"\x00" * width) * frames * channels)
    return buf.getvalue()


def test_validate_wav_metadata():
    meta = asr_api.validate_audio(_wav(1.5, 24000), "a.wav")
    assert meta["format"] == "wav"
    assert meta["duration_ms"] == 1500
    assert meta["sample_rate"] == 24000
    assert meta["channels"] == 1


def test_validate_rejects_bad_audio():
    with pytest.raises(asr_api.AsrApiError):
        asr_api.validate_audio(b"not audio")
    with pytest.raises(asr_api.AsrApiError):
        asr_api.validate_audio(_wav(0.2, width=1), "a.wav")  # 8-bit
    with pytest.raises(asr_api.AsrApiError):
        asr_api.validate_audio(_wav(0.2, rate=12345), "a.wav")
    with pytest.raises(asr_api.AsrApiError):
        asr_api.validate_audio(_wav(121), "a.wav")
    with pytest.raises(asr_api.AsrApiError):
        asr_api.validate_audio(_wav(0.1) + b"x" * asr_api.MAX_BYTES, "a.wav")


def test_ogg_is_accepted_without_duration():
    meta = asr_api.validate_audio(b"OggS" + b"\x00" * 100, "a.ogg")
    assert meta["format"] == "ogg"
    assert meta["duration_ms"] is None


def test_billing_and_cost():
    assert asr_api.billed_seconds(0) == 0
    assert asr_api.billed_seconds(1) == 1
    assert asr_api.billed_seconds(1001) == 2
    assert asr_api.billed_seconds(120000) == 120
    assert asr_api.estimate_cost_usd(3600000) == pytest.approx(0.116)
    assert asr_api.estimate_cost_usd(3600000, promo=True) == pytest.approx(0.058)
    assert asr_api.estimate_cost_usd(60000) == pytest.approx(0.116 / 60)


def test_transcribe_request(monkeypatch):
    captured = {}

    class FakeResp:
        def read(self):
            return json.dumps({"request_id": "r1", "text": "hello world", "duration_ms": 3200}).encode()

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def fake_urlopen(req, timeout=0):
        captured["url"] = req.full_url
        captured["headers"] = req.headers
        captured["body"] = req.data
        return FakeResp()

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    wav = _wav(1.0)
    out = asr_api.transcribe_bytes(wav, "speech.wav", api_key="k", base_url="https://x")
    assert out["text"] == "hello world"
    assert out["duration_ms"] == 3200
    assert captured["url"] == "https://x/v1/tools/asr"
    assert captured["headers"]["Authorization"] == "Bearer k"
    assert b'name="file"; filename="speech.wav"' in captured["body"]
    assert wav in captured["body"]


def test_error_mapping(monkeypatch):
    body = json.dumps({"error": {"message": "audio too large"}}).encode()

    def fake_urlopen(req, timeout=0):
        raise urllib.error.HTTPError(req.full_url, 413, "Too Large", {}, io.BytesIO(body))

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    with pytest.raises(asr_api.AsrApiError) as e:
        asr_api.transcribe_bytes(_wav(0.2), "a.wav", api_key="k", base_url="https://x", retries=0)
    assert e.value.status == 413
    assert "audio too large" in str(e.value)


def test_retries_transient_errors(monkeypatch):
    calls = {"n": 0}
    body = json.dumps({"error": {"message": "busy"}}).encode()

    class FakeResp:
        def read(self):
            return json.dumps({"request_id": "r", "text": "ok", "duration_ms": 500}).encode()

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def fake_urlopen(req, timeout=0):
        calls["n"] += 1
        if calls["n"] == 1:
            raise urllib.error.HTTPError(req.full_url, 503, "Busy", {}, io.BytesIO(body))
        return FakeResp()

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    monkeypatch.setattr(asr_api.time, "sleep", lambda s: None)
    out = asr_api.transcribe_bytes(_wav(0.2), "a.wav", api_key="k", base_url="https://x")
    assert out["text"] == "ok"
    assert calls["n"] == 2
