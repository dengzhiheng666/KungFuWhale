# -*- coding: utf-8 -*-
"""Regression tests for TTS/ASR/OCR/web/auxiliary-vision cost accounting."""
import base64
import io
import json
import threading
import urllib.request
import wave
from http.server import ThreadingHTTPServer
from types import SimpleNamespace

import pytest

import agent
import server
import tts_api
import usage_costs
from tools import asr_tools, media_tools, vision_tools, web_tools
from tools.tool_result import ToolResult


def _wav(seconds=0.2, rate=24000):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\x00\x00" * int(rate * seconds))
    return buf.getvalue()


def test_tool_price_records_use_official_list_prices():
    tts = usage_costs.tts_record(10000)
    assert tts["category"] == "tts" and tts["billedChars"] == 10000
    assert tts["cny"] == pytest.approx(3.0) and tts["promoCny"] == pytest.approx(1.5)
    assert usage_costs.tts_record(1386)["cny"] == pytest.approx(0.4158)

    asr = usage_costs.asr_record(3600)
    assert asr["category"] == "asr" and asr["billedSeconds"] == 3600
    assert asr["cny"] == pytest.approx(0.78) and asr["promoCny"] == pytest.approx(0.39)

    ocr = usage_costs.ocr_record(1000)
    assert ocr["category"] == "ocr" and ocr["pages"] == 1000
    assert ocr["cny"] == pytest.approx(1.5)

    search = usage_costs.web_record("search", 1000)
    fetch = usage_costs.web_record("fetch", 1000)
    assert search["cny"] == pytest.approx(5.0) and fetch["cny"] == pytest.approx(5.0)
    assert search["kind"] == "search" and fetch["kind"] == "fetch"
    assert usage_costs.ocr_record(0)["cny"] == 0


def test_tts_and_asr_tools_attach_billable_usage(tmp_path, monkeypatch):
    def fake_tts(text, **kw):
        return {
            "audio": _wav(), "mime": "audio/wav", "billed": tts_api.billed_chars(text),
            "chunks": 1, "duration": 0.2, "voice_id": kw.get("voice_id", "stella"),
            "format": "wav",
        }

    monkeypatch.setattr(tts_api, "synthesize", fake_tts)
    out = media_tools.tool_text_to_speech(str(tmp_path), {"text": "汉字abc", "output": "media/a.wav"})
    assert isinstance(out, ToolResult)
    assert len(out.usage) == 1
    rec = out.usage[0]
    assert rec["category"] == "tts" and rec["calls"] == 1
    assert rec["billedChars"] == tts_api.billed_chars("汉字abc")
    assert rec["cny"] == pytest.approx(rec["billedChars"] / 10000 * 3.0)

    (tmp_path / "voice.wav").write_bytes(_wav())
    monkeypatch.setattr(asr_tools, "transcribe_path", lambda *a, **kw: {
        "text": "hello", "plain_text": "hello", "segments": [], "duration_seconds": 6.0,
        "billed_seconds": 200, "cost_usd": 0.0064, "promo_cost_usd": 0.0032, "source": "voice.wav",
    })
    out = asr_tools.tool_speech_to_text(str(tmp_path), {"path": "voice.wav"})
    assert len(out.usage) == 1
    rec = out.usage[0]
    assert rec["category"] == "asr" and rec["calls"] == 1 and rec["billedSeconds"] == 200
    assert rec["cny"] == pytest.approx(200 / 3600 * 0.78)


