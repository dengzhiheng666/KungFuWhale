# -*- coding: utf-8 -*-
"""Checkpoint snapshots: creation, restore, and single/batch deletion."""
import json
import os
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

import checkpoints
import common
import server


@pytest.fixture()
def store(tmp_path, monkeypatch):
    """Return a working folder with one file; its checkpoints live inside it."""
    work = tmp_path / "work"
    work.mkdir()
    (work / "a.txt").write_text("one", encoding="utf-8")
    return work


@pytest.fixture(autouse=True)
def _settle_checkpoint_trash():
    """Let background trash cleanup finish before pytest removes the temporary tree."""
    yield
    assert checkpoints._wait_for_trash_cleanup(10)


def _make(work, label="cp"):
    return checkpoints._create_checkpoint(work, label)


def test_batch_delete_removes_only_selected(store):
    first = _make(store, "first")
    second = _make(store, "second")
    third = _make(store, "third")

    result = checkpoints._delete_checkpoints(store, [first["id"], third["id"]])

    assert result == {"deleted": [first["id"], third["id"]], "missing": []}
    assert [cp["id"] for cp in checkpoints._list_checkpoints(store)] == [second["id"]]
    folder = checkpoints.checkpoint_folder(store)
    assert not (folder / first["id"]).exists()
    assert (folder / second["id"]).is_dir()
    assert not (folder / third["id"]).exists()
    assert folder == store / ".checkpoints"
    index = json.loads((folder / "index.json").read_text(encoding="utf-8"))
    assert [cp["id"] for cp in index] == [second["id"]]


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


def test_bulk_delete_renames_to_hidden_trash_and_returns_before_cleanup(store, monkeypatch):
    first = _make(store, "first")
    second = _make(store, "second")
    release = threading.Event()
    started = threading.Event()
    real_cleanup = checkpoints._cleanup_trash_batch

    def slow_cleanup(batch, trash_root):
        started.set()
        assert release.wait(8)
        real_cleanup(batch, trash_root)

    monkeypatch.setattr(checkpoints, "_cleanup_trash_batch", slow_cleanup)
    folder = checkpoints.checkpoint_folder(store)
    trash_root = store / checkpoints.CHECKPOINT_TRASH_DIR_NAME
    t0 = time.monotonic()
    result = checkpoints._delete_checkpoints(store, [first["id"], second["id"]])
    elapsed = time.monotonic() - t0

    assert result == {"deleted": [first["id"], second["id"]], "missing": []}
    assert elapsed < 1.0
    assert checkpoints._list_checkpoints(store) == []
    assert not folder.exists()
    assert started.wait(3) and trash_root.is_dir()
    # The hidden staging tree is excluded from new snapshots and file listings.
    after = _make(store, "after")
    snapshot = folder / after["id"]
    assert not (snapshot / checkpoints.CHECKPOINT_TRASH_DIR_NAME).exists()
    assert not any(p.name == checkpoints.CHECKPOINT_TRASH_DIR_NAME for p in snapshot.rglob("*"))
    assert [cp["id"] for cp in checkpoints._list_checkpoints(store)] == [after["id"]]
    release.set()
    assert checkpoints._wait_for_trash_cleanup(10)
    assert not trash_root.exists()


def test_delete_rolls_back_already_staged_snapshots_when_a_later_rename_fails(store, monkeypatch):
    first = _make(store, "first")
    second = _make(store, "second")
    real_replace = os.replace

    def flaky_replace(src, dst):
        if str(dst).endswith(second["id"]) and checkpoints.CHECKPOINT_TRASH_DIR_NAME in str(dst):
            raise PermissionError("simulated sharing violation")
        return real_replace(src, dst)

    monkeypatch.setattr(checkpoints.os, "replace", flaky_replace)
    folder = checkpoints.checkpoint_folder(store)
    with pytest.raises(PermissionError):
        checkpoints._delete_checkpoints(store, [first["id"], second["id"]])

    assert [cp["id"] for cp in checkpoints._list_checkpoints(store)] == [second["id"], first["id"]]
    assert (folder / first["id"] / "a.txt").is_file()
    assert (folder / second["id"] / "a.txt").is_file()
    assert not (store / checkpoints.CHECKPOINT_TRASH_DIR_NAME).exists()


