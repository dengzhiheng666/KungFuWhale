# -*- coding: utf-8 -*-
"""File-read limit switch and its system-memory / DeepSeek-context recommendation."""
import json
import threading
import urllib.error
import urllib.parse
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

import common
import read_limit
import server
from tools.file_tools import tool_read_file

MIB = 1024 * 1024
GIB = 1024 * MIB


@pytest.fixture(autouse=True)
def restore_read_limit_state():
    old_limit = common.get_read_limit()
    old_enabled = common.get_read_limit_enabled()
    yield
    common.set_read_limit(old_limit)
    common.set_read_limit_enabled(old_enabled)


def _serve():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    httpd.daemon_threads = True
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd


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


@pytest.fixture
def api_base(monkeypatch):
    rec = read_limit.recommend_read_limit(
        context_window=1_000_000,
        total_memory_bytes=96 * GIB,
        available_memory_bytes=53 * GIB,
    )
    monkeypatch.setattr(read_limit, "recommend_read_limit", lambda *a, **kw: dict(rec))
    httpd = _serve()
    try:
        yield "http://127.0.0.1:%d" % httpd.server_address[1], rec
    finally:
        httpd.shutdown()
        httpd.server_close()


# ------------------------- Recommendation policy -------------------------

def test_large_machine_recommendation_is_capped_by_deepseek_context():
    rec = read_limit.recommend_read_limit(
        context_window=1_000_000,
        total_memory_bytes=96 * GIB,
        available_memory_bytes=53 * GIB,
    )
    assert rec["mb"] == 3
    assert rec["bytes"] == 3 * MIB
    assert rec["limited_by"] == "context"
    assert rec["memory_budget_mb"] > rec["context_budget_mb"]
    assert rec["context_window_tokens"] == 1_000_000
    assert rec["total_memory_gb"] == 96.0


def test_recommendation_scales_with_system_memory():
    values = []
    for total_gib in (2, 4, 8, 16):
        total = total_gib * GIB
        rec = read_limit.recommend_read_limit(
            context_window=1_000_000,
            total_memory_bytes=total,
            available_memory_bytes=total // 2,
        )
        values.append(rec["mb"])
        assert rec["bytes"] == rec["mb"] * MIB
        assert rec["total_memory_gb"] == float(total_gib)
    assert values == sorted(values)
    assert values[0] < values[1] < values[-1]
    assert values == [1, 2, 3, 3]


def test_tight_available_memory_lowers_the_recommendation():
    roomy = read_limit.recommend_read_limit(1_000_000, 64 * GIB, 32 * GIB)
    tight = read_limit.recommend_read_limit(1_000_000, 64 * GIB, 512 * MIB)
    assert roomy["mb"] == 3 and roomy["limited_by"] == "context"
    assert tight["mb"] == 2 and tight["limited_by"] == "memory"
    assert tight["bytes"] < roomy["bytes"]
    assert tight["available_memory_bytes"] == 512 * MIB


def test_context_window_is_a_real_second_input():
    short = read_limit.recommend_read_limit(100_000, 96 * GIB, 53 * GIB)
    default = read_limit.recommend_read_limit(1_000_000, 96 * GIB, 53 * GIB)
    doubled = read_limit.recommend_read_limit(2_000_000, 96 * GIB, 53 * GIB)
    assert short["context_budget_mb"] == 1 and short["mb"] == 1
    assert default["context_budget_mb"] == 3 and default["mb"] == 3
    assert doubled["context_budget_mb"] == 6 and doubled["mb"] == 6
    assert doubled["limited_by"] == "context"


def test_unknown_memory_falls_back_to_context_budget_only():
    rec = read_limit.recommend_read_limit(1_000_000, 0, 0)
    assert rec["memory_budget_mb"] is None
    assert rec["bytes"] == 3 * MIB
    assert rec["limited_by"] == "context"


def test_recommendation_is_clamped_to_its_floor_and_ceiling():
    tiny = read_limit.recommend_read_limit(1_000_000, 256 * MIB, 128 * MIB)
    huge = read_limit.recommend_read_limit(100_000_000, 100_000 * GIB, 50_000 * GIB)
    assert tiny["mb"] == tiny["min_mb"] == 1
    assert huge["mb"] == huge["max_mb"] == 256
    assert huge["bytes"] == read_limit.READ_LIMIT_MAX_BYTES


# ------------------------- Runtime state + Agent tool -------------------------