def test_compose_media_attaches_usage_only_when_it_generates_narration(tmp_path, monkeypatch):
    out_file = tmp_path / "out.mp4"
    out_file.write_bytes(b"fake mp4")
    monkeypatch.setattr(media_tools, "_write_speech", lambda text, voice, target, fmt="wav": (
        target, {"billed": tts_api.billed_chars(text), "duration": 0.5}
    ))
    monkeypatch.setattr(media_tools, "_run", lambda *a, **kw: (0, ""))
    monkeypatch.setattr(media_tools, "_media_duration", lambda path: 0.5)
    monkeypatch.setattr(media_tools, "_ffmpeg", lambda: "ffmpeg")
    image = tmp_path / "a.png"
    image.write_bytes(b"fake png")
    out = media_tools.tool_compose_media(str(tmp_path), {
        "images": ["a.png"], "narration": "旁白", "output": "out.mp4",
    })
    assert len(out.usage) == 1 and out.usage[0]["category"] == "tts"
    assert out.usage[0]["billedChars"] == tts_api.billed_chars("旁白")


def test_web_tools_attach_usage_only_for_successful_billable_calls(monkeypatch):
    responses = iter([
        {"results": [{"title": "A", "url": "https://a.test", "summary": "ok"}]},
        {"results": []},
        {"title": "Page", "content": "# Page\n\nBody"},
        {"title": "Empty", "content": ""},
    ])
    monkeypatch.setattr(web_tools, "_post", lambda *a, **kw: next(responses))

    out = web_tools.tool_web_search({"query": "x"})
    assert len(out.usage) == 1 and out.usage[0]["category"] == "web"
    assert out.usage[0]["kind"] == "search" and out.usage[0]["cny"] == pytest.approx(0.005)
    empty = web_tools.tool_web_search({"query": "none"})
    assert list(getattr(empty, "usage", []) or []) == []
    fetched = web_tools.tool_web_fetch({"url": "https://a.test"})
    assert len(fetched.usage) == 1 and fetched.usage[0]["kind"] == "fetch"
    assert fetched.usage[0]["cny"] == pytest.approx(0.005)
    blank = web_tools.tool_web_fetch({"url": "https://a.test/empty"})
    assert list(getattr(blank, "usage", []) or []) == []


def test_ocr_and_vision_read_attach_usage_records(tmp_path, monkeypatch):
    (tmp_path / "doc.pdf").write_bytes(b"%PDF-1.4\nfake")
    monkeypatch.setattr(vision_tools, "_ocr_request", lambda *a, **kw: {
        "id": "ocr-1", "page_count": 10, "pages": [{"index": 0, "text": "hello"}], "usage": {},
    })
    out = vision_tools.tool_ocr(str(tmp_path), {"path": "doc.pdf"})
    assert len(out.usage) == 1
    rec = out.usage[0]
    assert rec["category"] == "ocr" and rec["pages"] == 10 and rec["cny"] == pytest.approx(0.015)

    (tmp_path / "a.png").write_bytes(b"fake png")
    monkeypatch.setattr(vision_tools, "_chat_completion", lambda model, messages: (
        "A tiny test image.", "deepseek-flash",
        {"prompt_tokens": 1000, "completion_tokens": 50, "total_tokens": 1050,
         "prompt_cache_hit_tokens": 800, "prompt_cache_miss_tokens": 200},
    ))
    out = vision_tools.tool_vision_read(str(tmp_path), {"path": "a.png", "question": "What is it?"})
    assert isinstance(out, ToolResult) and len(out.usage) == 1
    rec = out.usage[0]
    assert rec["category"] == "llm" and rec["source"] == "vision_read"
    assert rec["model"] == "deepseek-flash"
    assert rec["usage"]["prompt_tokens"] == 1000 and rec["usage"]["prompt_cache_hit_tokens"] == 800


def test_vision_chat_completion_returns_provider_usage_and_model(monkeypatch):
    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return json.dumps({
                "model": "deepseek-flash-1214",
                "choices": [{"message": {"content": "described"}}],
                "usage": {"prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120,
                          "prompt_cache_hit_tokens": 60, "prompt_cache_miss_tokens": 40},
            }).encode("utf-8")

    monkeypatch.setattr(vision_tools, "_api_key", lambda: "test-key")
    monkeypatch.setattr(vision_tools, "_base_url", lambda: "https://example.invalid")
    monkeypatch.setattr(vision_tools.urllib.request, "urlopen", lambda *a, **kw: FakeResponse())
    text, model, usage = vision_tools._chat_completion("deepseek-flash", [{"role": "user", "content": "hi"}])
    assert text == "described" and model == "deepseek-flash-1214"
    assert usage["prompt_tokens"] == 100 and usage["completion_tokens"] == 20
    assert usage["prompt_cache_hit_tokens"] == 60 and usage["prompt_cache_miss_tokens"] == 40


