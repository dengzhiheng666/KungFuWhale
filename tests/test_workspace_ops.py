# -*- coding: utf-8 -*-
"""Coding Studio explorer context-menu operations: safe paths, rename, create, delete, reveal."""
import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

import server
import workspace_ops
from workspace_ops import WorkspaceOpError


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    root = tmp_path / "workspace"
    root.mkdir()
    (root / "notes.txt").write_text("hello", encoding="utf-8")
    (root / "src").mkdir()
    (root / "src" / "main.py").write_text("print('hi')\n", encoding="utf-8")
    monkeypatch.setattr(workspace_ops, "TRASH_ROOT", tmp_path / "app-trash")
    monkeypatch.setattr(workspace_ops, "_send_to_recycle_bin", lambda path: False)
    return root


def _expect_error(code, func, *args, **kwargs):
    with pytest.raises(WorkspaceOpError) as caught:
        func(*args, **kwargs)
    assert caught.value.code == code
    return caught.value


def test_create_file_and_folder_inside_workspace(workspace):
    created_file = workspace_ops.perform_action({
        "action": "create", "root": str(workspace), "parent": str(workspace),
        "kind": "file", "name": "  todo.md  ",
    })
    assert created_file["ok"] is True and created_file["name"] == "todo.md"
    assert Path(created_file["path"]).read_text(encoding="utf-8") == ""

    created_folder = workspace_ops.create_entry(str(workspace), str(workspace / "src"), "folder", "新建文件夹")
    assert Path(created_folder["path"]).is_dir()
    assert created_folder["parent"] == str((workspace / "src").resolve())

    conflict = _expect_error("conflict", workspace_ops.create_entry, str(workspace), str(workspace), "folder", "src")
    assert conflict.status == 409
    _expect_error("not_folder", workspace_ops.create_entry, str(workspace), str(workspace / "notes.txt"), "file", "x.txt")
    _expect_error("invalid_request", workspace_ops.create_entry, str(workspace), str(workspace), "symlink", "x")


@pytest.mark.parametrize("bad_name", ["", "   ", ".", "..", "a/b", "a\\b", "a:b", "a?b", "a*b", "bad.", "CON", "con.txt", "LPT1.log"])
def test_names_that_could_escape_or_break_windows_are_rejected(workspace, bad_name):
    _expect_error("invalid_name", workspace_ops.validate_name, bad_name)
    _expect_error("invalid_name", workspace_ops.create_entry, str(workspace), str(workspace), "file", bad_name)
    assert sorted(p.name for p in workspace.iterdir()) == ["notes.txt", "src"]


