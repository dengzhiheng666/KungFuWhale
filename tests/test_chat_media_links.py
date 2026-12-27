# -*- coding: utf-8 -*-
"""Regression guards for contextual file links and media 404 diagnostics."""
import json
import os
import shutil
import subprocess
import threading
import urllib.parse
import urllib.request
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


def test_file_stat_endpoint_reports_file_directory_and_missing(tmp_path):
    target = tmp_path / "clip.mp4"
    target.write_bytes(b"not-a-real-video")
    folder = tmp_path / "folder"
    folder.mkdir()
    httpd, base = _serve()
    stat_url = lambda p: base + "/api/file/stat?path=" + urllib.parse.quote(str(p))
    try:
        with urllib.request.urlopen(stat_url(target), timeout=10) as resp:
            data = json.loads(resp.read())
        assert data["ok"] is True and data["exists"] is True
        assert data["is_dir"] is False and data["size"] == target.stat().st_size
        with urllib.request.urlopen(stat_url(folder), timeout=10) as resp:
            data = json.loads(resp.read())
        assert data["ok"] is True and data["exists"] is True and data["is_dir"] is True
        with urllib.request.urlopen(stat_url(tmp_path / "missing.mp4"), timeout=10) as resp:
            data = json.loads(resp.read())
        assert data["ok"] is True and data["exists"] is False
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_chat_filename_link_uses_preceding_folder_and_preflights_missing_files(tmp_path, monkeypatch):
    node = shutil.which("node")
    chrome = _find_chrome()
    if not node or not chrome:
        pytest.skip("Node.js and Chrome/Chromium are required for the browser link regression test")

    workspace = tmp_path / "workspace"
    deliverables = workspace / "陈" / "deliverables"
    deliverables.mkdir(parents=True)
    (deliverables / "制作说明.md").write_text("# 打开成功\n\n文件内容验证\n", encoding="utf-8")

    # Isolate runtime writes from the developer's real chat history and remembered folder.
    monkeypatch.setattr(server, "CHAT_HISTORY_FILE", tmp_path / "isolated-chat-history.json")
    monkeypatch.setattr(common, "MEMORY_FILE", tmp_path / "isolated-memory.json")
    common.set_remembered_folder(str(workspace))
    httpd, base = _serve()
    session = {
        "id": "link-regression-session", "runId": "link-regression-run",
        "title": "上下文文件链接回归", "createdAt": 1797900000000, "updatedAt": 1797900000000,
        "folder": str(workspace), "mode": "agent", "context": "", "fileChanges": {},
        "messages": [{
            "role": "assistant", "followups_disabled": True,
            "content": (
                "一、交付物（`陈/deliverables/`）\n\n"
                "| 文件 | 大小 |\n| --- | --- |\n"
                "| `制作说明.md` | 1 KB |\n"
                "| `不存在的文件.md` | 1 KB |\n"
            ),
        }],
    }
    playwright = str(ROOT / "node_modules" / "playwright-core")
    js_path = tmp_path / "chat_link_test.cjs"
    output_path = tmp_path / "chat_link_test_result.json"
    js_path.write_text("\n".join([
        "const fs = require('fs');",
        "const { chromium } = require(" + json.dumps(playwright) + ");",
        "(async () => {",
        "  const browser = await chromium.launch({ headless: true, executablePath: " + json.dumps(chrome) + " });",
        "  const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });",
        "  const session = " + json.dumps(session, ensure_ascii=False) + ";",
        "  await context.addInitScript((s) => {",
        "    localStorage.setItem('llm-chat-sessions-v1', JSON.stringify({ current: s.id, list: [s] }));",
        "  }, session);",
        "  const page = await context.newPage();",
        "  const errors = [];",
        "  page.on('pageerror', (e) => errors.push(e.message));",
        "  await page.goto(" + json.dumps(base) + ", { waitUntil: 'domcontentloaded' });",
        "  await page.waitForTimeout(1500);",
        "  for (const name of ['开始使用', 'Get started']) {",
        "    const start = page.getByRole('button', { name });",
        "    if (await start.isVisible().catch(() => false)) await start.click();",
        "  }",
        "  await page.waitForTimeout(500);",
        "  const skip = page.locator('#tourSkip');",
        "  if (await skip.isVisible().catch(() => false)) await skip.click();",
        "  await page.waitForTimeout(400);",
        "  const links = page.locator('a.md-file-link:not(.md-folder-link)');",
        "  const good = links.filter({ hasText: /^制作说明\\.md$/ }).first();",
        "  const missing = links.filter({ hasText: /^不存在的文件\\.md$/ }).first();",
        "  await good.waitFor({ state: 'attached', timeout: 6000 });",
        "  const before = {",
        "    good: await good.getAttribute('data-file-path'),",
        "    text: await good.textContent(),",
        "    missing: await missing.getAttribute('data-file-path'),",
        "    folder: await page.locator('a.md-folder-link[data-folder-path]').first().getAttribute('data-folder-path'),",
        "  };",
        "  await good.click();",
        "  await page.waitForFunction(() => (document.querySelector('#editor')?.value || '').includes('文件内容验证'), null, { timeout: 8000 });",
        "  const afterGood = {",
        "    content: await page.locator('#editor').inputValue(),",
        "    viewerHidden: await page.locator('#fileViewer').evaluate((e) => e.hidden),",
        "  };",
        "  await missing.click();",
        "  await page.locator('.toast.error').filter({ hasText: /找不到文件|File not found/ }).first().waitFor({ timeout: 5000 });",
        "  const afterMissing = {",
        "    toast: await page.locator('.toast.error').last().textContent(),",
        "    viewerHidden: await page.locator('#fileViewer').evaluate((e) => e.hidden),",
        "    editorValue: await page.locator('#editor').inputValue(),",
        "  };",
        "  fs.writeFileSync(" + json.dumps(str(output_path)) + ", JSON.stringify({ before, afterGood, afterMissing, errors }), 'utf8');",
        "  await browser.close();",
        "})().catch((e) => { console.error(e && e.stack || e); process.exit(1); });",
    ]), encoding="utf-8")
    try:
        proc = subprocess.run([node, str(js_path)], capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=45)
        assert proc.returncode == 0, proc.stderr[-3000:]
        result = json.loads(output_path.read_text(encoding="utf-8"))
    finally:
        httpd.shutdown()
        httpd.server_close()

    assert result["errors"] == []
    assert result["before"]["folder"] == "陈/deliverables/"
    assert result["before"]["text"] == "制作说明.md"
    assert result["before"]["good"] == "陈/deliverables/制作说明.md"
    assert result["before"]["missing"] == "陈/deliverables/不存在的文件.md"
    assert "文件内容验证" in result["afterGood"]["content"]
    assert result["afterGood"]["viewerHidden"] is True
    assert "找不到文件" in result["afterMissing"]["toast"]
    assert result["afterMissing"]["viewerHidden"] is True
    assert "文件内容验证" in result["afterMissing"]["editorValue"]


