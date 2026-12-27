# -*- coding: utf-8 -*-
"""Auto-checkpoint switch: persisted setting, Agent gating, HTTP API, and checkpoint-panel UI."""
import json
import os
import shutil
import subprocess
import threading
import urllib.error
import urllib.parse
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

import pytest

import agent
import app
import checkpoints
import common
import config
import server

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def isolated_memory(tmp_path, monkeypatch):
    """Isolate the persistent runtime memory used by the auto-checkpoint switch."""
    memory = tmp_path / "memory.json"
    monkeypatch.setattr(common, "MEMORY_FILE", memory)
    monkeypatch.setattr(common, "_auto_checkpoint_enabled", None)
    return memory


@pytest.fixture
def api_base(isolated_memory):
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        yield "http://127.0.0.1:%d" % httpd.server_address[1], isolated_memory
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


# ------------------------- Persistent setting -------------------------

def test_auto_checkpoint_defaults_on_and_persists_off_across_restart(isolated_memory, monkeypatch):
    assert config.AUTO_CHECKPOINT_ENABLED is True
    assert common.get_auto_checkpoint_enabled() is True

    common.set_remembered_folder("D:/workspace")
    common.set_auto_checkpoint_enabled(False)
    assert json.loads(isolated_memory.read_text(encoding="utf-8")) == {
        "folder": "D:/workspace",
        "auto_checkpoint_enabled": False,
    }

    # Simulate a fresh process: the remembered choice, not the default, must be loaded.
    monkeypatch.setattr(common, "_auto_checkpoint_enabled", None)
    assert common.get_auto_checkpoint_enabled() is False
    assert common.get_remembered_folder() == "D:/workspace"

    # Saving the folder later must keep the auto-checkpoint preference.
    common.set_remembered_folder("E:/other")
    assert json.loads(isolated_memory.read_text(encoding="utf-8")) == {
        "folder": "E:/other",
        "auto_checkpoint_enabled": False,
    }

    common.set_auto_checkpoint_enabled(True)
    assert json.loads(isolated_memory.read_text(encoding="utf-8"))["auto_checkpoint_enabled"] is True


def test_auto_checkpoint_env_default_only_applies_without_a_saved_choice(isolated_memory, monkeypatch):
    monkeypatch.setattr(config, "AUTO_CHECKPOINT_ENABLED", False)
    assert common.get_auto_checkpoint_enabled() is False

    common.set_auto_checkpoint_enabled(True)
    monkeypatch.setattr(common, "_auto_checkpoint_enabled", None)
    assert common.get_auto_checkpoint_enabled() is True

    # A malformed stored value falls back to the configured default instead of enabling silently.
    isolated_memory.write_text(json.dumps({"auto_checkpoint_enabled": "no"}), encoding="utf-8")
    monkeypatch.setattr(common, "_auto_checkpoint_enabled", None)
    assert common.get_auto_checkpoint_enabled() is False


# ------------------------- Settings HTTP API -------------------------

def test_settings_api_exposes_and_updates_auto_checkpoint_switch(api_base):
    base, memory = api_base

    status, data = _call(base, "/api/settings")
    assert status == 200 and data["ok"] is True
    assert data["auto_checkpoint_enabled"] is True

    status, data = _call(base, "/api/settings", "POST", {"auto_checkpoint_enabled": False})
    assert status == 200 and data["ok"] is True
    assert data["auto_checkpoint_enabled"] is False
    assert common.get_auto_checkpoint_enabled() is False
    assert json.loads(memory.read_text(encoding="utf-8"))["auto_checkpoint_enabled"] is False

    status, data = _call(base, "/api/settings")
    assert status == 200 and data["auto_checkpoint_enabled"] is False

    for invalid in ("false", 0, 1, None, []):
        status, data = _call(base, "/api/settings", "POST", {"auto_checkpoint_enabled": invalid})
        assert status == 400
        assert data["ok"] is False
        assert "auto_checkpoint_enabled must be true or false" in data["error"]
        assert common.get_auto_checkpoint_enabled() is False

    status, data = _call(base, "/api/settings", "POST", {"auto_checkpoint_enabled": True})
    assert status == 200 and data["auto_checkpoint_enabled"] is True
    assert common.get_auto_checkpoint_enabled() is True