def test_enabling_switch_auto_applies_the_recommended_value(monkeypatch):
    monkeypatch.setattr(read_limit, "recommended_read_limit_bytes", lambda: 7 * MIB)
    common.set_read_limit_enabled(True)
    common.set_read_limit(5 * MIB)

    common.set_read_limit_enabled(False)
    assert common.get_read_limit_enabled() is False
    assert common.get_read_limit() == 5 * MIB

    common.set_read_limit_enabled(True, apply_recommended=True)
    assert common.get_read_limit_enabled() is True
    assert common.get_read_limit() == 7 * MIB

    # Merely staying enabled does not clobber a custom value.
    common.set_read_limit(9 * MIB)
    common.set_read_limit_enabled(True, apply_recommended=False)
    assert common.get_read_limit() == 9 * MIB


def test_agent_read_file_respects_the_switch(tmp_path):
    target = tmp_path / "large.txt"
    target.write_text("a" * 4096, encoding="utf-8")
    common.set_read_limit(1024)
    common.set_read_limit_enabled(True)

    blocked = tool_read_file(tmp_path, {"path": "large.txt"})
    assert "too large" in blocked and "offset" in blocked and "limit" in blocked

    common.set_read_limit_enabled(False)
    allowed = tool_read_file(tmp_path, {"path": "large.txt"})
    assert "too large" not in allowed
    assert "aaaa" in allowed


# ------------------------- HTTP API + server-side enforcement -------------------------

def test_settings_get_exposes_switch_recommendation_and_machine_inputs(api_base):
    base, rec = api_base
    common.set_read_limit_enabled(True)
    common.set_read_limit(5 * MIB)
    status, data = _call(base, "/api/settings")
    assert status == 200 and data["ok"] is True
    assert data["read_limit_enabled"] is True
    assert data["max_read_bytes"] == 5 * MIB
    assert data["recommended_read_mb"] == rec["mb"]
    assert data["recommended_read_bytes"] == rec["bytes"]
    detail = data["read_limit_recommendation"]
    assert detail["total_memory_bytes"] == 96 * GIB
    assert detail["available_memory_bytes"] == 53 * GIB
    assert detail["context_window_tokens"] == 1_000_000
    assert detail["context_budget_mb"] == 3
    assert detail["memory_budget_mb"] == rec["memory_budget_mb"]


def test_toggle_off_then_on_auto_selects_recommendation_through_api(api_base):
    base, rec = api_base
    common.set_read_limit_enabled(True)
    common.set_read_limit(5 * MIB)

    status, data = _call(base, "/api/settings", "POST", {"read_limit_enabled": False})
    assert status == 200 and data["read_limit_enabled"] is False
    assert data["max_read_bytes"] == 5 * MIB  # remembered while the switch is off

    status, data = _call(base, "/api/settings", "POST", {"max_read_bytes": 1234})
    assert status == 200 and data["read_limit_enabled"] is False
    assert data["max_read_bytes"] == 1234

    status, data = _call(base, "/api/settings", "POST", {"read_limit_enabled": True})
    assert status == 200 and data["read_limit_enabled"] is True
    assert data["max_read_bytes"] == rec["bytes"]
    assert data["recommended_read_mb"] == rec["mb"]


def test_enabling_with_explicit_custom_bytes_keeps_the_custom_limit(api_base):
    base, rec = api_base
    common.set_read_limit_enabled(False)
    common.set_read_limit(5 * MIB)
    status, data = _call(base, "/api/settings", "POST", {
        "read_limit_enabled": True,
        "max_read_bytes": 8 * MIB,
    })
    assert status == 200 and data["read_limit_enabled"] is True
    assert data["max_read_bytes"] == 8 * MIB
    assert data["recommended_read_bytes"] == rec["bytes"]


def test_read_limit_updates_are_validated_before_either_field_changes(api_base):
    base, _rec = api_base
    common.set_read_limit_enabled(False)
    common.set_read_limit(5 * MIB)

    status, data = _call(base, "/api/settings", "POST", {
        "read_limit_enabled": True,
        "max_read_bytes": 10,  # below the 1 KB floor
    })
    assert status == 400 and data["ok"] is False
    assert common.get_read_limit_enabled() is False
    assert common.get_read_limit() == 5 * MIB

    status, data = _call(base, "/api/settings", "POST", {
        "read_limit_enabled": "yes",
        "max_read_bytes": 6 * MIB,
    })
    assert status == 400 and data["ok"] is False
    assert common.get_read_limit_enabled() is False
    assert common.get_read_limit() == 5 * MIB


def test_editor_file_read_endpoint_respects_the_switch(api_base, tmp_path):
    base, _rec = api_base
    target = tmp_path / "notes-é.txt"
    target.write_text("x" * 2048, encoding="utf-8")
    url = "/api/file/read?" + urllib.parse.urlencode({"path": str(target)})
    common.set_read_limit(1024)
    common.set_read_limit_enabled(True)

    status, data = _call(base, url)
    assert status == 413 and data["too_large"] is True

    common.set_read_limit_enabled(False)
    status, data = _call(base, url)
    assert status == 200 and data["ok"] is True
    assert len(data["content"]) == 2048