def test_listing_resumes_cleanup_of_stale_trash_from_an_interrupted_run(store):
    folder = checkpoints.checkpoint_folder(store, create=True)
    trash_root = store / checkpoints.CHECKPOINT_TRASH_DIR_NAME
    stale = trash_root / ("a" * 32)
    (stale / ("b" * 32)).mkdir(parents=True)
    (stale / ("b" * 32) / "big-snapshot-file.bin").write_bytes(b"x" * 1024)
    unrelated = trash_root / "not-created-by-kfw"
    unrelated.mkdir()
    (unrelated / "keep.txt").write_text("leave me", encoding="utf-8")

    assert checkpoints._list_checkpoints(store) == []
    assert checkpoints._wait_for_trash_cleanup(10)
    assert not stale.exists()
    assert unrelated.exists() and (unrelated / "keep.txt").is_file()
    assert trash_root.is_dir()
    assert folder.is_dir()  # the live checkpoint store itself is untouched


def test_uncommitted_or_recovery_trash_referenced_by_live_index_is_never_swept(store, monkeypatch):
    first = _make(store, "first")
    second = _make(store, "second")
    real_replace = os.replace
    trash_marker = checkpoints.CHECKPOINT_TRASH_DIR_NAME

    def flaky_replace(src, dst):
        # Stage the first snapshot, fail on the second move, then also fail its rollback.
        if str(dst).endswith(second["id"]) and trash_marker in str(dst):
            raise PermissionError("simulated sharing violation on second snapshot")
        if (str(dst).endswith(first["id"]) and trash_marker not in str(dst)
                and trash_marker in str(src)):
            raise PermissionError("simulated loss of access during rollback")
        return real_replace(src, dst)

    monkeypatch.setattr(checkpoints.os, "replace", flaky_replace)
    folder = checkpoints.checkpoint_folder(store)
    with pytest.raises(PermissionError):
        checkpoints._delete_checkpoints(store, [first["id"], second["id"]])

    # The index still references both snapshots; one is still in the working folder, the other
    # remains intact in the hidden staging batch for recovery. A subsequent listing must not
    # sweep that uncommitted/recovery batch.
    staged = [p for p in (store / trash_marker).iterdir() if p.is_dir()]
    assert len(staged) == 1
    assert (staged[0] / first["id"] / "a.txt").is_file()
    assert (folder / second["id"] / "a.txt").is_file()
    assert [cp["id"] for cp in checkpoints._list_checkpoints(store)] == [second["id"], first["id"]]
    assert checkpoints._wait_for_trash_cleanup(1)
    assert (staged[0] / first["id"] / "a.txt").is_file()


def test_sweep_fails_closed_when_live_index_cannot_be_read(store):
    folder = checkpoints.checkpoint_folder(store, create=True)
    (folder / "index.json").write_text("{not valid json", encoding="utf-8")
    trash_root = store / checkpoints.CHECKPOINT_TRASH_DIR_NAME
    batch = trash_root / ("c" * 32)
    (batch / ("d" * 32)).mkdir(parents=True)
    (batch / ("d" * 32) / "recovery.bin").write_bytes(b"keep")

    checkpoints._list_checkpoints(store)  # permissive listing returns [] for UI
    assert checkpoints._wait_for_trash_cleanup(1)
    assert (batch / ("d" * 32) / "recovery.bin").is_file()


def test_workspace_listing_hides_checkpoint_store_and_staged_deletions(store):
    _make(store, "visible checkpoint")
    trash_root = store / checkpoints.CHECKPOINT_TRASH_DIR_NAME
    (trash_root / "batch").mkdir(parents=True)
    (trash_root / "batch" / "file.txt").write_text("internal", encoding="utf-8")
    (store / "visible.txt").write_text("show me", encoding="utf-8")

    _abs, _parent, entries = server.list_folder(str(store))
    names = {entry["name"] for entry in entries}
    assert "visible.txt" in names
    assert checkpoints.CHECKPOINT_DIR_NAME not in names
    assert checkpoints.CHECKPOINT_TRASH_DIR_NAME not in names
    assert ".checkpoints-trash/" in (Path(__file__).resolve().parents[1] / ".gitignore").read_text(encoding="utf-8")


