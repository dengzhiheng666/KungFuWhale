# -*- coding: utf-8 -*-
"""Polling watcher behind live explorer refresh / conversation change badges."""
import json
import os
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

import server
import workspace_watch
from workspace_watch import WatchError, diff_snapshots, poll_watch, start_watch, stop_watch


@pytest.fixture(autouse=True)
def _clean_watchers():
    workspace_watch.reset_for_tests()
    yield
    workspace_watch.reset_for_tests()


@pytest.fixture
def watched(tmp_path):
    root = tmp_path / "work"
    root.mkdir()
    (root / "notes.txt").write_text("hello", encoding="utf-8")
    (root / "docs").mkdir()
    (root / "docs" / "guide.md").write_text("# Guide", encoding="utf-8")
    return root


def _kinds(changes):
    return [(c["kind"], c["rel"]) for c in changes]


def test_snapshot_ignores_heavy_internal_folders(watched):
    (watched / ".git").mkdir()
    (watched / ".git" / "HEAD").write_text("ref: x", encoding="utf-8")
    (watched / "node_modules" / "pkg").mkdir(parents=True)
    (watched / "node_modules" / "pkg" / "index.js").write_text("x", encoding="utf-8")
    (watched / "__pycache__").mkdir()
    (watched / "__pycache__" / "x.pyc").write_bytes(b"x")
    (watched / ".kungfu").mkdir()
    (watched / ".kungfu" / "state.json").write_text("{}", encoding="utf-8")
    snap = workspace_watch.snapshot_tree(watched)
    assert set(snap) == {"notes.txt", "docs", "docs/guide.md"}


def test_poll_reports_add_modify_delete_and_only_reports_once(watched):
    started = start_watch(str(watched))
    token = started["token"]
    assert started["ok"] is True and started["count"] == 3
    assert poll_watch(token)["changes"] == []

    (watched / "notes.txt").write_text("hello world", encoding="utf-8")
    (watched / "new.txt").write_text("new", encoding="utf-8")
    (watched / "fresh").mkdir()
    changes = poll_watch(token)["changes"]
    kinds = {(c["kind"], c["rel"]) for c in changes}
    assert ("modified", "notes.txt") in kinds
    assert ("added", "new.txt") in kinds and ("added", "fresh") in kinds
    modified = next(c for c in changes if c["rel"] == "notes.txt")
    assert Path(modified["path"]) == (watched / "notes.txt").resolve()
    assert poll_watch(token)["changes"] == []

    (watched / "new.txt").unlink()
    removed = poll_watch(token)["changes"]
    assert _kinds(removed) == [("deleted", "new.txt")]
    assert Path(removed[0]["path"]) == (watched / "new.txt").resolve()
    assert poll_watch(token)["changes"] == []


def test_rename_is_reported_as_a_rename_event(watched):
    token = start_watch(str(watched))["token"]
    os.replace(watched / "docs" / "guide.md", watched / "docs" / "handbook.md")
    changes = poll_watch(token)["changes"]
    renamed = [c for c in changes if c["kind"] == "renamed"]
    assert len(renamed) == 1
    assert renamed[0]["rel"] == "docs/handbook.md"
    assert renamed[0]["old_rel"] == "docs/guide.md"
    assert Path(renamed[0]["path"]) == (watched / "docs" / "handbook.md").resolve()
    assert Path(renamed[0]["old_path"]) == (watched / "docs" / "guide.md").resolve()


def test_deleted_folder_collapses_to_parent_and_same_size_edit_is_detected(watched):
    (watched / "docs" / "nested").mkdir()
    (watched / "docs" / "nested" / "a.md").write_text("a", encoding="utf-8")
    token = start_watch(str(watched))["token"]
    for item in (watched / "docs" / "nested").iterdir():
        item.unlink()
    (watched / "docs" / "nested").rmdir()
    assert _kinds(poll_watch(token)["changes"]) == [("deleted", "docs/nested")]

    target = watched / "notes.txt"
    old_mtime = target.stat().st_mtime_ns
    target.write_text("HELLO", encoding="utf-8")  # same size, different mtime_ns
    os.utime(target, ns=(old_mtime + 2_000_000, old_mtime + 2_000_000))
    changes = poll_watch(token)["changes"]
    assert _kinds(changes) == [("modified", "notes.txt")]


def test_ignored_folder_changes_do_not_trigger_events(watched):
    token = start_watch(str(watched))["token"]
    (watched / ".git").mkdir()
    (watched / ".git" / "index").write_text("x", encoding="utf-8")
    (watched / "node_modules").mkdir()
    (watched / "node_modules" / "x.js").write_text("x", encoding="utf-8")
    assert poll_watch(token)["changes"] == []


def test_watcher_lifecycle_and_errors(watched):
    started = start_watch(str(watched))
    assert stop_watch(started["token"])["stopped"] is True
    with pytest.raises(WatchError) as expired:
        poll_watch(started["token"])
    assert expired.value.code == "watch_expired" and expired.value.status == 404
    with pytest.raises(WatchError) as missing:
        start_watch(str(watched / "missing"))
    assert missing.value.code == "not_found"
    with pytest.raises(WatchError):
        start_watch(str(watched / "notes.txt"))


def _call(base, path, method="GET", body=None):
    data = None if body is None else json.dumps(body).encode("utf-8")
    headers = {"Content-Type": "application/json"} if body is not None else {}
    request = urllib.request.Request(base + path, data=data, headers=headers, method=method)
    with urllib.request.urlopen(request, timeout=10) as response:
        return response.status, json.loads(response.read().decode("utf-8"))


def test_watch_http_endpoints(watched):
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        base = "http://127.0.0.1:%d" % httpd.server_address[1]
        status, started = _call(base, "/api/files/watch/start", "POST", {"path": str(watched)})
        assert status == 200 and started["ok"] is True and started["token"]
        token = started["token"]
        (watched / "notes.txt").write_text("changed through endpoint", encoding="utf-8")
        status, polled = _call(base, "/api/files/watch?token=" + token)
        assert status == 200 and any(c["rel"] == "notes.txt" and c["kind"] == "modified" for c in polled["changes"])
        status, stopped = _call(base, "/api/files/watch/stop", "POST", {"token": token})
        assert status == 200 and stopped["stopped"] is True
    finally:
        httpd.shutdown()
        httpd.server_close()
