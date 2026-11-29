# -*- coding: utf-8 -*-
"""Unit tests for the DeepSeek connection probe (no network)."""
import urllib.error
import urllib.request

import server


class FakeResp:
    def __init__(self, body):
        self._body = body

    def read(self, n=-1):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_probe_no_key():
    r = server._probe_deepseek_connection("", "https://api.deepseek.com")
    assert r["connected"] is False
    assert r["reason"] == "no_key"
    assert r["key_configured"] is False


def test_probe_connected(monkeypatch):
    body = b'{"object":"list","data":[{"id":"deepseek-flash"}]}'
    monkeypatch.setattr(urllib.request, "urlopen", lambda req, timeout=8: FakeResp(body))
    r = server._probe_deepseek_connection("sk-test", "https://api.deepseek.com")
    assert r["connected"] is True
    assert r["models"] == ["deepseek-flash"]
    assert r["latency_ms"] is not None


def test_probe_auth_error(monkeypatch):
    def boom(req, timeout=8):
        raise urllib.error.HTTPError(req.full_url, 401, "Unauthorized", {}, None)
    monkeypatch.setattr(urllib.request, "urlopen", boom)
    r = server._probe_deepseek_connection("sk-bad", "https://api.deepseek.com")
    assert r["connected"] is False
    assert r["reason"] == "auth"
    assert "401" in r["detail"]


def test_probe_network_error(monkeypatch):
    def boom(req, timeout=8):
        raise urllib.error.URLError("offline")
    monkeypatch.setattr(urllib.request, "urlopen", boom)
    r = server._probe_deepseek_connection("sk-test", "https://api.deepseek.com")
    assert r["connected"] is False
    assert r["reason"] == "network"


def test_resolve_api_key_backend():
    import config
    # "auto" is a virtual model: its key must be stored against a real BACKENDS entry.
    assert server._resolve_api_key_backend("auto") == config.AUTO_MEMBERS["flash"]
    assert server._resolve_api_key_backend("deepseek-v4-pro") == "deepseek-v4-pro"
    assert server._resolve_api_key_backend("bogus") == "bogus"