def test_single_delete_wrapper_and_empty_batch(store):
    cp = _make(store)

    assert checkpoints._delete_checkpoints(store, []) == {"deleted": [], "missing": []}
    checkpoints._delete_checkpoint(store, cp["id"])
    assert checkpoints._list_checkpoints(store) == []
    # The per-folder storage directory disappears with its last snapshot.
    folder = checkpoints.checkpoint_folder(store)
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


def test_delete_endpoint_returns_immediately_while_trash_cleanup_is_blocked(store, monkeypatch):
    first = _make(store, "first")
    second = _make(store, "second")
    release = threading.Event()
    started = threading.Event()
    real_cleanup = checkpoints._cleanup_trash_batch

    def blocked_cleanup(batch, trash_root):
        started.set()
        assert release.wait(8)
        real_cleanup(batch, trash_root)

    monkeypatch.setattr(checkpoints, "_cleanup_trash_batch", blocked_cleanup)
    httpd = _serve()
    try:
        base = "http://127.0.0.1:%d" % httpd.server_address[1]
        t0 = time.monotonic()
        status, data = _call(base, "/api/checkpoint/delete", "POST",
                             {"path": str(store), "ids": [first["id"], second["id"]]})
        assert status == 200 and data["ok"] is True
        assert data["deleted"] == [first["id"], second["id"]]
        assert time.monotonic() - t0 < 2.0
        assert started.wait(3)
        status, listing = _call(base, "/api/checkpoints?path=" + urllib.parse.quote(str(store)))
        assert status == 200 and listing["checkpoints"] == []
    finally:
        release.set()
        assert checkpoints._wait_for_trash_cleanup(10)
        httpd.shutdown()
        httpd.server_close()


def test_checkpoints_are_stored_inside_the_working_folder(store):
    cp = _make(store, "inside")
    folder = checkpoints.checkpoint_folder(store)
    assert folder == store / ".checkpoints"
    snapshot = folder / cp["id"]
    assert (snapshot / "a.txt").read_text(encoding="utf-8") == "one"
    assert (folder / "index.json").is_file()

    # The store is excluded from later snapshots, so it never copies itself recursively.
    (store / "b.txt").write_text("two", encoding="utf-8")
    second = _make(store, "after b")
    snap = folder / second["id"]
    assert not (snap / ".checkpoints").exists()
    assert (snap / "b.txt").read_text(encoding="utf-8") == "two"


def test_checkpoint_folder_creates_an_empty_store_on_demand(store):
    folder = checkpoints.checkpoint_folder(store, create=True)
    assert folder == store / ".checkpoints" and folder.is_dir()
    assert list(folder.iterdir()) == []
    assert checkpoints._list_checkpoints(store) == []


def test_failed_snapshot_leaves_no_partial_snapshot_or_store(store, monkeypatch):
    def boom(folder, dest):
        Path(dest).mkdir(parents=True, exist_ok=True)
        (Path(dest) / "partial.txt").write_text("partial", encoding="utf-8")
        raise OSError("No space left on device")

    monkeypatch.setattr(checkpoints, "_snapshot_folder", boom)
    with pytest.raises(OSError):
        _make(store, "will fail")
    assert not (store / ".checkpoints").exists()


