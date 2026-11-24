# -*- coding: utf-8 -*-
"""Tests for ffmpeg slicing + the agent speech_to_text tool."""
import io
import wave

import pytest

import asr_api
from tools import asr_tools


def _wav(path, seconds=3.0, rate=16000):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\x00\x00" * int(rate * seconds))


def _fake_transcript(monkeypatch):
    calls = []

    def fake(data, filename="a.wav", **kw):
        calls.append((len(data), filename))
        return {"text": "hello from %s" % filename, "duration_ms": 1000, "request_id": "r"}

    monkeypatch.setattr(asr_api, "transcribe_bytes", fake)
    return calls


def test_transcribe_short_audio(tmp_path, monkeypatch):
    pytest.importorskip("imageio_ffmpeg")
    src = tmp_path / "note.wav"
    _wav(src, 3)
    calls = _fake_transcript(monkeypatch)
    out = asr_tools.transcribe_path(src)
    assert out["duration_seconds"] == pytest.approx(3, abs=0.1)
    assert out["text"].startswith("hello from segment-01.wav")
    assert len(calls) == 1
    assert out["billed_seconds"] == 1
    assert out["cost_usd"] > 0


def test_transcribe_long_audio_splits_and_timestamps(tmp_path, monkeypatch):
    pytest.importorskip("imageio_ffmpeg")
    src = tmp_path / "meeting.wav"
    _wav(src, 230)
    calls = _fake_transcript(monkeypatch)
    out = asr_tools.transcribe_path(src)
    assert len(calls) == 3
    assert len(out["segments"]) == 3
    assert "[00:00–01:50]" in out["text"]
    assert "[01:50–03:40]" in out["text"]
    assert out["billed_seconds"] == 3
    assert out["duration_seconds"] == pytest.approx(230, abs=0.2)


def test_transcribe_browser_webm(tmp_path, monkeypatch):
    pytest.importorskip("imageio_ffmpeg")
    src = tmp_path / "voice.webm"
    code, log = asr_tools.media_tools._run([
        asr_tools.media_tools._ffmpeg(), "-y", "-f", "lavfi", "-i",
        "sine=frequency=440:duration=2", "-c:a", "libopus", str(src)])
    assert code == 0 and src.exists(), log
    calls = _fake_transcript(monkeypatch)
    out = asr_tools.transcribe_path(src)
    assert len(calls) == 1
    assert out["text"].startswith("hello from segment-01.wav")
    assert out["duration_seconds"] == pytest.approx(2, abs=0.2)


def test_transcribe_range(tmp_path, monkeypatch):
    pytest.importorskip("imageio_ffmpeg")
    src = tmp_path / "long.wav"
    _wav(src, 10)
    calls = _fake_transcript(monkeypatch)
    out = asr_tools.transcribe_path(src, start_seconds=2, end_seconds=5)
    assert len(calls) == 1
    assert out["duration_seconds"] == pytest.approx(3, abs=0.1)
    assert out["segments"][0]["start"] == pytest.approx(2, abs=0.05)
    assert out["segments"][0]["end"] == pytest.approx(5, abs=0.05)


def test_transcribe_respects_cap(tmp_path, monkeypatch):
    pytest.importorskip("imageio_ffmpeg")
    src = tmp_path / "long.wav"
    _wav(src, 11)
    _fake_transcript(monkeypatch)
    with pytest.raises(asr_api.AsrApiError) as e:
        asr_tools.transcribe_path(src, max_seconds=10)
    assert "capped" in str(e.value)


def test_tool_rejects_escape_and_missing(tmp_path):
    with pytest.raises(ValueError):
        asr_tools.tool_speech_to_text(str(tmp_path), {"path": "../secret.wav"})
    with pytest.raises(ValueError):
        asr_tools.tool_speech_to_text(str(tmp_path), {"path": "missing.wav"})


def test_agent_registers_speech_tool(tmp_path, monkeypatch):
    pytest.importorskip("imageio_ffmpeg")
    import agent
    names = [tool["function"]["name"] for tool in agent.AGENT_TOOLS]
    assert "speech_to_text" in names
    assert agent._effective_permission("plan", "speech_to_text", {}) == "auto"
    src = tmp_path / "voice.wav"
    _wav(src, 2)
    _fake_transcript(monkeypatch)
    out = agent._agent_execute_tool("speech_to_text", {"path": "voice.wav"}, str(tmp_path))
    assert "Transcript of voice.wav" in out
    assert "hello from segment-01.wav" in out