def test_settings_validation_prevents_partial_update_when_auto_checkpoint_is_invalid(api_base):
    base, _memory = api_base
    old_enabled = common.get_read_limit_enabled()
    old_limit = common.get_read_limit()
    try:
        common.set_read_limit_enabled(True)
        before = common.get_read_limit_enabled()

        status, data = _call(base, "/api/settings", "POST", {
            "read_limit_enabled": not before,
            "auto_checkpoint_enabled": "off",
        })
        assert status == 400 and data["ok"] is False
        assert common.get_read_limit_enabled() is before
        assert common.get_read_limit() == old_limit
    finally:
        common.set_read_limit_enabled(old_enabled)


# ------------------------- Agent behavior -------------------------

class FakeWfile:
    def __init__(self):
        self.chunks = []

    def write(self, data):
        self.chunks.append(data)

    def flush(self):
        pass


class FakeClient:
    def __init__(self, streams):
        self.streams = iter(streams)
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **_kwargs):
        return next(self.streams)


def _chunk(delta=None, finish_reason=None):
    choices = []
    if delta is not None or finish_reason is not None:
        choices = [SimpleNamespace(delta=delta, finish_reason=finish_reason)]
    return SimpleNamespace(choices=choices, usage=None)


def _write_tool_chunk(filename, content):
    arguments = json.dumps({"path": filename, "content": content})
    return _chunk(delta=SimpleNamespace(
        content=None, reasoning_content=None, reasoning=None,
        tool_calls=[SimpleNamespace(
            index=0, id="call_auto_checkpoint",
            function=SimpleNamespace(name="write_file", arguments=arguments),
        )],
    ))


def _run_write_agent(work, monkeypatch, filename, content):
    events = []

    def fake_sse(_wfile, obj):
        events.append(obj)

    monkeypatch.setattr(app, "sse", fake_sse)
    monkeypatch.setattr(agent.session, "save_session", lambda *_args, **_kwargs: None)
    streams = [
        [
            _write_tool_chunk(filename, content),
            _chunk(finish_reason="tool_calls"),
        ],
        [
            _chunk(delta=SimpleNamespace(
                content="Done", reasoning_content=None, reasoning=None, tool_calls=None)),
            _chunk(finish_reason="stop"),
        ],
    ]
    agent.run_agent(
        FakeWfile(), FakeClient(streams), dict(config.BACKENDS["deepseek"]),
        [{"role": "user", "content": "create a file"}],
        2000, 0.2, 0.95, str(work), enable_thinking=True, mode="agent",
    )
    return events


@pytest.fixture
def auto_work(tmp_path, isolated_memory, monkeypatch):
    work = tmp_path / "work"
    work.mkdir()
    (work / "a.txt").write_text("one", encoding="utf-8")
    monkeypatch.setattr(common, "_auto_checkpoint_enabled", True)
    yield work
    assert checkpoints._wait_for_trash_cleanup(10)


def test_agent_auto_creates_checkpoint_before_first_write_by_default(auto_work, monkeypatch):
    events = _run_write_agent(auto_work, monkeypatch, "created.txt", "hello")

    assert (auto_work / "created.txt").read_text(encoding="utf-8") == "hello"
    cps = checkpoints._list_checkpoints(auto_work)
    assert len(cps) == 1 and cps[0]["auto"] is True
    checkpoint_events = [event for event in events if event.get("type") == "checkpoint"]
    assert len(checkpoint_events) == 1
    assert checkpoint_events[0]["checkpoint"]["id"] == cps[0]["id"]
    assert not any(event.get("type") == "checkpoint_error" for event in events)

    snapshot = checkpoints.checkpoint_folder(auto_work) / cps[0]["id"]
    assert (snapshot / "a.txt").read_text(encoding="utf-8") == "one"
    assert not (snapshot / "created.txt").exists()


