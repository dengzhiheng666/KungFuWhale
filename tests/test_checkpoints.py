# -*- coding: utf-8 -*-
"""Checkpoint snapshots: creation, restore, and single/batch deletion."""
import json
import threading
import urllib.error
import urllib.parse
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

import checkpoints
import server


@pytest.fixture()
def store(tmp_path, monkeypatch):
    """Point the checkpoint store at a tmp dir and return a working folder with one file."""
    root = tmp_path / "checkpoints"
    monkeypatch.setattr(checkpoints, "CHECKPOINT_ROOT", root)
    monkeypatch.setattr(checkpoints, "CHECKPOINT_INDEX_FILE", root / "index.json")
    work = tmp_path / "work"
    work.mkdir()
    (work / "a.txt").write_text("one", encoding="utf-8")
    return work


def _make(work, label="cp"):
    return checkpoints._create_checkpoint(work, label)


def test_batch_delete_removes_only_selected(store):
    first = _make(store, "first")
    second = _make(store, "second")
    third = _make(store, "third")

    result = checkpoints._delete_checkpoints(store, [first["id"], third["id"]])

    assert result == {"deleted": [first["id"], third["id"]], "missing": []}
    assert [cp["id"] for cp in checkpoints._list_checkpoints(store)] == [second["id"]]
    folder = checkpoints.CHECKPOINT_ROOT / checkpoints._checkpoint_folder_hash(store)
    assert not (folder / first["id"]).exists()
    assert (folder / second["id"]).is_dir()
    assert not (folder / third["id"]).exists()
    index = json.loads(checkpoints.CHECKPOINT_INDEX_FILE.read_text(encoding="utf-8"))
    assert [cp["id"] for cp in index[checkpoints._norm_folder(store)]] == [second["id"]]


def test_batch_delete_dedupes_and_reports_unknown_ids(store):
    cp = _make(store)
    unknown = "0" * 32

    result = checkpoints._delete_checkpoints(store, [cp["id"], cp["id"], unknown, "../../outside"])

    assert result["deleted"] == [cp["id"]]
    assert result["missing"] == [unknown, "../../outside"]
    assert checkpoints._list_checkpoints(store) == []


def test_delete_never_escapes_the_checkpoint_store(store, tmp_path):
    victim = tmp_path / "victim"
    victim.mkdir()
    (victim / "keep.txt").write_text("keep", encoding="utf-8")

    result = checkpoints._delete_checkpoints(store, ["../" * 6 + "victim"])

    assert result["deleted"] == []
    assert result["missing"] == ["../" * 6 + "victim"]
    assert (victim / "keep.txt").read_text(encoding="utf-8") == "keep"


def test_delete_is_scoped_to_the_folder(store, tmp_path):
    other = tmp_path / "other"
    other.mkdir()
    other_cp = _make(other)

    result = checkpoints._delete_checkpoints(store, [other_cp["id"]])

    assert result == {"deleted": [], "missing": [other_cp["id"]]}
    assert [cp["id"] for cp in checkpoints._list_checkpoints(other)] == [other_cp["id"]]


def test_single_delete_wrapper_and_empty_batch(store):
    cp = _make(store)

    assert checkpoints._delete_checkpoints(store, []) == {"deleted": [], "missing": []}
    checkpoints._delete_checkpoint(store, cp["id"])
    assert checkpoints._list_checkpoints(store) == []
    # The per-folder storage directory disappears with its last snapshot.
    folder = checkpoints.CHECKPOINT_ROOT / checkpoints._checkpoint_folder_hash(store)
    assert not folder.exists()


def test_restore_rejects_unknown_or_forged_ids(store):
    with pytest.raises(FileNotFoundError):
        checkpoints._restore_checkpoint(store, "../../work")
    with pytest.raises(FileNotFoundError):
        checkpoints._restore_checkpoint(store, "0" * 32)


def test_create_list_restore_roundtrip(store):
    cp = _make(store, "before edits")
    (store / "a.txt").write_text("changed", encoding="utf-8")
    (store / "b.txt").write_text("new", encoding="utf-8")

    assert [c["id"] for c in checkpoints._list_checkpoints(store)] == [cp["id"]]
    checkpoints._restore_checkpoint(store, cp["id"])

    assert (store / "a.txt").read_text(encoding="utf-8") == "one"
    assert not (store / "b.txt").exists()


def _serve():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def _call(base, path, method="GET", body=None):
    data = None
    headers = {}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(base + path, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=10) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def test_delete_endpoint_accepts_ids_and_legacy_id(store):
    first = _make(store, "first")
    second = _make(store, "second")
    httpd = _serve()
    try:
        base = "http://127.0.0.1:%d" % httpd.server_address[1]

        status, data = _call(base, "/api/checkpoint/delete", "POST",
                             {"path": str(store), "ids": [first["id"]]})
        assert status == 200
        assert data["ok"] is True
        assert data["deleted"] == [first["id"]]
        assert data["missing"] == []

        status, data = _call(base, "/api/checkpoint/delete", "POST",
                             {"path": str(store), "id": second["id"]})
        assert status == 200
        assert data["deleted"] == [second["id"]]

        status, data = _call(base, "/api/checkpoints?path=" + urllib.parse.quote(str(store)))
        assert status == 200
        assert data["checkpoints"] == []
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_delete_endpoint_rejects_empty_and_oversized_selection(store):
    httpd = _serve()
    try:
        base = "http://127.0.0.1:%d" % httpd.server_address[1]
        with pytest.raises(urllib.error.HTTPError) as e:
            _call(base, "/api/checkpoint/delete", "POST", {"path": str(store), "ids": []})
        assert e.value.code == 400
        with pytest.raises(urllib.error.HTTPError) as e:
            _call(base, "/api/checkpoint/delete", "POST",
                  {"path": str(store), "ids": ["0" * 32] * 501})
        assert e.value.code == 400
    finally:
        httpd.shutdown()
        httpd.server_close()