def test_open_endpoint_opens_this_workspaces_checkpoint_folder(store, monkeypatch):
    opened = []
    monkeypatch.setattr(server, "open_in_file_manager", lambda path: opened.append(str(path)))
    cp = _make(store)
    httpd = _serve()
    try:
        base = "http://127.0.0.1:%d" % httpd.server_address[1]
        status, data = _call(base, "/api/checkpoint/open", "POST", {"path": str(store)})
        expected = store / ".checkpoints"
        assert status == 200
        assert data["ok"] is True
        assert Path(data["path"]) == expected
        assert expected.is_dir() and (expected / cp["id"]).is_dir()
        assert opened == [str(expected)]

        with pytest.raises(urllib.error.HTTPError) as e:
            _call(base, "/api/checkpoint/open", "POST", {"path": ""})
        assert e.value.code == 400
        with pytest.raises(urllib.error.HTTPError) as e:
            _call(base, "/api/checkpoint/open", "POST", {"path": str(store / "missing")})
        assert e.value.code == 404
        assert opened == [str(expected)]
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_open_endpoint_works_before_the_first_checkpoint_exists(store, monkeypatch):
    opened = []
    monkeypatch.setattr(server, "open_in_file_manager", lambda path: opened.append(str(path)))
    httpd = _serve()
    try:
        base = "http://127.0.0.1:%d" % httpd.server_address[1]
        status, data = _call(base, "/api/checkpoint/open", "POST", {"path": str(store)})
        expected = store / ".checkpoints"
        assert status == 200 and data["ok"] is True
        assert Path(data["path"]) == expected and expected.is_dir()
        assert opened == [str(expected)]
        assert checkpoints._list_checkpoints(store) == []
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_checkpoint_panel_has_an_open_folder_button():
    html = (Path(__file__).resolve().parents[1] / "index.html").read_text(encoding="utf-8")
    assert 'id="checkpointOpenBtn"' in html
    assert 'href="#icon-folder-open"' in html
    assert 'data-i18n-title="checkpoint.openFolder"' in html
    assert 'checkpointOpenBtn.addEventListener("click", openCheckpointFolder)' in html
    assert 'checkpointOpenBtn.disabled = !hasFolder;' in html
    assert '"/api/checkpoint/open"' in html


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


