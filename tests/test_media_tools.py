# -*- coding: utf-8 -*-
"""Tests for the agent media tools (TTS output + ffmpeg MP4 composition)."""
import io
import math
import struct
import wave
import zlib

import pytest

import tts_api
from tools import media_tools


def _wav(seconds=0.6, rate=24000):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        frames = int(rate * seconds)
        w.writeframes(b"\x00\x00" * frames)
    return buf.getvalue()


def _png(path, color=(20, 40, 60)):
    """Write a tiny valid PNG without external image libraries."""
    width = height = 32
    raw = b"".join(b"\x00" + bytes(color) * width for _ in range(height))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(raw)) +
           chunk(b"IEND", b""))
    path.write_bytes(png)


@pytest.fixture()
def fake_tts(monkeypatch):
    monkeypatch.setattr(tts_api, "synthesize", lambda text, **kw: {
        "audio": _wav(0.6),
        "mime": "audio/wav",
        "billed": tts_api.billed_chars(text),
        "chunks": 1,
        "duration": 0.6,
        "voice_id": kw.get("voice_id", "stella"),
        "format": "wav",
    })


def test_text_to_speech_writes_wav(tmp_path, fake_tts):
    out = media_tools.tool_text_to_speech(str(tmp_path), {
        "text": "Hello from the test.",
        "voice_id": "tide",
        "output": "media/test.wav",
    })
    target = tmp_path / "media" / "test.wav"
    assert target.is_file()
    assert target.read_bytes()[:4] == b"RIFF"
    assert out.artifact["kind"] == "audio"
    assert out.artifact["voice_id"] == "tide"
    assert "media/test.wav" in str(out)


def test_text_to_speech_mp3(tmp_path, fake_tts):
    pytest.importorskip("imageio_ffmpeg")
    out = media_tools.tool_text_to_speech(str(tmp_path), {
        "text": "Hello MP3.",
        "output": "media/test.mp3",
        "format": "mp3",
    })
    target = tmp_path / "media" / "test.mp3"
    assert target.is_file()
    assert target.stat().st_size > 200
    assert out.artifact["kind"] == "audio"
    assert not (tmp_path / "media" / "test.wav").exists()


def test_text_to_speech_rejects_bad_path(tmp_path, fake_tts):
    with pytest.raises(ValueError):
        media_tools.tool_text_to_speech(str(tmp_path), {"text": "x", "output": "../escape.wav"})


def test_compose_media_images(tmp_path, fake_tts):
    pytest.importorskip("imageio_ffmpeg")
    _png(tmp_path / "a.png", (200, 30, 30))
    _png(tmp_path / "b.png", (30, 60, 200))
    out = media_tools.tool_compose_media(str(tmp_path), {
        "images": ["a.png", "b.png"],
        "narration": "A short narrated slideshow.",
        "voice_id": "stella",
        "output": "media/intro.mp4",
        "width": 320,
        "height": 240,
        "fps": 10,
        "seconds_per_image": 0.5,
    })
    target = tmp_path / "media" / "intro.mp4"
    assert target.is_file()
    assert target.stat().st_size > 1000
    data = target.read_bytes()
    assert b"ftyp" in data[:32]
    assert out.artifact["kind"] == "video"
    assert "media/intro.mp4" in str(out)


def test_compose_media_existing_video(tmp_path, fake_tts):
    pytest.importorskip("imageio_ffmpeg")
    exe = media_tools._ffmpeg()
    src = tmp_path / "clip.mp4"
    code, log = media_tools._run([
        exe, "-y", "-f", "lavfi", "-i", "color=c=blue:s=320x240:d=1",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", str(src)])
    assert code == 0 and src.exists(), log
    out = media_tools.tool_compose_media(str(tmp_path), {
        "video": "clip.mp4",
        "narration": "Voice over for an existing clip.",
        "output": "media/vo.mp4",
        "width": 320,
        "height": 240,
    })
    target = tmp_path / "media" / "vo.mp4"
    assert target.is_file() and target.stat().st_size > 1000
    assert out.artifact["kind"] == "video"


def test_compose_media_requires_visual_and_audio(tmp_path, fake_tts):
    with pytest.raises(ValueError):
        media_tools.tool_compose_media(str(tmp_path), {"narration": "no visuals"})
    with pytest.raises(ValueError):
        media_tools.tool_compose_media(str(tmp_path), {"images": ["missing.png"], "narration": "x"})


def test_agent_registers_media_tools(tmp_path, fake_tts):
    import agent
    names = [tool["function"]["name"] for tool in agent.AGENT_TOOLS]
    assert "text_to_speech" in names
    assert "compose_media" in names
    result = agent._agent_execute_tool(
        "text_to_speech", {"text": "Hello.", "output": "media/agent.wav"}, str(tmp_path))
    assert (tmp_path / "media" / "agent.wav").is_file()
    assert getattr(result, "artifact", None)["kind"] == "audio"
    assert agent._effective_permission("plan", "text_to_speech", {}) == "plan"


def test_ffmpeg_available():
    exe = media_tools._ffmpeg()
    assert exe and str(exe).lower().endswith((".exe", "ffmpeg"))