def test_agent_skips_auto_checkpoint_when_switch_is_off_but_manual_still_works(auto_work, monkeypatch):
    common.set_auto_checkpoint_enabled(False)
    events = _run_write_agent(auto_work, monkeypatch, "created.txt", "hello")

    assert (auto_work / "created.txt").read_text(encoding="utf-8") == "hello"
    assert checkpoints._list_checkpoints(auto_work) == []
    assert not (auto_work / checkpoints.CHECKPOINT_DIR_NAME).exists()
    assert not any(event.get("type") in ("checkpoint", "checkpoint_error") for event in events)

    manual = checkpoints._create_checkpoint(auto_work, "manual snapshot")
    assert manual["auto"] is False
    assert [cp["id"] for cp in checkpoints._list_checkpoints(auto_work)] == [manual["id"]]


def test_reenabling_auto_checkpoint_takes_effect_for_the_next_agent_run(auto_work, monkeypatch):
    common.set_auto_checkpoint_enabled(False)
    _run_write_agent(auto_work, monkeypatch, "first.txt", "first")
    assert checkpoints._list_checkpoints(auto_work) == []

    common.set_auto_checkpoint_enabled(True)
    events = _run_write_agent(auto_work, monkeypatch, "second.txt", "second")

    cps = checkpoints._list_checkpoints(auto_work)
    assert len(cps) == 1 and cps[0]["auto"] is True
    snapshot = checkpoints.checkpoint_folder(auto_work) / cps[0]["id"]
    assert (snapshot / "a.txt").is_file()
    assert (snapshot / "first.txt").is_file()
    assert not (snapshot / "second.txt").exists()
    assert sum(event.get("type") == "checkpoint" for event in events) == 1


# ------------------------- Checkpoint-panel UI -------------------------

def test_checkpoint_panel_has_auto_save_switch_wiring_and_bilingual_copy():
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    assert 'id="checkpointAutoEnabled"' in html
    assert 'id="checkpointAutoState"' in html
    assert 'checkpointAutoEnabled.addEventListener("change", pushAutoCheckpointEnabled)' in html
    assert "auto_checkpoint_enabled: wanted" in html
    for key in ("checkpoint.autoSave", "checkpoint.autoSaveHint", "checkpoint.autoSaveOn",
                "checkpoint.autoSaveOff", "checkpoint.autoSaveTitle", "checkpoint.autoSaveSaveFail",
                "checkpoint.emptyAutoOff"):
        assert html.count('"%s"' % key) >= 2, key
    assert '"checkpoint.autoSave": { en: "Auto-save" }' in html
    assert '"checkpoint.autoSave": "自动保存"' in html