def _find_chrome():
    candidates = [
        os.environ.get("CHROME_PATH", ""),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    return next((path for path in candidates if path and Path(path).is_file()), None)


def test_checkpoint_ui_select_all_and_delete_all(monkeypatch, tmp_path):
    node = shutil.which("node")
    chrome = _find_chrome()
    if not node or not chrome:
        pytest.skip("Node.js and Chrome/Chromium are required for the bulk-delete UI regression")
    work = tmp_path / "work"
    work.mkdir()
    (work / "a.txt").write_text("one", encoding="utf-8")
    for i in range(3):
        _make(work, "bulk-%d" % i)
    monkeypatch.setattr(server, "CHAT_HISTORY_FILE", tmp_path / "isolated-chat-history.json")
    monkeypatch.setattr(common, "MEMORY_FILE", tmp_path / "isolated-memory.json")
    common.set_remembered_folder(str(work))
    monkeypatch.setattr(server.Handler, "log_message", lambda *args, **kwargs: None)
    httpd = _serve()
    result_path = tmp_path / "bulk-ui.json"
    js_path = tmp_path / "bulk-ui.cjs"
    template = r"""
const fs = require('fs');
const { chromium } = require(__PW__);
(async () => {
  const browser = await chromium.launch({ headless: true, executablePath: __CHROME__ });
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
  await context.addInitScript(() => {
    localStorage.setItem('llm-chat-tour-disabled', '1');
    window.__deleteGate = new Promise((resolve) => { window.__releaseDelete = resolve; });
    const realFetch = window.fetch.bind(window);
    window.fetch = async (input, init) => {
      const url = typeof input === 'string' ? input : (input && input.url) || '';
      if (url.includes('/api/checkpoint/delete')) {
        window.__deleteStarted = true;
        await window.__deleteGate;
        return realFetch(input, init);
      }
      if (url.includes('/api/chat-history')) {
        const method = String((init && init.method) || 'GET').toUpperCase();
        return new Response(JSON.stringify(method === 'POST' ? { ok: true } : { ok: true, history: null }),
          { status: 200, headers: { 'Content-Type': 'application/json' } });
      }
      return realFetch(input, init);
    };
  });
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push('pageerror: ' + e.message));
  page.on('console', (m) => { if (m.type() === 'error') errors.push('console: ' + m.text()); });
  await page.goto(__BASE__, { waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(1300);
  for (let i = 0; i < 4; i++) {
    for (const sel of ['#welcomeStart', '#folderIntroSkip', '#folderIntroClose', '#tourSkip', '#keyModalClose', '#setupSkip']) {
      const el = page.locator(sel);
      if (await el.isVisible().catch(() => false)) { await el.click().catch(() => {}); await page.waitForTimeout(220); }
    }
  }
  await page.waitForFunction(() => document.querySelectorAll('.checkpoint-item').length === 3, null, { timeout: 8000 });
  const out = { errors };
  out.initialCount = await page.locator('.checkpoint-item').count();
  await page.locator('#checkpointSelectBtn').click();
  await page.locator('#checkpointSelectAll').check();
  out.selectedText = await page.locator('#checkpointBulkCount').textContent();
  out.bulkVisible = await page.locator('#checkpointBulk').isVisible();
  out.deleteDisabled = await page.locator('#checkpointBulkDelete').isDisabled();
  await page.locator('#checkpointBulkDelete').click();
  await page.locator('#confirmOk').click();
  await page.waitForFunction(() => window.__deleteStarted === true, null, { timeout: 4000 });
  out.busy = await page.evaluate(() => ({
    bulkText: document.getElementById('checkpointBulkDelete').textContent,
    bulkDisabled: document.getElementById('checkpointBulkDelete').disabled,
    selectAllDisabled: document.getElementById('checkpointSelectAll').disabled,
    cancelDisabled: document.getElementById('checkpointBulkCancel').disabled,
    selectModeDisabled: document.getElementById('checkpointSelectBtn').disabled,
    addDisabled: document.getElementById('checkpointAddBtn').disabled,
    rowControlsDisabled: [...document.querySelectorAll('.checkpoint-item input, .checkpoint-item button')].every((el) => el.disabled),
    panelBusy: document.getElementById('checkpointPanel').getAttribute('aria-busy'),
    panelDeleting: document.getElementById('checkpointPanel').classList.contains('deleting'),
  }));
  await page.evaluate(() => window.__releaseDelete());
  await page.waitForFunction(() => document.querySelectorAll('.checkpoint-item').length === 0, null, { timeout: 8000 });
  await page.waitForTimeout(250);
  out.after = await page.evaluate(() => ({
    count: document.querySelectorAll('.checkpoint-item').length,
    emptyText: document.querySelector('.checkpoint-empty')?.textContent || '',
    bulkHidden: document.getElementById('checkpointBulk').hidden,
    countBadgeHidden: document.getElementById('checkpointCount').hidden,
  }));
  out.toast = await page.locator('.toast').last().textContent().catch(() => '');
  out.errors = errors;
  fs.writeFileSync(__RESULT__, JSON.stringify(out, null, 2), 'utf8');
  await browser.close();
})().catch((e) => { console.error(e && e.stack || e); process.exit(1); });
"""
    script = (template.replace("__PW__", json.dumps(str(Path(__file__).resolve().parents[1] / "node_modules" / "playwright-core")))
              .replace("__BASE__", json.dumps("http://127.0.0.1:%d" % httpd.server_address[1]))
              .replace("__CHROME__", json.dumps(chrome)).replace("__RESULT__", json.dumps(str(result_path))))
    js_path.write_text(script, encoding="utf-8")
    try:
        proc = subprocess.run([node, str(js_path)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
        assert proc.returncode == 0, proc.stderr[-3000:]
        data = json.loads(result_path.read_text(encoding="utf-8"))
        assert data["errors"] == []
        assert data["initialCount"] == 3
        assert data["bulkVisible"] is True
        assert data["deleteDisabled"] is False
        assert data["selectedText"] == "已选 3 项"
        assert data["busy"]["bulkText"] == "正在删除…"
        assert data["busy"]["bulkDisabled"] is True
        assert data["busy"]["selectAllDisabled"] is True
        assert data["busy"]["cancelDisabled"] is True
        assert data["busy"]["selectModeDisabled"] is True
        assert data["busy"]["addDisabled"] is True
        assert data["busy"]["rowControlsDisabled"] is True
        assert data["busy"]["panelBusy"] == "true"
        assert data["busy"]["panelDeleting"] is True
        assert data["after"]["count"] == 0
        assert data["after"]["bulkHidden"] is True
        assert data["after"]["countBadgeHidden"] is True
        assert "已移除 3 个检查点" in data["toast"]
        assert checkpoints._list_checkpoints(work) == []
    finally:
        httpd.shutdown()
        httpd.server_close()
        assert checkpoints._wait_for_trash_cleanup(10)