def test_media_viewer_reports_missing_files_separately_from_codec_errors():
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    assert "const stat = await serverFileStat(f.path);" in html
    assert 'if (stat && stat.exists === false) text = t("fv.fileMissing");' in html
    assert '"fv.fileMissing": { en: "This file no longer exists at the resolved path.' in html
    assert '"fv.fileMissing": "解析到的路径下已找不到此文件' in html
    assert "bindContextualFileLinks(root);" in html
    assert "function bindContextualFileLinks(root) {" in html


def test_cost_area_hover_shows_detailed_llm_and_tool_breakdown(tmp_path, monkeypatch):
    node = shutil.which("node")
    chrome = _find_chrome()
    if not node or not chrome:
        pytest.skip("Node.js and Chrome/Chromium are required for the browser cost hover test")

    workspace = tmp_path / "workspace"
    workspace.mkdir()
    monkeypatch.setattr(server, "CHAT_HISTORY_FILE", tmp_path / "isolated-chat-history.json")
    monkeypatch.setattr(common, "MEMORY_FILE", tmp_path / "isolated-memory.json")
    common.set_remembered_folder(str(workspace))
    httpd, base = _serve()
    model = {"cny": 4.208116, "calls": 200, "cacheHitTokens": 43123200,
             "cacheMissTokens": 499314, "outputTokens": 185570}
    breakdown = {
        "llm": dict(model, byModel={"deepseek-flash": model}),
        "tts": {"cny": 0.4158, "calls": 55, "billedChars": 1386},
        "asr": {"cny": 0.04333333, "calls": 55, "billedSeconds": 200},
        "ocr": {"cny": 0.015, "calls": 1, "pages": 10},
        "web": {"cny": 0.06, "calls": 12, "searchCalls": 10, "fetchCalls": 2},
        "unpriced": {"visionReads": 32},
    }
    total = 4.208116 + 0.4158 + 0.04333333 + 0.015 + 0.06
    session = {
        "id": "cost-hover-session", "runId": "cost-hover-run", "title": "费用明细悬停回归",
        "createdAt": 1797900000000, "updatedAt": 1797900000000, "folder": str(workspace),
        "mode": "agent", "context": "", "fileChanges": {}, "usageCost": total,
        "usageCostVersion": 3, "usageCostBreakdown": breakdown,
        "usagePrompt": 43622514, "usageTokens": 185570, "usageCacheHit": 43123200,
        "usageCacheMiss": 499314, "generationMs": 300000,
        "messages": [
            {"role": "user", "content": "做一个视频"},
            {"role": "assistant", "content": "已完成。", "cost": total, "costBreakdown": breakdown,
             "elapsedMs": 300000, "followups_disabled": True, "steps": []},
        ],
    }
    playwright = str(ROOT / "node_modules" / "playwright-core")
    js_path = tmp_path / "cost_hover_test.cjs"
    output_path = tmp_path / "cost_hover_test_result.json"
    js_path.write_text("\n".join([
        "const fs = require('fs');",
        "const { chromium } = require(" + json.dumps(playwright) + ");",
        "(async () => {",
        "  const browser = await chromium.launch({ headless: true, executablePath: " + json.dumps(chrome) + " });",
        "  const context = await browser.newContext({ viewport: { width: 1386, height: 1000 } });",
        "  const session = " + json.dumps(session, ensure_ascii=False) + ";",
        "  await context.addInitScript((s) => {",
        "    localStorage.setItem('llm-chat-sessions-v1', JSON.stringify({ current: s.id, list: [s] }));",
        "  }, session);",
        "  const page = await context.newPage();",
        "  const errors = [];",
        "  page.on('pageerror', (e) => errors.push(e.message));",
        "  await page.goto(" + json.dumps(base) + ", { waitUntil: 'domcontentloaded' });",
        "  await page.waitForTimeout(1500);",
        "  for (const name of ['开始使用', 'Get started']) {",
        "    const start = page.getByRole('button', { name });",
        "    if (await start.isVisible().catch(() => false)) await start.click();",
        "  }",
        "  await page.waitForTimeout(500);",
        "  const skip = page.locator('#tourSkip');",
        "  if (await skip.isVisible().catch(() => false)) await skip.click();",
        "  await page.waitForTimeout(500);",
        "  const sessionAnchor = page.locator('#sessionCostItem');",
        "  await sessionAnchor.hover();",
        "  const panel = page.locator('#costBreakdownPanel');",
        "  await panel.waitFor({ state: 'visible', timeout: 4000 });",
        "  const sessionText = await panel.innerText();",
        "  const sessionExpanded = await sessionAnchor.getAttribute('aria-expanded');",
        "  const messageAnchor = page.locator('.msg-cost').last();",
        "  await messageAnchor.hover();",
        "  await page.waitForFunction(() => (document.querySelector('#costBreakdownPanel')?.innerText || '').includes('本条回复费用估算明细'));",
        "  const messageText = await panel.innerText();",
        "  await page.mouse.move(4, 4);",
        "  await page.waitForFunction(() => document.querySelector('#costBreakdownPanel')?.hidden === true);",
        "  const hiddenAfterLeave = await panel.evaluate((e) => e.hidden);",
        "  fs.writeFileSync(" + json.dumps(str(output_path)) + ", JSON.stringify({ sessionText, messageText, sessionExpanded, hiddenAfterLeave, errors }), 'utf8');",
        "  await browser.close();",
        "})().catch((e) => { console.error(e && e.stack || e); process.exit(1); });",
    ]), encoding="utf-8")
    try:
        proc = subprocess.run([node, str(js_path)], capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=45)
        assert proc.returncode == 0, proc.stderr[-3000:]
        result = json.loads(output_path.read_text(encoding="utf-8"))
    finally:
        httpd.shutdown()
        httpd.server_close()

    text = result["sessionText"]
    assert result["errors"] == []
    assert result["sessionExpanded"] == "true"
    assert result["hiddenAfterLeave"] is True
    assert "本次会话费用估算明细" in text
    assert "¥4.74 (≈ $0.6586)" in text
    for expected in ("deepseek-flash", "43,123,200", "499,314", "185,570", "200 次",
                     "语音合成 · TTS", "55 次", "1,386 计费字符", "¥0.416",
                     "语音识别 · ASR", "200 计费秒", "¥0.043",
                     "OCR 文档识别", "10 页", "¥0.015",
                     "网页搜索与抓取", "搜索 10 次", "抓取 2 次", "¥0.060",
                     "32 次 vision_read", "限时折扣前"):
        assert expected in text, expected
    assert "本条回复费用估算明细" in result["messageText"]
    assert "语音合成 · TTS" in result["messageText"]


