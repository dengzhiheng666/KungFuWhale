# -*- coding: utf-8 -*-
"""Regression tests for the version probe and chat-history mirror endpoints."""
import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer

import config
import server


def _serve(monkeypatch, tmp_path):
    monkeypatch.setattr(server, "CHAT_HISTORY_FILE", tmp_path / "chat-history.json")
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, "http://127.0.0.1:%d" % httpd.server_address[1]


def _get_json(url):
    with urllib.request.urlopen(url, timeout=5) as response:
        return response.status, json.loads(response.read().decode("utf-8"))


def test_version_probe_accepts_cache_buster(monkeypatch, tmp_path):
    httpd, base = _serve(monkeypatch, tmp_path)
    try:
        status, data = _get_json(base + "/api/version?after_update=123456")
        assert status == 200
        assert data["ok"] is True
        assert data["version"] == config.APP_VERSION
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_chat_history_roundtrip(monkeypatch, tmp_path):
    httpd, base = _serve(monkeypatch, tmp_path)
    payload = {
        "current": "s1",
        "list": [
            {
                "id": "s1",
                "title": "Recovered chat",
                "createdAt": 1,
                "updatedAt": 2,
                "messages": [{"role": "user", "content": "hello"}],
            }
        ],
    }
    request = urllib.request.Request(
        base + "/api/chat-history",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            assert response.status == 200
            assert json.loads(response.read().decode("utf-8"))["ok"] is True
        status, data = _get_json(base + "/api/chat-history")
        assert status == 200
        assert data["ok"] is True
        assert data["history"]["current"] == "s1"
        assert data["history"]["list"][0]["messages"][0]["content"] == "hello"
    finally:
        httpd.shutdown()
        httpd.server_close()
