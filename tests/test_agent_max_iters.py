# -*- coding: utf-8 -*-
"""Agent max-attempts default, configurable ceiling, and Settings API validation."""
import json
import re
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

import common
import config
import server

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def restore_agent_max_iters():
    old_limit = common.get_agent_max_iters()
    yield
    common.set_agent_max_iters(old_limit)


@pytest.fixture
def api_base():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    httpd.daemon_threads = True
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield "http://127.0.0.1:%d" % httpd.server_address[1]
    finally:
        httpd.shutdown()
        httpd.server_close()


def _call(base, path, method="GET", body=None):
    data = None
    headers = {}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(base + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


def test_default_and_settings_input_allow_500_attempts():
    assert config.AGENT_MAX_ITERS == 500
    assert config.AGENT_MAX_ITERS_CAP == 500
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    assert re.search(
        r'<input type="number" id="agentMaxIters"[^>]*\bmax="500"[^>]*\bvalue="500"',
        html,
    )
    assert "n = Math.min(n, 500);" in html


def test_settings_api_accepts_500_and_rejects_501(api_base):
    common.set_agent_max_iters(config.AGENT_MAX_ITERS)

    status, data = _call(api_base, "/api/settings", "POST", {"agent_max_iters": 500})
    assert status == 200 and data["ok"] is True
    assert data["agent_max_iters"] == 500
    assert common.get_agent_max_iters() == 500

    status, data = _call(api_base, "/api/settings")
    assert status == 200 and data["agent_max_iters"] == 500

    status, data = _call(api_base, "/api/settings", "POST", {"agent_max_iters": 501})
    assert status == 400 and data["ok"] is False
    assert "between 1 and 500" in data["error"]
    assert common.get_agent_max_iters() == 500
