# -*- coding: utf-8 -*-
"""HTTP tests for /api/asr and /api/enhance_prompt (upstream mocked)."""
import io
import json
import threading
import urllib.error
import urllib.request
import wave
from http.server import ThreadingHTTPServer

import pytest

import server


def _wav(seconds=0.5, rate=16000):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\x00\x00" * int(rate * seconds))
    return buf.getvalue()


def _serve():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def _post(base, path, body, headers=None, method="POST"):
    req = urllib.request.Request(base + path, data=body, headers=headers or {}, method=method)
    return urllib.request.urlopen(req, timeout=10)


def test_asr_endpoint(monkeypatch):
    seen = {}

    def fake(path, **kw):
        seen["path"] = str(path)
        seen.update(kw)
        return {"text": "[00:00–00:03] hello", "plain_text": "hello", "segments": [],
                "duration_seconds": 3.0, "billed_seconds": 3, "cost_usd": 0.0001,
                "promo_cost_usd": 0.00005, "source": "voice.wav"}

    monkeypatch.setattr(server.asr_tools, "transcribe_path", fake)
    httpd = _serve()
    try:
        base = "http://127.0.0.1:%d" % httpd.server_address[1]
        with _post(base, "/api/asr", _wav(), {"X-Filename": "voice.wav",
                                             "Content-Type": "audio/wav"}) as resp:
            data = json.loads(resp.read().decode())
            assert resp.status == 200
            assert data["ok"] is True
            assert data["text"].endswith("hello")
            assert data["billed_seconds"] == 3
        assert seen["path"].endswith(".wav")
        assert seen["max_seconds"] == 1800
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_asr_endpoint_converts_webm(monkeypatch, tmp_path):
    pytest.importorskip("imageio_ffmpeg")
    src = tmp_path / "voice.webm"
    code, log = server.asr_tools.media_tools._run([
        server.asr_tools.media_tools._ffmpeg(), "-y", "-f", "lavfi", "-i",
        "sine=frequency=440:duration=1.5", "-c:a", "libopus", str(src)])
    assert code == 0 and src.exists(), log

    def fake(data, filename="a.wav", **kw):
        assert filename.endswith(".wav")
        return {"text": "converted from webm", "duration_ms": 1500, "request_id": "r"}

    monkeypatch.setattr(server.asr_api, "transcribe_bytes", fake)
    httpd = _serve()
    try:
        base = "http://127.0.0.1:%d" % httpd.server_address[1]
        with _post(base, "/api/asr", src.read_bytes(),
                   {"X-Filename": "voice.webm", "Content-Type": "audio/webm"}) as resp:
            data = json.loads(resp.read().decode())
            assert resp.status == 200
            assert data["ok"] is True
            assert data["text"] == "converted from webm"
            assert data["duration_seconds"] == pytest.approx(1.5, abs=0.2)
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_asr_endpoint_error(monkeypatch):
    def fake(path, **kw):
        raise server.asr_api.AsrApiError(413, "audio too large")

    monkeypatch.setattr(server.asr_tools, "transcribe_path", fake)
    httpd = _serve()
    try:
        base = "http://127.0.0.1:%d" % httpd.server_address[1]
        try:
            _post(base, "/api/asr", _wav(), {"X-Filename": "voice.wav"})
            assert False, "expected HTTPError"
        except urllib.error.HTTPError as e:
            assert e.code == 413
            data = json.loads(e.read().decode())
            assert data["ok"] is False
            assert "too large" in data["error"]
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_enhance_prompt_endpoint(monkeypatch):
    seen = {}

    class Msg:
        content = "```\nBuild a responsive login page.\n```"

    class Choice:
        message = Msg()

    class Resp:
        choices = [Choice()]
        usage = None

    def fake_create(client, kwargs, max_attempts=4):
        seen["system"] = kwargs["messages"][0]["content"]
        seen["user"] = kwargs["messages"][1]["content"]
        seen["model"] = kwargs["model"]
        return Resp()

    monkeypatch.setattr(server, "_create_compatible", fake_create)
    monkeypatch.setitem(server.config.BACKENDS["deepseek"], "api_key", "test-key")
    httpd = _serve()
    try:
        base = "http://127.0.0.1:%d" % httpd.server_address[1]
        body = json.dumps({"text": "um make a login page", "lang": "en"}).encode()
        with _post(base, "/api/enhance_prompt", body,
                   {"Content-Type": "application/json"}) as resp:
            data = json.loads(resp.read().decode())
            assert resp.status == 200
            assert data["ok"] is True
            assert data["text"] == "Build a responsive login page."
        assert "dictation editor" in seen["system"]
        assert seen["user"].startswith("Spoken transcript:")
        assert seen["model"]
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_enhance_prompt_rejects_empty(monkeypatch):
    monkeypatch.setitem(server.config.BACKENDS["deepseek"], "api_key", "test-key")
    httpd = _serve()
    try:
        base = "http://127.0.0.1:%d" % httpd.server_address[1]
        body = json.dumps({"text": "   "}).encode()
        try:
            _post(base, "/api/enhance_prompt", body, {"Content-Type": "application/json"})
            assert False, "expected HTTPError"
        except urllib.error.HTTPError as e:
            assert e.code == 400
    finally:
        httpd.shutdown()
        httpd.server_close()