def test_streamed_usage_and_tool_usage_events_update_ledger_and_persist(tmp_path, monkeypatch):
    node = shutil.which("node")
    chrome = _find_chrome()
    if not node or not chrome:
        pytest.skip("Node.js and Chrome/Chromium are required for the streamed ledger test")

    workspace = tmp_path / "workspace"
    workspace.mkdir()
    monkeypatch.setattr(server, "CHAT_HISTORY_FILE", tmp_path / "isolated-chat-history.json")
    monkeypatch.setattr(common, "MEMORY_FILE", tmp_path / "isolated-memory.json")
    common.set_remembered_folder(str(workspace))
    httpd, base = _serve()
    session = {
        "id": "ledger-stream-session", "runId": "ledger-stream-run", "title": "流式费用账本回归",
        "createdAt": 1797900000000, "updatedAt": 1797900000000, "folder": str(workspace),
        "mode": "ask", "context": "", "fileChanges": {}, "usageCost": 0,
        "usageCostVersion": 3, "usageCostBreakdown": None, "messages": [
            {"role": "user", "content": "开始"},
        ],
    }
    playwright = str(ROOT / "node_modules" / "playwright-core")
    js_path = tmp_path / "ledger_stream_test.cjs"
    output_path = tmp_path / "ledger_stream_test_result.json"
    js_path.write_text("\n".join([
        "const fs = require('fs');",
        "const { chromium } = require(" + json.dumps(playwright) + ");",
        "(async () => {",
        "  const browser = await chromium.launch({ headless: true, executablePath: " + json.dumps(chrome) + " });",
        "  const context = await browser.newContext({ viewport: { width: 1386, height: 1000 } });",
        "  const session = " + json.dumps(session, ensure_ascii=False) + ";",
        "  const at = Date.parse('2026-12-21T02:00:00Z');",
        "  const events = [",
        "    { type: 'usage', prompt_tokens: 1000000, completion_tokens: 100000, total_tokens: 1100000,",
        "      prompt_cache_hit_tokens: 900000, prompt_cache_miss_tokens: 100000, elapsed_ms: 1500,",
        "      decode_ms: 1000, model: 'deepseek-flash', completed_at_ms: at, usage_source: 'provider' },",
        "    { type: 'tool_usage', name: 'text_to_speech', usage: { category: 'tts', calls: 1, billedChars: 10000, cny: 3.0, completed_at_ms: at } },",
        "    { type: 'tool_usage', name: 'speech_to_text', usage: { category: 'asr', calls: 1, billedSeconds: 3600, cny: 0.78, completed_at_ms: at } },",
        "    { type: 'tool_usage', name: 'ocr', usage: { category: 'ocr', calls: 1, pages: 1000, cny: 1.5, completed_at_ms: at } },",
        "    { type: 'tool_usage', name: 'web_search', usage: { category: 'web', kind: 'search', calls: 1, cny: 0.005, completed_at_ms: at } },",
        "    { type: 'tool_usage', name: 'web_fetch', usage: { category: 'web', kind: 'fetch', calls: 1, cny: 0.005, completed_at_ms: at } },",
        "    { type: 'tool_usage', name: 'vision_read', usage: { category: 'llm', model: 'deepseek-flash', completed_at_ms: at,",
        "      usage: { prompt_tokens: 1000000, completion_tokens: 100000, prompt_cache_hit_tokens: 900000, prompt_cache_miss_tokens: 100000 } } },",
        "    { type: 'delta', content: '测试完成' },",
        "    { type: 'done' },",
        "  ];",
        "  await context.addInitScript(({ session, events }) => {",
        "    localStorage.setItem('llm-chat-sessions-v1', JSON.stringify({ current: session.id, list: [session] }));",
        "    const realFetch = window.fetch.bind(window);",
        "    window.fetch = async (input, init) => {",
        "      const url = typeof input === 'string' ? input : (input && input.url) || '';",
        "      if (url.includes('/api/chat/followups')) {",
        "        return new Response(JSON.stringify({ ok: true, followups: ['下一步'], model: 'DeepSeek Flash', model_id: 'deepseek-flash',",
        "          usage: { prompt_tokens: 0, completion_tokens: 0, total_tokens: 0 }, completed_at_ms: Date.now() }),",
        "          { status: 200, headers: { 'Content-Type': 'application/json' } });",
        "      }",
        "      if (url === '/chat') {",
        "        const body = events.map((e) => 'data: ' + JSON.stringify(e) + '\\n\\n').join('');",
        "        return new Response(body, { status: 200, headers: { 'Content-Type': 'text/event-stream' } });",
        "      }",
        "      return realFetch(input, init);",
        "    };",
        "  }, { session, events });",
        "  const page = await context.newPage();",
        "  const errors = [];",
        "  page.on('pageerror', (e) => errors.push(e.message));",
        "  await page.goto(" + json.dumps(base) + ", { waitUntil: 'domcontentloaded' });",
        "  await page.waitForTimeout(1500);",
        "  for (const name of ['开始使用', 'Get started']) {",
        "    const start = page.getByRole('button', { name });",
        "    if (await start.isVisible().catch(() => false)) await start.click();",
        "  }",
        "  await page.waitForTimeout(500);",
        "  const skip = page.locator('#tourSkip');",
        "  if (await skip.isVisible().catch(() => false)) await skip.click();",
        "  await page.waitForTimeout(400);",
        "  await page.locator('#input').fill('请测试费用账本');",
        "  await page.locator('#sendBtn').click();",
        "  await page.waitForFunction(() => document.querySelector('.msg.assistant .md')?.innerText.includes('测试完成'), null, { timeout: 8000 });",
        "  await page.waitForTimeout(1000);",
        "  const saved = await page.evaluate(() => {",
        "    const data = JSON.parse(localStorage.getItem('llm-chat-sessions-v1') || '{}');",
        "    const s = (data.list || []).find((x) => x.id === 'ledger-stream-session');",
        "    const m = s && s.messages.find((x) => x.role === 'assistant');",
        "    return { usageCost: s.usageCost, cost: m.cost, breakdown: s.usageCostBreakdown, messageBreakdown: m.costBreakdown,",
        "      prompt: s.usagePrompt, tokens: s.usageTokens, hit: s.usageCacheHit, miss: s.usageCacheMiss };",
        "  });",
        "  await page.locator('#sessionCostItem').hover();",
        "  await page.locator('#costBreakdownPanel').waitFor({ state: 'visible', timeout: 4000 });",
        "  const hoverText = await page.locator('#costBreakdownPanel').innerText();",
        "  fs.writeFileSync(" + json.dumps(str(output_path)) + ", JSON.stringify({ saved, hoverText, errors }), 'utf8');",
        "  await browser.close();",
        "})().catch((e) => { console.error(e && e.stack || e); process.exit(1); });",
    ]), encoding="utf-8")
    try:
        proc = subprocess.run([node, str(js_path)], capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=45)
        assert proc.returncode == 0, proc.stderr[-3000:]
        result = json.loads(output_path.read_text(encoding="utf-8"))
    finally:
        httpd.shutdown()
        httpd.server_close()

    saved = result["saved"]
    assert result["errors"] == []
    # Main call 1.036 + vision_read 1.036 + TTS 3.0 + ASR 0.78 + OCR 1.5 + search/fetch 0.01.
    assert saved["usageCost"] == pytest.approx(7.362)
    assert saved["cost"] == pytest.approx(7.362)
    bd = saved["breakdown"]
    assert bd["llm"]["cny"] == pytest.approx(2.072)
    assert bd["llm"]["calls"] == 2
    assert bd["llm"]["cacheHitTokens"] == 1800000 and bd["llm"]["cacheMissTokens"] == 200000
    assert bd["llm"]["outputTokens"] == 200000
    assert bd["tts"] == {"cny": 3.0, "calls": 1, "billedChars": 10000}
    assert bd["asr"] == {"cny": 0.78, "calls": 1, "billedSeconds": 3600}
    assert bd["ocr"] == {"cny": 1.5, "calls": 1, "pages": 1000}
    assert bd["web"] == {"cny": 0.01, "calls": 2, "searchCalls": 1, "fetchCalls": 1}
    assert saved["messageBreakdown"] == saved["breakdown"]
    assert saved["prompt"] == 2000000 and saved["tokens"] == 200000
    assert saved["hit"] == 1800000 and saved["miss"] == 200000
    assert "¥7.36 (≈ $1.0225)" in result["hoverText"]
    for expected in ("语音合成 · TTS", "语音识别 · ASR", "OCR 文档识别", "网页搜索与抓取", "10,000 计费字符"):
        assert expected in result["hoverText"], expected


