# -*- coding: utf-8 -*-
"""Concurrent-session regression: Context / Output monitors belong to the visible session."""
import json
import os
import shutil
import subprocess
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

import common
import server

ROOT = Path(__file__).resolve().parents[1]


def _serve():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, "http://127.0.0.1:%d" % httpd.server_address[1]


def _find_chrome():
    candidates = [
        os.environ.get("CHROME_PATH", ""),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser",
    ]
    return next((path for path in candidates if path and Path(path).is_file()), None)


def test_context_and_output_monitors_follow_the_selected_concurrent_session(tmp_path, monkeypatch):
    node = shutil.which("node")
    chrome = _find_chrome()
    if not node or not chrome:
        pytest.skip("Node.js and Chrome/Chromium are required for the session monitor browser test")

    monkeypatch.setattr(server, "CHAT_HISTORY_FILE", tmp_path / "isolated-chat-history.json")
    monkeypatch.setattr(common, "MEMORY_FILE", tmp_path / "isolated-memory.json")
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    common.set_remembered_folder(str(workspace))
    httpd, base = _serve()
    now = 1797900000000
    sessions = [
        {
            "id": "monitor-a", "runId": "monitor-run-a", "title": "Monitor A",
            "createdAt": now, "updatedAt": now, "folder": str(workspace), "mode": "ask", "context": "",
            "fileChanges": {}, "messages": [
                {"role": "user", "content": "seed question A"},
                {"role": "assistant", "content": "seed answer A"},
            ],
        },
        {
            "id": "monitor-b", "runId": "monitor-run-b", "title": "Monitor B",
            "createdAt": now - 1000, "updatedAt": now - 1000, "folder": str(workspace), "mode": "ask", "context": "",
            "fileChanges": {}, "messages": [
                {"role": "user", "content": "seed question B"},
                {"role": "assistant", "content": "seed answer B"},
            ],
        },
    ]
    playwright = str(ROOT / "node_modules" / "playwright-core")
    js_path = tmp_path / "session_monitor_test.cjs"
    output_path = tmp_path / "session_monitor_result.json"
    script = r"""
const fs = require('fs');
const { chromium } = require(__PLAYWRIGHT__);
(async () => {
  const browser = await chromium.launch({ headless: true, executablePath: __CHROME__ });
  const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  const sessions = __SESSIONS__;
  await context.addInitScript(({ sessions }) => {
    localStorage.setItem('llm-chat-sessions-v1', JSON.stringify({ current: sessions[0].id, list: sessions }));
    window.__chatRequests = [];
    const realFetch = window.fetch.bind(window);
    window.fetch = async (input, init) => {
      const url = typeof input === 'string' ? input : (input && input.url) || '';
      if (url === '/chat') {
        let ctrl;
        const enc = new TextEncoder();
        const stream = new ReadableStream({ start(c) { ctrl = c; } });
        window.__chatRequests.push({
          push(ev) { ctrl.enqueue(enc.encode('data: ' + JSON.stringify(ev) + '\n\n')); },
          close() { try { ctrl.close(); } catch (e) {} },
        });
        return new Response(stream, { status: 200, headers: { 'Content-Type': 'text/event-stream' } });
      }
      if (url.includes('/api/chat/followups')) {
        return new Response(JSON.stringify({ ok: false }), { status: 200, headers: { 'Content-Type': 'application/json' } });
      }
      return realFetch(input, init);
    };
  }, { sessions });
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto(__BASE__, { waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(1500);
  for (const name of ['开始使用', 'Get started']) {
    const start = page.getByRole('button', { name });
    if (await start.isVisible().catch(() => false)) await start.click();
  }
  await page.waitForTimeout(500);
  const skip = page.locator('#tourSkip');
  if (await skip.isVisible().catch(() => false)) await skip.click();
  await page.waitForTimeout(400);
  for (let i = 0; i < 4; i++) {
    const folderSkip = page.locator('#folderIntroSkip');
    if (await folderSkip.isVisible().catch(() => false)) {
      await folderSkip.click();
      await page.waitForTimeout(250);
      for (const name of ['开始使用', 'Get started']) {
        const start = page.getByRole('button', { name });
        if (await start.isVisible().catch(() => false)) await start.click();
      }
      await page.waitForTimeout(250);
      continue;
    }
    break;
  }
  await page.waitForTimeout(300);

  const readMonitor = () => page.evaluate(() => ({
    context: document.getElementById('barText').textContent,
    output: document.getElementById('outText').textContent,
  }));

  // Question A starts and streams a context breakdown + output.
  await page.locator('#input').fill('question A');
  await page.locator('#sendBtn').click();
  await page.waitForFunction(() => window.__chatRequests.length === 1);
  await page.evaluate(() => {
    const r = window.__chatRequests[0];
    r.push({ type: 'context', system: 10000, definitions: 3000, tool_calls: 0, conversation: 100000, total: 113000, window: 1000000 });
    r.push({ type: 'delta', content: 'A'.repeat(4000) });
  });
  await page.waitForTimeout(500);
  const monitorA1 = await readMonitor();

  // While A still runs, open question B: its monitor must start from B's own history.
  await page.locator('.session-tab', { hasText: 'Monitor B' }).click();
  await page.waitForTimeout(300);
  const monitorBBefore = await readMonitor();

  await page.locator('#input').fill('question B');
  await page.locator('#sendBtn').click();
  await page.waitForFunction(() => window.__chatRequests.length === 2);
  await page.evaluate(() => {
    const r = window.__chatRequests[1];
    r.push({ type: 'context', system: 20000, definitions: 4000, tool_calls: 0, conversation: 476000, total: 500000, window: 1000000 });
    r.push({ type: 'delta', content: 'B'.repeat(2400) });
  });
  await page.waitForTimeout(500);
  const monitorB1 = await readMonitor();

  // A keeps streaming in the background: B's visible monitor must not change.
  await page.evaluate(() => {
    const r = window.__chatRequests[0];
    r.push({ type: 'context', system: 10000, definitions: 3000, tool_calls: 0, conversation: 107000, total: 120000, window: 1000000 });
    r.push({ type: 'delta', content: 'A'.repeat(1200) });
  });
  await page.waitForTimeout(600);
  const monitorB2 = await readMonitor();

  // Switching back to A must show A's own latest context + live output, not B's.
  await page.locator('.session-tab', { hasText: 'Monitor A' }).click();
  await page.waitForTimeout(400);
  const monitorA2 = await readMonitor();

  // Returning to B must still show B's numbers.
  await page.locator('.session-tab', { hasText: 'Monitor B' }).click();
  await page.waitForTimeout(400);
  const monitorB3 = await readMonitor();

  // The context popover must also follow the visible session.
  await page.locator('#contextMonitor').hover();
  await page.waitForTimeout(300);
  const popoverB = await page.evaluate(() => ({
    total: document.getElementById('ctxTotal').textContent,
    pct: document.getElementById('ctxPct').textContent,
    hidden: document.getElementById('contextPopover').hidden,
  }));
  await page.mouse.move(5, 5);
  await page.waitForTimeout(250);

  await page.evaluate(() => {
    for (const r of window.__chatRequests) { r.push({ type: 'done' }); r.close(); }
  });
  await page.waitForTimeout(700);
  const monitorBAfterDone = await readMonitor();
  await page.locator('.session-tab', { hasText: 'Monitor A' }).click();
  await page.waitForTimeout(400);
  const monitorAAfterDone = await readMonitor();
  fs.writeFileSync(__OUT__, JSON.stringify({ monitorA1, monitorBBefore, monitorB1, monitorB2, monitorA2, monitorB3, monitorBAfterDone, monitorAAfterDone, popoverB, errors }, null, 2), 'utf8');
  await browser.close();
})().catch((e) => { console.error(e && e.stack || e); process.exit(1); });
"""
    script = (script.replace("__PLAYWRIGHT__", json.dumps(playwright))
              .replace("__CHROME__", json.dumps(chrome))
              .replace("__SESSIONS__", json.dumps(sessions, ensure_ascii=False))
              .replace("__BASE__", json.dumps(base))
              .replace("__OUT__", json.dumps(str(output_path))))
    js_path.write_text(script, encoding="utf-8")
    try:
        proc = subprocess.run([node, str(js_path)], capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=60)
        assert proc.returncode == 0, proc.stderr[-3000:]
        result = json.loads(output_path.read_text(encoding="utf-8"))
    finally:
        httpd.shutdown()
        httpd.server_close()

    assert result["errors"] == []
    assert result["monitorA1"]["context"].startswith("113k / 1M")
    assert result["monitorA1"]["output"].startswith("1k /")
    assert result["monitorBBefore"]["context"] != result["monitorA1"]["context"]
    assert result["monitorBBefore"]["output"].startswith("0 /")

    assert result["monitorB1"]["context"].startswith("500k / 1M")
    assert result["monitorB1"]["output"].startswith("601 /")
    # A's background `context` + `delta` arrival must not repaint the visible B monitor.
    assert result["monitorB2"] == result["monitorB1"]

    # Switching back restores A's own latest numbers (its background context event was kept).
    assert result["monitorA2"]["context"].startswith("120k / 1M")
    assert result["monitorA2"]["output"].startswith("1.3k /")
    # And B kept its own numbers.
    assert result["monitorB3"] == result["monitorB1"]

    assert result["popoverB"]["hidden"] is False
    assert result["popoverB"]["total"] == "500k"
    assert result["popoverB"]["pct"] == "50%"

    # Finalizing the background run keeps both snapshots with their owners too.
    assert result["monitorBAfterDone"] == result["monitorB1"]
    assert result["monitorAAfterDone"] == result["monitorA2"]