def test_create_and_rename_cannot_escape_the_working_folder(workspace, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("secret", encoding="utf-8")

    assert _expect_error("outside_root", workspace_ops.rename_entry, str(workspace), str(outside / "secret.txt"), "x.txt").status == 403
    assert _expect_error("outside_root", workspace_ops.delete_entry, str(workspace), str(outside / "secret.txt")).status == 403
    assert _expect_error("outside_root", workspace_ops.reveal_entry, str(workspace), str(outside)).status == 403
    assert _expect_error("outside_root", workspace_ops.create_entry, str(workspace), str(outside), "file", "new.txt").status == 403
    assert (outside / "secret.txt").read_text(encoding="utf-8") == "secret"

    # The working folder itself is a boundary, not a rename/delete target.
    _expect_error("root_protected", workspace_ops.rename_entry, str(workspace), str(workspace), "renamed")
    _expect_error("root_protected", workspace_ops.delete_entry, str(workspace), str(workspace))
    assert workspace.is_dir()


def test_rename_file_and_folder_and_validate_destination(workspace):
    renamed = workspace_ops.rename_entry(str(workspace), str(workspace / "notes.txt"), "readme.md")
    assert renamed["ok"] is True and renamed["name"] == "readme.md"
    assert not (workspace / "notes.txt").exists()
    assert (workspace / "readme.md").read_text(encoding="utf-8") == "hello"

    folder = workspace_ops.rename_entry(str(workspace), str(workspace / "src"), "source")
    assert Path(folder["path"]).is_dir()
    assert (workspace / "source" / "main.py").is_file()

    _expect_error("conflict", workspace_ops.rename_entry, str(workspace), str(workspace / "readme.md"), "source")
    _expect_error("not_found", workspace_ops.rename_entry, str(workspace), str(workspace / "missing.txt"), "x.txt")
    same = workspace_ops.rename_entry(str(workspace), str(workspace / "readme.md"), "readme.md")
    assert same["ok"] is True and same.get("unchanged") is True


def test_delete_moves_to_app_trash_when_recycle_bin_unavailable(workspace):
    target = workspace / "src"
    result = workspace_ops.delete_entry(str(workspace), str(target))
    assert result["ok"] is True and result["trash"] == "app-trash" and result["recovered"] is True
    assert not target.exists()
    trashed = Path(result["trash_path"])
    assert trashed.is_dir() and trashed.name.endswith("src")
    assert (trashed / "main.py").read_text(encoding="utf-8") == "print('hi')\n"


def test_delete_uses_recycle_bin_when_available(workspace, monkeypatch):
    calls = []
    target = workspace / "notes.txt"

    def fake_recycle(path):
        calls.append(Path(path))
        Path(path).unlink()
        return True

    monkeypatch.setattr(workspace_ops, "_send_to_recycle_bin", fake_recycle)
    result = workspace_ops.delete_entry(str(workspace), str(target))
    assert result["trash"] == "recycle-bin" and result["recovered"] is True
    assert calls == [target.resolve()]
    assert not target.exists()
    assert not workspace_ops.TRASH_ROOT.exists()


def test_reveal_dispatches_to_file_manager_without_launching_in_tests(workspace, monkeypatch):
    calls = []
    monkeypatch.setattr(workspace_ops, "_reveal_in_file_manager", lambda path, is_dir: calls.append((path, is_dir)))
    folder = workspace_ops.reveal_entry(str(workspace), str(workspace / "src"))
    file = workspace_ops.reveal_entry(str(workspace), str(workspace / "notes.txt"))
    root = workspace_ops.reveal_entry(str(workspace), str(workspace))
    assert calls == [(str((workspace / "src").resolve()), True), (str((workspace / "notes.txt").resolve()), False),
                     (str(workspace.resolve()), True)]
    assert folder["is_dir"] is True and file["is_dir"] is False and root["path"] == str(workspace.resolve())


def test_perform_action_rejects_unknown_payloads(workspace):
    _expect_error("unknown_action", workspace_ops.perform_action, {"action": "chmod", "root": str(workspace)})
    _expect_error("invalid_request", workspace_ops.perform_action, ["not", "an", "object"])
    _expect_error("missing_path", workspace_ops.perform_action, {"action": "reveal", "root": ""})


def _call(base, path, method="POST", body=None):
    data = None if body is None else json.dumps(body).encode("utf-8")
    headers = {"Content-Type": "application/json"} if body is not None else {}
    request = urllib.request.Request(base + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


def test_file_operation_http_endpoint(workspace, monkeypatch):
    called = []
    monkeypatch.setattr(workspace_ops, "_reveal_in_file_manager", lambda path, is_dir: called.append((path, is_dir)))
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    httpd.daemon_threads = True
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        base = "http://127.0.0.1:%d" % httpd.server_address[1]
        status, data = _call(base, "/api/files/op", body={"action": "rename", "root": str(workspace),
                                                           "path": str(workspace / "notes.txt"), "name": "notes2.txt"})
        assert status == 200 and data["ok"] is True and data["name"] == "notes2.txt"
        assert (workspace / "notes2.txt").exists()

        status, data = _call(base, "/api/files/op", body={"action": "reveal", "root": str(workspace),
                                                           "path": str(workspace / "src")})
        assert status == 200 and data["ok"] is True and called and called[-1][1] is True

        status, data = _call(base, "/api/files/op", body={"action": "rename", "root": str(workspace),
                                                           "path": str(workspace / "notes2.txt"), "name": "src"})
        assert status == 409 and data["ok"] is False and data["code"] == "conflict"
        status, data = _call(base, "/api/files/op", body={"action": "delete", "root": str(workspace),
                                                           "path": str(workspace / "src"), "name": "irrelevant"})
        assert status == 200 and data["trash"] == "app-trash"
        assert not (workspace / "src").exists()
    finally:
        httpd.shutdown()
        httpd.server_close()
