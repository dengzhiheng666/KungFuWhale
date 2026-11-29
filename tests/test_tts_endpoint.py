# -*- coding: utf-8 -*-
"""HTTP-level tests for the TTS endpoint (upstream mocked)."""
import io
import json
import threading
import urllib.error
import urllib.request
import wave
from http.server import ThreadingHTTPServer

import server


def _wav(seconds=0.2, rate=24000):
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


def _post(base, path, payload):
    req = urllib.request.Request(
        base + path,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    return urllib.request.urlopen(req, timeout=10)


def test_tts_endpoint_returns_wav(monkeypatch):
    seen = {}

    def fake(text, **kw):
        seen.update(text=text, **kw)
        return {"audio": _wav(0.25), "mime": "audio/wav", "billed": 12, "chunks": 1,
                "duration": 0.25, "voice_id": kw.get("voice_id", "stella"), "format": "wav"}

    monkeypatch.setattr(server.tts_api, "synthesize", fake)
    httpd = _serve()
    try:
        base = "http://127.0.0.1:%d" % httpd.server_address[1]
        with _post(base, "/api/tts", {"text": "Hello there", "voice_id": "tide"}) as resp:
            body = resp.read()
            assert resp.status == 200
            assert resp.headers.get("Content-Type") == "audio/wav"
            assert resp.headers.get("X-TTS-Billed") == "12"
            assert resp.headers.get("X-TTS-Voice") == "tide"
            assert body[:4] == b"RIFF"
        assert seen["text"] == "Hello there"
        assert seen["voice_id"] == "tide"
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_tts_endpoint_error(monkeypatch):
    def fake(text, **kw):
        raise server.tts_api.TtsApiError(429, "too many requests in progress")

    monkeypatch.setattr(server.tts_api, "synthesize", fake)
    httpd = _serve()
    try:
        base = "http://127.0.0.1:%d" % httpd.server_address[1]
        try:
            _post(base, "/api/tts", {"text": "hi"})
            assert False, "expected HTTPError"
        except urllib.error.HTTPError as e:
            assert e.code == 429
            data = json.loads(e.read().decode("utf-8"))
            assert data["ok"] is False
            assert "too many requests" in data["error"]
    finally:
        httpd.shutdown()
        httpd.server_close()