def test_agent_emits_tool_usage_event_with_settlement_time():
    events = []
    result = ToolResult("Generated speech", usage=[{
        "category": "tts", "calls": 1, "billedChars": 18, "cny": 0.0054,
    }])
    agent._emit_tool_usage(events.append, "text_to_speech", result, 7)
    assert len(events) == 1
    event = events[0]
    assert event["type"] == "tool_usage" and event["name"] == "text_to_speech" and event["index"] == 7
    assert event["usage"]["category"] == "tts" and event["usage"]["cny"] == pytest.approx(0.0054)
    assert isinstance(event["usage"]["completed_at_ms"], int)
    assert "usage" not in result.__dict__ or "completed_at_ms" not in result.usage[0]


def test_settings_and_local_tool_endpoints_return_cost_records(monkeypatch):
    import server as srv
    monkeypatch.setattr(tts_api, "synthesize", lambda text, **kw: {
        "audio": _wav(), "mime": "audio/wav", "billed": tts_api.billed_chars(text),
        "chunks": 1, "duration": 0.2, "voice_id": "stella", "format": "wav",
    })
    monkeypatch.setattr(srv.asr_tools, "transcribe_path", lambda *a, **kw: {
        "text": "ok", "plain_text": "ok", "segments": [], "duration_seconds": 2.0,
        "billed_seconds": 6, "cost_usd": 0.0002, "promo_cost_usd": 0.0001, "source": "a.wav",
    })
    monkeypatch.setattr(srv, "_deepseek_post_multipart", lambda *a, **kw: {
        "page_count": 10, "pages": [{"index": 0, "text": "hello"}], "usage": {},
    })
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), srv.Handler)
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d" % httpd.server_address[1]
    try:
        with urllib.request.urlopen(base + "/api/settings", timeout=10) as resp:
            settings = json.loads(resp.read())
        assert settings["tool_pricing"]["tts"]["list_cny"] == 3.0
        assert settings["tool_pricing"]["asr"]["list_cny"] == 0.78
        assert settings["tool_pricing"]["ocr"]["list_cny"] == 1.5

        req = urllib.request.Request(
            base + "/api/tts",
            data=json.dumps({"text": "汉字", "voice_id": "stella"}).encode("utf-8"),
            headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=10) as resp:
            assert resp.headers["X-TTS-Billed"] == "4"
            assert float(resp.headers["X-TTS-Cost-Cny"]) == pytest.approx(0.0012)
            assert resp.read()[:4] == b"RIFF"

        req = urllib.request.Request(base + "/api/asr", data=b"fake audio",
                                     headers={"X-Filename": "a.wav"}, method="POST")
        with urllib.request.urlopen(req, timeout=10) as resp:
            asr = json.loads(resp.read())
        assert asr["ok"] and asr["cost"]["category"] == "asr" and asr["cost"]["billedSeconds"] == 6
        assert asr["cost"]["cny"] == pytest.approx(6 / 3600 * 0.78)

        req = urllib.request.Request(
            base + "/api/ocr",
            data=json.dumps({"filename": "doc.pdf", "purpose": "text_recognition",
                             "data_b64": base64.b64encode(b"x").decode("ascii")}).encode("utf-8"),
            headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=10) as resp:
            ocr = json.loads(resp.read())
        assert ocr["ok"] and ocr["cost"]["category"] == "ocr" and ocr["cost"]["pages"] == 10
        assert ocr["cost"]["cny"] == pytest.approx(0.015)
    finally:
        httpd.shutdown()
        httpd.server_close()