def _find_chrome():
    candidates = [
        os.environ.get("CHROME_PATH", ""),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    return next((path for path in candidates if path and Path(path).is_file()), None)


def test_checkpoint_ui_auto_save_switch_persists_and_manual_create_still_works(
        monkeypatch, tmp_path, isolated_memory):
    node = shutil.which("node")
    chrome = _find_chrome()
    if not node or not chrome:
        pytest.skip("Node.js and Chrome/Chromium are required for the auto-checkpoint UI regression")

    work = tmp_path / "work"
    work.mkdir()
    (work / "a.txt").write_text("one", encoding="utf-8")
    monkeypatch.setattr(server, "CHAT_HISTORY_FILE", tmp_path / "isolated-chat-history.json")
    common.set_remembered_folder(str(work))
    common.set_auto_checkpoint_enabled(True)
    monkeypatch.setattr(server.Handler, "log_message", lambda *args, **kwargs: None)

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d" % httpd.server_address[1]
    result_path = tmp_path / "auto-checkpoint-ui.json"
    js_path = tmp_path / "auto-checkpoint-ui.cjs"
    template = r"""
const fs = require('fs');
const { chromium } = require(__PW__);
(async () => {
  const browser = await chromium.launch({ headless: true, executablePath: __CHROME__ });
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
  await context.addInitScript(() => {
    localStorage.setItem('llm-chat-tour-disabled', '1');
    localStorage.setItem('llm-chat-lang', 'zh');
    const realFetch = window.fetch.bind(window);
    window.fetch = async (input, init) => {
      const url = typeof input === 'string' ? input : (input && input.url) || '';
      if (url.includes('/api/chat-history')) {
        const method = String((init && init.method) || 'GET').toUpperCase();
        return new Response(JSON.stringify(method === 'POST' ? { ok: true } : { ok: true, history: null }),
          { status: 200, headers: { 'Content-Type': 'application/json' } });
      }
      if (url.includes('/api/files/watch')) {
        return new Response(JSON.stringify({ ok: true, changed: false, entries: [] }),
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
  await page.waitForSelector('#checkpointAutoToggle', { state: 'visible', timeout: 8000 });
  const snapshot = () => page.evaluate(() => ({
    checked: document.getElementById('checkpointAutoEnabled').checked,
    disabled: document.getElementById('checkpointAutoEnabled').disabled,
    state: document.getElementById('checkpointAutoState').textContent,
    title: document.getElementById('checkpointAutoToggle').title,
    ariaLabel: document.getElementById('checkpointAutoEnabled').getAttribute('aria-label'),
    offClass: document.getElementById('checkpointAutoToggle').classList.contains('off'),
    emptyText: document.querySelector('.checkpoint-empty')?.textContent || '',
    count: document.querySelectorAll('.checkpoint-item').length,
    autoBadges: document.querySelectorAll('.checkpoint-badge').length,
  }));
  const out = { errors };
  out.initial = await snapshot();
  out.box = await page.locator('#checkpointAutoToggle').boundingBox();

  await page.locator('#checkpointAutoToggle').click();
  await page.waitForFunction(() => document.getElementById('checkpointAutoState').textContent === '关'
    && !document.getElementById('checkpointAutoEnabled').disabled, null, { timeout: 5000 });
  out.off = await snapshot();
  out.offServer = await page.evaluate(() => fetch('/api/settings').then((r) => r.json()).then((d) => d.auto_checkpoint_enabled));

  await page.reload({ waitUntil: 'domcontentloaded' });
  await page.waitForFunction(() => document.getElementById('checkpointAutoState').textContent === '关'
    && !document.getElementById('checkpointAutoEnabled').disabled, null, { timeout: 8000 });
  out.afterReload = await snapshot();
  out.afterReloadServer = await page.evaluate(() => fetch('/api/settings').then((r) => r.json()).then((d) => d.auto_checkpoint_enabled));

  await page.locator('#checkpointAddBtn').click();
  await page.waitForFunction(() => document.querySelectorAll('.checkpoint-item').length === 1, null, { timeout: 8000 });
  out.afterManualCreate = await snapshot();

  // Localization swaps the dynamic state text while keeping the persisted off state.
  await page.evaluate(() => document.getElementById('railLang').click());
  await page.waitForFunction(() => document.getElementById('checkpointAutoState').textContent === 'Off', null, { timeout: 5000 });
  out.english = await page.evaluate(() => ({
    checked: document.getElementById('checkpointAutoEnabled').checked,
    state: document.getElementById('checkpointAutoState').textContent,
    title: document.getElementById('checkpointAutoToggle').title,
    ariaLabel: document.getElementById('checkpointAutoEnabled').getAttribute('aria-label'),
    hint: document.querySelector('.checkpoint-auto-hint').textContent,
  }));

  // A failed save must roll the optimistic switch back and surface an error.
  await page.route('**/api/settings', async (route) => {
    const req = route.request();
    if (req.method() === 'POST' && (req.postData() || '').includes('auto_checkpoint_enabled')) {
      await route.fulfill({ status: 200, contentType: 'application/json',
        body: JSON.stringify({ ok: false, error: 'simulated failure' }) });
    } else {
      await route.continue();
    }
  });
  await page.locator('#checkpointAutoToggle').click();
  await page.waitForFunction(() => document.getElementById('checkpointAutoState').textContent === 'Off'
    && !document.getElementById('checkpointAutoEnabled').disabled, null, { timeout: 5000 });
  out.afterFailedToggle = await snapshot();
  out.afterFailedToggleServer = await page.evaluate(() => fetch('/api/settings').then((r) => r.json()).then((d) => d.auto_checkpoint_enabled));
  out.errorToast = await page.locator('.toast').last().textContent().catch(() => '');
  await page.unroute('**/api/settings');

  // Retrying after the error succeeds and the server returns to enabled.
  await page.locator('#checkpointAutoToggle').click();
  await page.waitForFunction(() => document.getElementById('checkpointAutoState').textContent === 'On'
    && !document.getElementById('checkpointAutoEnabled').disabled, null, { timeout: 5000 });
  out.reenabled = await snapshot();
  out.reenabledServer = await page.evaluate(() => fetch('/api/settings').then((r) => r.json()).then((d) => d.auto_checkpoint_enabled));

  out.errors = errors;
  fs.writeFileSync(__RESULT__, JSON.stringify(out, null, 2), 'utf8');
  await browser.close();
})().catch((e) => { console.error(e && e.stack || e); process.exit(1); });
"""
    script = (template.replace("__PW__", json.dumps(str(ROOT / "node_modules" / "playwright-core")))
              .replace("__BASE__", json.dumps(base))
              .replace("__CHROME__", json.dumps(chrome))
              .replace("__RESULT__", json.dumps(str(result_path))))
    js_path.write_text(script, encoding="utf-8")
    try:
        proc = subprocess.run([node, str(js_path)], capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=90)
        assert proc.returncode == 0, proc.stderr[-3000:]
        data = json.loads(result_path.read_text(encoding="utf-8"))
        assert data["errors"] == []
        assert data["initial"]["checked"] is True
        assert data["initial"]["state"] == "开"
        assert data["initial"]["emptyText"] == "暂无检查点。点击 + 快照当前状态"
        assert data["initial"]["ariaLabel"] == "自动保存检查点"
        assert data["box"]["width"] > 180 and data["box"]["height"] >= 34

        assert data["off"]["checked"] is False
        assert data["off"]["state"] == "关"
        assert data["off"]["offClass"] is True
        assert data["off"]["emptyText"] == "自动保存已关闭。点击 + 快照当前状态"
        assert data["offServer"] is False

        assert data["afterReload"]["checked"] is False
        assert data["afterReload"]["state"] == "关"
        assert data["afterReloadServer"] is False
        assert data["afterManualCreate"]["count"] == 1
        assert data["afterManualCreate"]["autoBadges"] == 0
        assert len(checkpoints._list_checkpoints(work)) == 1
        assert checkpoints._list_checkpoints(work)[0]["auto"] is False

        assert data["english"]["checked"] is False
        assert data["english"]["state"] == "Off"
        assert data["english"]["hint"] == "Before first file change"
        assert data["english"]["ariaLabel"] == "Auto-save checkpoints"
        assert "automatically create a checkpoint" in data["english"]["title"].lower()

        assert data["afterFailedToggle"]["checked"] is False
        assert data["afterFailedToggle"]["state"] == "Off"
        assert data["afterFailedToggleServer"] is False
        assert "simulated failure" in data["errorToast"]
        assert data["reenabled"]["checked"] is True
        assert data["reenabled"]["state"] == "On"
        assert data["reenabledServer"] is True
        assert common.get_auto_checkpoint_enabled() is True
        assert json.loads(isolated_memory.read_text(encoding="utf-8"))["auto_checkpoint_enabled"] is True
    finally:
        httpd.shutdown()
        httpd.server_close()
        assert checkpoints._wait_for_trash_cleanup(10)
