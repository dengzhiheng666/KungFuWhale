# -*- coding: utf-8 -*-
"""Unit tests for the DeepSeek TTS client (no network)."""
import io
import json
import urllib.error
import wave

import pytest

import tts_api


def _wav(seconds=0.25, rate=24000):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\x00\x00" * int(rate * seconds))
    return buf.getvalue()


def test_billed_chars_counts_chinese_double():
    assert tts_api.billed_chars("hello") == 5
    assert tts_api.billed_chars("你好") == 4
    assert tts_api.billed_chars("hi 你好") == 2 + 1 + 4


def test_split_respects_limits():
    text = ("这是一个测试句子。" * 3000) + ("Another sentence. " * 3000)
    chunks = tts_api.split_for_tts(text)
    assert len(chunks) >= 2
    for chunk in chunks:
        assert tts_api.billed_chars(chunk) <= 9000
        assert len(chunk.encode("utf-8")) <= 60000
    assert "".join(chunks).strip() == text.strip()


def test_merge_wav_duration():
    merged, duration = tts_api.merge_wav([_wav(0.2), _wav(0.3)])
    assert merged[:4] == b"RIFF"
    assert duration == pytest.approx(0.5, abs=0.01)
    with wave.open(io.BytesIO(merged), "rb") as w:
        assert w.getframerate() == 24000
        assert w.getnchannels() == 1


def test_synthesize_merges_chunks(monkeypatch):
    calls = []

    def fake_chunk(text, **kw):
        calls.append(text)
        return _wav(0.1)

    monkeypatch.setattr(tts_api, "synthesize_chunk", fake_chunk)
    text = "这是第一句。" * 10 + "This is another sentence." * 10
    out = tts_api.synthesize(text, voice_id="tide")
    assert out["mime"] == "audio/wav"
    assert out["chunks"] == len(calls)
    assert out["duration"] == pytest.approx(0.1 * len(calls), abs=0.02)
    assert out["billed"] == tts_api.billed_chars(text)


def test_synthesize_rejects_too_long():
    with pytest.raises(tts_api.TtsApiError) as e:
        tts_api.synthesize("a" * (tts_api.MAX_BILLED_CHARS + 1))
    assert "too long" in str(e.value)


def test_synthesize_rejects_empty_and_bad_voice():
    with pytest.raises(tts_api.TtsApiError):
        tts_api.synthesize("   ")
    with pytest.raises(tts_api.TtsApiError):
        tts_api.synthesize("hello", voice_id="nope")


def test_chunk_payload(monkeypatch):
    captured = {}

    class FakeResp:
        def read(self):
            return _wav(0.1)

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def fake_urlopen(req, timeout=0):
        captured["url"] = req.full_url
        captured["body"] = json.loads(req.data.decode("utf-8"))
        captured["auth"] = req.headers.get("Authorization")
        return FakeResp()

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    data = tts_api.synthesize_chunk("hello", voice_id="tide", fmt="wav", filter_markdown=True,
                                    api_key="k", base_url="https://x")
    assert data[:4] == b"RIFF"
    assert captured["url"] == "https://x/v1/tools/tts"
    assert captured["body"]["voice_id"] == "tide"
    assert captured["body"]["filter_markdown"] is True
    assert captured["auth"] == "Bearer k"


def test_http_error_maps_message(monkeypatch):
    body = json.dumps({"error": {"message": "Content Exists Risk"}}).encode()

    def fake_urlopen(req, timeout=0):
        raise urllib.error.HTTPError(req.full_url, 400, "Bad Request", {}, io.BytesIO(body))

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    with pytest.raises(tts_api.TtsApiError) as e:
        tts_api.synthesize_chunk("hello", api_key="k", base_url="https://x")
    assert e.value.status == 400
    assert "Content Exists Risk" in str(e.value)


def test_cost_estimate():
    assert tts_api.estimate_cost_usd(10000) == pytest.approx(0.45)
    assert tts_api.estimate_cost_usd(10000, promo=True) == pytest.approx(0.225)
    assert tts_api.estimate_cost_usd(2500) == pytest.approx(0.1125)