def test_read_aloud_tts_cost_is_recorded_on_the_session_and_reply(tmp_path, monkeypatch):
    node = shutil.which("node")
    chrome = _find_chrome()
    if not node or not chrome:
        pytest.skip("Node.js and Chrome/Chromium are required for the read-aloud cost test")

    workspace = tmp_path / "workspace"
    workspace.mkdir()
    monkeypatch.setattr(server, "CHAT_HISTORY_FILE", tmp_path / "isolated-chat-history.json")
    monkeypatch.setattr(common, "MEMORY_FILE", tmp_path / "isolated-memory.json")
    common.set_remembered_folder(str(workspace))
    httpd, base = _serve()
    model = {"cny": 0.1, "calls": 1, "cacheHitTokens": 0, "cacheMissTokens": 0, "outputTokens": 1000}
    breakdown = {"llm": dict(model, byModel={"deepseek-flash": model})}
    session = {
        "id": "read-aloud-session", "runId": "read-aloud-run", "title": "朗读费用回归",
        "createdAt": 1797900000000, "updatedAt": 1797900000000, "folder": str(workspace),
        "mode": "ask", "context": "", "fileChanges": {}, "usageCost": 0.1,
        "usageCostVersion": 3, "usageCostBreakdown": breakdown, "messages": [
            {"role": "user", "content": "你好"},
            {"role": "assistant", "content": "你好，世界。", "cost": 0.1, "costBreakdown": breakdown,
             "followups_disabled": True, "steps": []},
        ],
    }
    playwright = str(ROOT / "node_modules" / "playwright-core")
    js_path = tmp_path / "read_aloud_cost_test.cjs"
    output_path = tmp_path / "read_aloud_cost_test_result.json"
    js_path.write_text("\n".join([
        "const fs = require('fs');",
        "const { chromium } = require(" + json.dumps(playwright) + ");",
        "(async () => {",
        "  const browser = await chromium.launch({ headless: true, executablePath: " + json.dumps(chrome) + " });",
        "  const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });",
        "  const session = " + json.dumps(session, ensure_ascii=False) + ";",
        "  await context.addInitScript((session) => {",
        "    localStorage.setItem('llm-chat-sessions-v1', JSON.stringify({ current: session.id, list: [session] }));",
        "    const realFetch = window.fetch.bind(window);",
        "    window.fetch = async (input, init) => {",
        "      const url = typeof input === 'string' ? input : (input && input.url) || '';",
        "      if (url === '/api/tts') {",
        "        return new Response(new Uint8Array([82, 73, 70, 70]), { status: 200, headers: {",
        "          'Content-Type': 'audio/wav', 'X-TTS-Billed': '10000', 'X-TTS-Cost-Cny': '3.00000000' } });",
        "      }",
        "      if (url.includes('/api/chat/followups')) {",
        "        return new Response(JSON.stringify({ ok: true, followups: ['下一步'], model: 'DeepSeek Flash',",
        "          model_id: 'deepseek-flash', usage: { prompt_tokens: 0, completion_tokens: 0, total_tokens: 0 } }),",
        "          { status: 200, headers: { 'Content-Type': 'application/json' } });",
        "      }",
        "      return realFetch(input, init);",
        "    };",
        "  }, session);",
        "  const page = await context.newPage();",
        "  const errors = [];",
        "  page.on('pageerror', (e) => errors.push(e.message));",
        "  await page.goto(" + json.dumps(base) + ", { waitUntil: 'domcontentloaded' });",
        "  await page.waitForTimeout(1500);",
        "  for (const name of ['开始使用', 'Get started']) {",
        "    const start = page.getByRole('button', { name });",
        "    if (await start.isVisible().catch(() => false)) await start.click();",
        "  }",
        "  await page.waitForTimeout(500);",
        "  const skip = page.locator('#tourSkip');",
        "  if (await skip.isVisible().catch(() => false)) await skip.click();",
        "  await page.waitForTimeout(400);",
        "  await page.locator('.msg-tts').last().click();",
        "  await page.waitForFunction(() => {",
        "    const d = JSON.parse(localStorage.getItem('llm-chat-sessions-v1') || '{}');",
        "    const s = (d.list || []).find((x) => x.id === 'read-aloud-session');",
        "    return !!(s && s.usageCostBreakdown && s.usageCostBreakdown.tts.cny > 0);",
        "  }, null, { timeout: 6000 });",
        "  const saved = await page.evaluate(() => {",
        "    const d = JSON.parse(localStorage.getItem('llm-chat-sessions-v1') || '{}');",
        "    const s = (d.list || []).find((x) => x.id === 'read-aloud-session');",
        "    const m = s.messages.find((x) => x.role === 'assistant');",
        "    return { total: s.usageCost, breakdown: s.usageCostBreakdown, messageCost: m.cost,",
        "      messageBreakdown: m.costBreakdown, badge: document.querySelector('.msg-cost')?.textContent };",
        "  });",
        "  fs.writeFileSync(" + json.dumps(str(output_path)) + ", JSON.stringify({ saved, errors }), 'utf8');",
        "  await browser.close();",
        "})().catch((e) => { console.error(e && e.stack || e); process.exit(1); });",
    ]), encoding="utf-8")
    try:
        proc = subprocess.run([node, str(js_path)], capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=45)
        assert proc.returncode == 0, proc.stderr[-3000:]
        result = json.loads(output_path.read_text(encoding="utf-8"))
    finally:
        httpd.shutdown()
        httpd.server_close()

    saved = result["saved"]
    assert result["errors"] == []
    assert saved["total"] == pytest.approx(3.1)
    assert saved["messageCost"] == pytest.approx(3.1)
    assert saved["breakdown"]["llm"]["cny"] == pytest.approx(0.1)
    assert saved["breakdown"]["tts"] == {"cny": 3.0, "calls": 1, "billedChars": 10000}
    assert saved["messageBreakdown"]["tts"] == saved["breakdown"]["tts"]
    assert "¥3.10" in saved["badge"]
