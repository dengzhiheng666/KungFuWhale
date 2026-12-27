# -*- coding: utf-8 -*-
"""Regression tests for process-grouped work steps and automatic folding."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

import agent
import common
import server

ROOT = Path(__file__).resolve().parents[1]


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


def _duration_seconds(text):
    """Parse KFW's compact duration labels (0.2s, 1m 2s, 1h 2m) to seconds."""
    if not text or text == "—":
        return None
    m = re.fullmatch(r"(?:(\d+)h )?(?:(\d+)m )?([0-9.]+)s", text.strip())
    if not m:
        return None
    return int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + float(m.group(3))


def test_progress_rewrites_keep_stable_phase_ids():
    run_id = "test-process-stable-ids"
    agent._PROGRESS_STATE.pop(run_id, None)
    try:
        first = agent._set_progress(run_id, [
            {"title": "Inspect", "status": "in_progress"},
            {"title": "Build", "status": "pending"},
        ])
        assert [p["id"] for p in first] == ["p1", "p2"]

        # Normal progress_write update: titles repeat, statuses advance.
        updated = agent._set_progress(run_id, [
            {"title": "Inspect", "status": "completed"},
            {"title": "Build", "status": "in_progress"},
        ])
        assert [(p["title"], p["id"]) for p in updated] == [("Inspect", "p1"), ("Build", "p2")]

        # Reordering without explicit ids still follows the existing phase titles.
        reordered = agent._set_progress(run_id, [
            {"title": "Build", "status": "in_progress"},
            {"title": "Inspect", "status": "completed"},
        ])
        assert [(p["title"], p["id"]) for p in reordered] == [("Build", "p2"), ("Inspect", "p1")]

        # A title correction at the same position keeps its id instead of orphaning steps.
        renamed = agent._set_progress(run_id, [
            {"title": "Final verify", "status": "in_progress"},
            {"title": "Inspect", "status": "completed"},
        ])
        assert [(p["title"], p["id"]) for p in renamed] == [("Final verify", "p2"), ("Inspect", "p1")]

        # Removing a phase from the active plan does not reuse its id for another phase.
        shortened = agent._set_progress(run_id, [{"title": "Final verify", "status": "completed"}])
        assert [(p["title"], p["id"]) for p in shortened] == [("Final verify", "p2")]
        assert all(p["id"] != "p1" for p in agent._get_progress(run_id))

        # Explicit ids survive even when the title changes; fresh ids never collide.
        explicit = agent._set_progress(run_id, [
            {"id": "p7", "title": "Explicit", "status": "pending"},
            {"title": "Another", "status": "pending"},
        ])
        assert explicit[0]["id"] == "p7" and explicit[0]["title"] == "Explicit"
        assert explicit[1]["id"] not in {"p1", "p2", "p7"}
        assert explicit[1]["id"].startswith("p")

        empty = agent._set_progress(run_id, [])
        assert empty == [] and agent._get_progress(run_id) == []
    finally:
        agent._PROGRESS_STATE.pop(run_id, None)


def test_progress_write_events_and_close_use_stable_ids(monkeypatch):
    run_id = "test-process-write-events"
    agent._PROGRESS_STATE.pop(run_id, None)
    events = []
    monkeypatch.setattr(agent, "sse", lambda _wfile, obj: events.append(obj))
    try:
        agent._agent_progress_write({"phases": [
            {"title": "A", "status": "in_progress"},
            {"title": "B", "status": "pending"},
        ]}, None, run_id)
        agent._agent_progress_write({"phases": [
            {"title": "A", "status": "completed"},
            {"title": "B", "status": "in_progress"},
        ]}, None, run_id)
        emitted = [e for e in events if e.get("type") == "progress"]
        assert len(emitted) == 2
        assert [p["id"] for p in emitted[0]["phases"]] == ["p1", "p2"]
        assert [p["id"] for p in emitted[1]["phases"]] == ["p1", "p2"]
        assert emitted[1]["phases"][1]["status"] == "in_progress"

        closed = agent._close_open_phases(run_id, stopped=True)
        assert closed and [p["id"] for p in closed] == ["p1", "p2"]
        assert agent._get_progress(run_id)[1]["status"] == "blocked"
        # _get_progress returns copies: accidental mutation cannot change live plan state.
        leaked = agent._get_progress(run_id)
        leaked[0]["status"] = "pending"
        assert agent._get_progress(run_id)[0]["status"] == "completed"
    finally:
        agent._PROGRESS_STATE.pop(run_id, None)


def test_frontend_contains_grouped_process_model_and_fold_rules():
    index = (ROOT / "index.html").read_text(encoding="utf-8")
    for needle in (
        "function normalizeProcessData(m)",
        "function applyProgressUpdate(st, incoming)",
        "function phaseForStep(st)",
        "function finalizeProcessStatuses(st)",
        "function ensurePhaseElement(st, phase)",
        "phaseId: s.phaseId || \"\"",
        "stepsByPhase: new Map()",
        "phases: [makeImplicitPhase(\"default\", \"in_progress\")]",
        "list.forEach((other) => {",
        "phase.status === \"completed\" || phase.status === \"blocked\"",
        "function setStepperCollapsed(wrap, collapsed)",
        "function markCurrentStep(st)",
        "head.setAttribute(\"aria-expanded\", \"false\")",
        "head.setAttribute(\"aria-expanded\", \"true\")",
        "entry.head.tabIndex = noSteps ? -1 : 0",
        "setAttribute(\"aria-current\", \"step\")",
        "function stepSummaryText(step)",
        "function describeToolZh(item)",
        "function syncPhaseTimers(st, now)",
        "function freezeProcessTimers(st, now)",
        "function updateProcessTimers(st)",
        "function syncPhaseStepLayout(st, phase)",
        "steps-fold-summary",
        "function syncScrollDownButton()",
        "function scheduleScrollDownSync()",
    ):
        assert needle in index
    assert "function createStepsBox" not in index
    assert "st.stepsBodyEl" not in index
    assert "st.stepsEl" not in index
    # Both live and restored messages use the one nested process renderer.
    assert index.count("function renderStaticProcess(") == 1
    assert "renderStaticProcess(bubble, m)" in index
    assert "applyProgressUpdate(st, data.phases)" in index


def test_duration_formatter_carries_rollover_boundaries():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js is required for the duration formatter boundary test")
    index = (ROOT / "index.html").read_text(encoding="utf-8")
    start = index.index("  function fmtDuration(ms) {")
    end = index.index("  function appendTimeEl(", start)
    func = index[start:end]
    script = func + "\nconsole.log(JSON.stringify([0, 59950, 119900, 3599900, 3600000, 3660000].map(fmtDuration)));\n"
    proc = subprocess.run([node, "-e", script], capture_output=True, text=True, check=True, timeout=30)
    assert json.loads(proc.stdout) == ["0s", "1m 0s", "1m 59s", "59m 59s", "1h 0m", "1h 1m"]


@pytest.fixture()
def isolated_server(tmp_path, monkeypatch):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    monkeypatch.setattr(server, "CHAT_HISTORY_FILE", tmp_path / "isolated-chat-history.json")
    monkeypatch.setattr(common, "MEMORY_FILE", tmp_path / "isolated-memory.json")
    common.set_remembered_folder(str(workspace))
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        yield "http://127.0.0.1:%d" % httpd.server_address[1], workspace
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_grouped_process_panel_live_fold_history_and_each_prompt(monkeypatch, isolated_server, tmp_path):
    node = shutil.which("node")
    chrome = _find_chrome()
    if not node or not chrome:
        pytest.skip("Node.js and Chrome/Chromium are required for the browser regression test")
    base, workspace = isolated_server
    monkeypatch.setattr(server.Handler, "log_message", lambda *args, **kwargs: None)

    session = {
        "id": "process-groups-session",
        "runId": "process-groups-run",
        "title": "进程分组验证",
        "createdAt": 1797900000000,
        "updatedAt": 1797900000000,
        "folder": str(workspace),
        "mode": "agent",
        "context": "",
        "fileChanges": {},
        "messages": [{"role": "user", "content": "开始验证"}],
    }
    other = {
        "id": "process-groups-other",
        "runId": "process-groups-other-run",
        "title": "备用会话",
        "createdAt": 1797900000000,
        "updatedAt": 1797900000000,
        "folder": str(workspace),
        "mode": "agent",
        "context": "",
        "fileChanges": {},
        "messages": [
            {"role": "user", "content": "另一个会话"},
            {"role": "assistant", "content": "另一个会话的答复。", "followups_disabled": True},
        ],
    }
    result_path = tmp_path / "process-groups-ui.json"
    js_path = tmp_path / "process-groups-ui.cjs"
    template = r"""
const fs = require('fs');
const { chromium } = require(__PW__);
const base = __BASE__;
const session = __SESSION__;
const other = __OTHER__;
const resultPath = __RESULT__;
(async () => {
  const browser = await chromium.launch({ headless: true, executablePath: __CHROME__ });
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 1 });
  await context.addInitScript(({ initial, otherSession }) => {
    localStorage.setItem('llm-chat-tour-disabled', '1');
    if (!localStorage.getItem('llm-chat-sessions-v1')) {
      localStorage.setItem('llm-chat-sessions-v1', JSON.stringify({ current: initial.id, list: [initial, otherSession] }));
    }
    const realFetch = window.fetch.bind(window);
    window.fetch = async (input, init) => {
      const url = typeof input === 'string' ? input : (input && input.url) || '';
      if (url === '/chat') {
        return new Response(new ReadableStream({
          start(controller) {
            const enc = new TextEncoder();
            window.__chat = {
              push(event) { controller.enqueue(enc.encode('data: ' + JSON.stringify(event) + '\n\n')); },
              end() { try { controller.close(); } catch (_) {} },
            };
          },
        }), { status: 200, headers: { 'Content-Type': 'text/event-stream' } });
      }
      if (url.includes('/api/chat/followups')) {
        return new Response(JSON.stringify({ ok: true, followups: [], model: '', model_id: '', completed_at_ms: Date.now() }),
          { status: 200, headers: { 'Content-Type': 'application/json' } });
      }
      if (url.includes('/api/chat-history')) {
        const method = String((init && init.method) || 'GET').toUpperCase();
        return new Response(JSON.stringify(method === 'POST' ? { ok: true } : { ok: true, history: null }),
          { status: 200, headers: { 'Content-Type': 'application/json' } });
      }
      return realFetch(input, init);
    };
  }, { initial: session, otherSession: other });

  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push('pageerror: ' + e.message));
  page.on('console', (m) => { if (m.type() === 'error') errors.push('console: ' + m.text()); });
  const dismissWelcome = async () => {
    for (let i = 0; i < 2; i++) {
      const start = page.locator('#welcomeStart');
      if (await start.isVisible().catch(() => false)) {
        await start.click().catch(() => {});
        await page.waitForTimeout(350);
      }
      const skip = page.locator('#tourSkip');
      if (await skip.isVisible().catch(() => false)) {
        await skip.click().catch(() => {});
        await page.waitForTimeout(200);
      }
    }
  };
  const push = async (event) => { await page.evaluate((e) => window.__chat.push(e), event); await page.waitForTimeout(90); };
  const end = async () => { await page.evaluate(() => window.__chat.end()); await page.waitForTimeout(500); };
  const snap = async () => page.evaluate(() => {
    const msg = [...document.querySelectorAll('.msg.assistant')].pop();
    const box = msg && msg.querySelector('.stepper');
    return {
      boxClass: box ? box.className : '',
      state: box ? (box.querySelector('.stepper-state')?.textContent || '') : '',
      headTag: box ? (box.querySelector('.stepper-head')?.tagName || '') : '',
      headExpanded: box ? (box.querySelector('.stepper-head')?.getAttribute('aria-expanded') || '') : '',
      standaloneStepsBoxes: msg ? msg.querySelectorAll('.steps-box').length : -1,
      phases: msg ? [...msg.querySelectorAll('.stepper-phase')].map((p) => ({
        id: p.dataset.phaseId,
        cls: p.className,
        title: p.querySelector('.stepper-title')?.textContent || '',
        detail: p.querySelector('.stepper-detail')?.textContent || '',
        count: p.querySelector('.stepper-phase-count')?.textContent || '',
        duration: p.querySelector('.stepper-phase-duration')?.textContent || '',
        durationLabel: p.querySelector('.stepper-phase-duration')?.getAttribute('aria-label') || '',
        badge: p.querySelector('.phase-archived')?.hidden ? '' : (p.querySelector('.phase-archived')?.textContent || ''),
        open: p.querySelector('.stepper-phase-details')?.open,
        fold: (() => {
          const f = p.querySelector('.steps-fold');
          return f ? { hidden: f.hidden, open: f.open,
            label: f.querySelector('.steps-fold-label')?.textContent || '',
            count: f.querySelectorAll('.steps-fold-list > .step-block').length } : null;
        })(),
        visibleSteps: [...p.querySelectorAll('.stepper-phase-steps > .step-block')].map((s) => s.querySelector('.step-label')?.textContent || ''),
        steps: [...p.querySelectorAll('.stepper-phase-steps .step-block')].map((s) => ({
          label: s.querySelector('.step-label')?.textContent || '',
          open: s.open,
          current: s.getAttribute('aria-current') || '',
          meta: s.querySelector('.step-meta')?.textContent || '',
          duration: s.querySelector('.step-duration')?.textContent || '',
          durationLabel: s.querySelector('.step-duration')?.getAttribute('aria-label') || '',
          tools: [...s.querySelectorAll('.step-tool-name')].map((x) => x.textContent),
        })),
      })) : [],
    };
  });
  const out = { snaps: {}, errors };

  await page.goto(base, { waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(1300);
  await dismissWelcome();
  await page.selectOption('#modeSelect', 'agent').catch(() => {});
  await page.locator('#input').fill('请完成一个分阶段任务');
  await page.locator('#sendBtn').click();
  await page.waitForFunction(() => !!window.__chat);
  await page.waitForTimeout(180);
  out.snaps.defaultStarted = await snap();

  await push({ type: 'step_start', index: 1, model: 'flash' });
  await push({ type: 'reasoning', content: '先检查目录。' });
  await push({ type: 'tool_call', index: 0, name: 'list_files', arguments: '{"path": "."}' });
  await push({ type: 'tool_result', index: 0, result: '共 8 个项目' });
  out.snaps.defaultStep = await snap();

  // progress_write normally arrives after the first step has already started under the default process.
  // The plan adopts that process and its steps instead of replacing or duplicating them.
  await push({ type: 'progress', phases: [
    { id: 'p1', title: '检查项目资料', status: 'in_progress', detail: '读取结构与素材', model: 'flash' },
    { id: 'p2', title: '生成交付物', status: 'pending', detail: '制作并校验', model: 'pro' },
  ]});
  out.snaps.planAdopted = await snap();

  await push({ type: 'step_start', index: 2, model: 'flash' });
  await push({ type: 'reasoning', content: '继续读取说明文件。' });
  await push({ type: 'tool_call', index: 1, name: 'read_file', arguments: '{"path": "README.md"}' });
  await push({ type: 'tool_result', index: 1, result: '说明已读取' });
  out.snaps.step2 = await snap();

  await push({ type: 'progress', phases: [
    { id: 'p1', title: '检查项目资料', status: 'completed', detail: '读取结构与素材', model: 'flash' },
    { id: 'p2', title: '生成交付物', status: 'in_progress', detail: '制作并校验', model: 'pro' },
  ]});
  out.snaps.process1Completed = await snap();

  await push({ type: 'step_start', index: 3, model: 'pro' });
  await push({ type: 'reasoning', content: '开始生成第一项成果。' });
  await push({ type: 'tool_call', index: 2, name: 'write_file', arguments: '{"path": "out/a.txt"}' });
  await push({ type: 'tool_result', index: 2, result: '已写入' });
  out.snaps.step3 = await snap();
  const liveMsg = page.locator('.msg.assistant').last();
  const phaseDurSel = '.stepper-phase[data-phase-id="p2"] .stepper-phase-duration';
  const stepDurSel = '.stepper-phase[data-phase-id="p2"] .stepper-phase-steps > .step-block.current .step-duration';
  const tickBefore = {
    phase: await liveMsg.locator(phaseDurSel).textContent(),
    step: await liveMsg.locator(stepDurSel).textContent(),
  };
  await page.waitForTimeout(1250);
  const tickAfter = {
    phase: await liveMsg.locator(phaseDurSel).textContent(),
    step: await liveMsg.locator(stepDurSel).textContent(),
  };
  out.timerTick = { before: tickBefore, after: tickAfter };
  out.snaps.step3AfterTick = await snap();

  // A background stream must keep collecting phases and steps while another session is in front.
  await page.locator('.session-tab').filter({ hasText: '备用会话' }).click();
  await page.waitForTimeout(200);
  await push({ type: 'progress', phases: [
    { id: 'p2', title: '生成交付物', status: 'completed', detail: '制作并校验', model: 'pro' },
  ]});
  await push({ type: 'progress', phases: [
    { id: 'p2', title: '复检并收尾', status: 'in_progress', detail: '核对结果', model: 'pro' },
  ]});
  await page.locator('.session-tab').filter({ hasText: '进程分组验证' }).click();
  await page.waitForTimeout(250);
  out.snaps.afterBackgroundUpdateAndReturn = await snap();

  await push({ type: 'step_start', index: 4, model: 'pro' });
  await push({ type: 'reasoning', content: '最后核对交付物。' });
  await push({ type: 'delta', content: '任务已经完成。' });
  out.snaps.step4 = await snap();
  await push({ type: 'done' });
  out.snaps.done = await snap();
  await end();
  await page.waitForTimeout(450);
  out.snaps.finalized = await snap();

  out.savedFirst = await page.evaluate(() => {
    const data = JSON.parse(localStorage.getItem('llm-chat-sessions-v1') || '{}');
    const session = (data.list || []).find((x) => x.id === 'process-groups-session');
    const msg = session && session.messages.find((x) => x.role === 'assistant');
    return msg ? {
      phases: msg.phases,
      steps: (msg.steps || []).map((s) => ({ label: s.label, phaseId: s.phaseId, tools: (s.items || []).map((i) => i.name),
        durationMs: s.durationMs, startedAtMs: s.startedAtMs })),
    } : null;
  });

  // A second user prompt receives its own default process; the first reply is untouched.
  await page.locator('#input').fill('再用一句话总结');
  await page.locator('#sendBtn').click();
  await page.waitForFunction(() => !!window.__chat);
  await page.waitForTimeout(150);
  await push({ type: 'step_start', index: 1, model: 'flash' });
  await push({ type: 'reasoning', content: '直接回答。' });
  await push({ type: 'delta', content: '已完成全部任务。' });
  out.snaps.secondPromptLive = await snap();
  await push({ type: 'done' });
  await end();
  await page.waitForTimeout(500);
  out.afterSecondPrompt = await page.evaluate(() => [...document.querySelectorAll('.msg.assistant')].map((msg) => ({
    state: msg.querySelector('.stepper-state')?.textContent || '',
    phases: [...msg.querySelectorAll('.stepper-phase')].map((p) => ({
      id: p.dataset.phaseId, cls: p.className, title: p.querySelector('.stepper-title')?.textContent || '',
      open: p.querySelector('.stepper-phase-details')?.open,
          steps: [...p.querySelectorAll('.stepper-phase-steps .step-block')].map((s) => ({
        label: s.querySelector('.step-label')?.textContent || '', open: s.open,
      })),
    })),
  })));

  // A send that ends without any event must not leave an empty assistant placeholder behind
  // merely because the implicit default process was created up front.
  await page.locator('#input').fill('连接失败也不留空占位');
  await page.locator('#sendBtn').click();
  await page.waitForFunction(() => !!window.__chat);
  await end();
  await page.waitForTimeout(300);
  out.afterFailedSend = await page.evaluate(() => ({
    assistants: document.querySelectorAll('.msg.assistant').length,
    users: document.querySelectorAll('.msg.user').length,
  }));

  // Reload restores both prompts with grouped, fully folded process boxes.
  await page.reload({ waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(1300);
  await dismissWelcome();
  const readStatic = async () => page.evaluate(() => [...document.querySelectorAll('.msg.assistant')].map((msg) => ({
    boxClass: msg.querySelector('.stepper')?.className || '',
    state: msg.querySelector('.stepper-state')?.textContent || '',
    headTag: msg.querySelector('.stepper-head')?.tagName || '',
    headExpanded: msg.querySelector('.stepper-head')?.getAttribute('aria-expanded') || '',
    phases: [...msg.querySelectorAll('.stepper-phase')].map((p) => ({
      id: p.dataset.phaseId, cls: p.className, title: p.querySelector('.stepper-title')?.textContent || '',
      count: p.querySelector('.stepper-phase-count')?.textContent || '',
      duration: p.querySelector('.stepper-phase-duration')?.textContent || '',
      durationLabel: p.querySelector('.stepper-phase-duration')?.getAttribute('aria-label') || '',
      badge: p.querySelector('.phase-archived')?.hidden ? '' : (p.querySelector('.phase-archived')?.textContent || ''),
      open: p.querySelector('.stepper-phase-details')?.open,
      fold: (() => {
        const f = p.querySelector('.steps-fold');
        return f ? { hidden: f.hidden, open: f.open,
          label: f.querySelector('.steps-fold-label')?.textContent || '',
          count: f.querySelectorAll('.steps-fold-list > .step-block').length } : null;
      })(),
      visibleSteps: [...p.querySelectorAll('.stepper-phase-steps > .step-block')].map((s) => s.querySelector('.step-label')?.textContent || ''),
      steps: [...p.querySelectorAll('.stepper-phase-steps .step-block')].map((s) => ({
        label: s.querySelector('.step-label')?.textContent || '', open: s.open,
        current: s.getAttribute('aria-current') || '',
        meta: s.querySelector('.step-meta')?.textContent || '',
        duration: s.querySelector('.step-duration')?.textContent || '',
        durationLabel: s.querySelector('.step-duration')?.getAttribute('aria-label') || '',
      })),
    })),
  })));
  out.afterReload = await readStatic();
  // Expand the box and the archived process: historical steps are still inspectable.
  await page.locator('.msg.assistant .stepper-head').first().click();
  await page.locator('.msg.assistant .stepper-phase[data-phase-id="p1"] .stepper-phase-head').first().click();
  await page.waitForTimeout(150);
  out.expandedReload = await readStatic();
  await page.locator('.msg.assistant').first().locator('.stepper-phase[data-phase-id="p1"] .steps-fold-summary').click();
  await page.waitForTimeout(150);
  out.expandedFold = await readStatic();

  // Legacy persisted messages (parallel phases + ungrouped steps) are migrated without losing steps.
  await page.evaluate(() => {
    const data = JSON.parse(localStorage.getItem('llm-chat-sessions-v1') || '{}');
    data.list.push({
      id: 'process-groups-legacy', runId: 'process-groups-legacy-run', title: '旧历史',
      createdAt: 1797800000000, updatedAt: 1797800000000, folder: '', mode: 'agent', context: '', fileChanges: {},
      messages: [
        { role: 'user', content: '旧问题' },
        { role: 'assistant', content: '旧回答', followups_disabled: true, interrupted: false,
          phases: [{ title: '旧进程 A', status: 'completed' }, { title: '旧进程 B', status: 'completed' }],
          steps: [
            { label: '步骤 1', model: 'flash', reason: '', items: [], meta: '', prompt: null },
            { label: '步骤 2', model: 'flash', reason: '', items: [], meta: '', prompt: null },
          ],
        },
      ],
    });
    data.current = 'process-groups-legacy';
    localStorage.setItem('llm-chat-sessions-v1', JSON.stringify(data));
  });
  await page.reload({ waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(1300);
  await dismissWelcome();
  out.legacy = await readStatic();
  out.errors = errors;
  fs.writeFileSync(resultPath, JSON.stringify(out, null, 2), 'utf8');
  await browser.close();
})().catch((e) => { console.error(e && e.stack || e); process.exit(1); });
"""
    script = (
        template.replace("__PW__", json.dumps(str(ROOT / "node_modules" / "playwright-core")))
        .replace("__BASE__", json.dumps(base))
        .replace("__SESSION__", json.dumps(session, ensure_ascii=False))
        .replace("__OTHER__", json.dumps(other, ensure_ascii=False))
        .replace("__RESULT__", json.dumps(str(result_path)))
        .replace("__CHROME__", json.dumps(chrome))
    )
    js_path.write_text(script, encoding="utf-8")
    proc = subprocess.run([node, str(js_path)], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=90)
    assert proc.returncode == 0, proc.stderr[-4000:]
    out = json.loads(result_path.read_text(encoding="utf-8"))
    assert out["errors"] == []
    snaps = out["snaps"]

    # Every prompt immediately has a process list and timed process; even before progress_write.
    default = snaps["defaultStarted"]
    assert default["boxClass"] == "stepper" and default["state"] == "运行中"
    assert default["headTag"] == "BUTTON" and default["headExpanded"] == "true"
    assert len(default["phases"]) == 1
    assert default["phases"][0]["id"] == "__default__"
    assert default["phases"][0]["title"] == "处理本次请求"
    assert _duration_seconds(default["phases"][0]["duration"]) is not None
    assert default["phases"][0]["durationLabel"] == "阶段用时: " + default["phases"][0]["duration"]
    assert default["standaloneStepsBoxes"] == 0

    default_step = snaps["defaultStep"]
    assert default_step["state"] == "运行中 · 步骤 1"
    assert [p["id"] for p in default_step["phases"]] == ["__default__"]
    dstep = default_step["phases"][0]["steps"][0]
    assert dstep["tools"] == ["list_files"]
    assert dstep["meta"] == "浏览 工作目录"
    assert _duration_seconds(dstep["duration"]) is not None
    assert dstep["durationLabel"] == "步骤用时: " + dstep["duration"]
    assert [s["open"] for s in default_step["phases"][0]["steps"]] == [True]
    assert default_step["phases"][0]["fold"]["hidden"] is True

    plan = snaps["planAdopted"]
    assert [(p["id"], p["title"]) for p in plan["phases"]] == [("p1", "检查项目资料"), ("p2", "生成交付物")]
    assert ["running" in p["cls"].split() for p in plan["phases"]] == [True, False]
    assert ["pending" in p["cls"].split() for p in plan["phases"]] == [False, True]
    assert plan["phases"][0]["open"] is True and plan["phases"][0]["count"] == "1 步骤"
    assert _duration_seconds(plan["phases"][0]["duration"]) is not None
    assert plan["phases"][1]["duration"] == "—"
    assert plan["phases"][1]["durationLabel"] == "阶段用时: 尚未开始"
    assert plan["phases"][0]["fold"]["hidden"] is True
    assert plan["phases"][0]["visibleSteps"] == ["步骤 1"]
    assert [(s["label"], s["open"], s["current"], s["tools"], s["meta"]) for s in plan["phases"][0]["steps"]] == [
        ("步骤 1", True, "step", ["list_files"], "浏览 工作目录"),
    ]
    assert plan["phases"][1]["steps"] == []

    step2 = snaps["step2"]
    p1 = step2["phases"][0]
    assert p1["open"] is True
    assert [(s["label"], s["open"]) for s in p1["steps"]] == [("步骤 1", False), ("步骤 2", True)]
    assert [s["current"] for s in p1["steps"]] == ["", "step"]
    assert [s["meta"] for s in p1["steps"]] == ["浏览 工作目录", "读取 README.md"]
    assert all(_duration_seconds(s["duration"]) is not None for s in p1["steps"])
    assert p1["fold"] == {"hidden": False, "open": False, "label": "展开 1 个已折叠步骤", "count": 1}
    assert p1["visibleSteps"] == ["步骤 2"]
    assert step2["state"] == "运行中 · 步骤 2"
    assert p1["steps"][1]["tools"] == ["read_file"]

    done_p1 = snaps["process1Completed"]
    p1, p2 = done_p1["phases"]
    assert "done" in p1["cls"].split()
    assert p1["open"] is False and [s["open"] for s in p1["steps"]] == [False, False]
    assert [s["current"] for s in p1["steps"]] == ["", ""]
    assert p1["fold"] == {"hidden": False, "open": False, "label": "展开 2 个已折叠步骤", "count": 2}
    assert p1["visibleSteps"] == []
    assert _duration_seconds(p1["duration"]) is not None
    assert len(p1["steps"]) == 2 and "running" in p2["cls"].split()
    assert p2["open"] is False and p2["steps"] == []
    assert _duration_seconds(p2["duration"]) is not None

    step3 = snaps["step3"]
    p1, p2 = step3["phases"]
    assert p1["open"] is False and [s["open"] for s in p1["steps"]] == [False, False]
    assert p2["open"] is True
    assert [(s["label"], s["open"], s["meta"]) for s in p2["steps"]] == [("步骤 3", True, "写入 out/a.txt")]
    assert p2["fold"]["hidden"] is True and p2["visibleSteps"] == ["步骤 3"]
    assert _duration_seconds(p2["duration"]) is not None
    assert _duration_seconds(p2["steps"][0]["duration"]) is not None

    tick = out["timerTick"]
    assert _duration_seconds(tick["after"]["phase"]) > _duration_seconds(tick["before"]["phase"])
    assert _duration_seconds(tick["after"]["step"]) > _duration_seconds(tick["before"]["step"])

    bg = snaps["afterBackgroundUpdateAndReturn"]
    p2, p1 = bg["phases"]
    assert (p2["id"], p2["title"]) == ("p2", "复检并收尾")
    assert "running" in p2["cls"].split() and p2["open"] is True
    assert [(s["label"], s["open"]) for s in p2["steps"]] == [("步骤 3", True)]
    assert p2["fold"]["hidden"] is True and p2["visibleSteps"] == ["步骤 3"]
    assert p1["id"] == "p1" and "archived" in p1["cls"].split()
    assert p1["badge"] == "历史" and p1["open"] is False
    assert [s["label"] for s in p1["steps"]] == ["步骤 1", "步骤 2"]
    assert [s["open"] for s in p1["steps"]] == [False, False]
    assert p1["fold"]["label"] == "展开 2 个已折叠步骤" and p1["fold"]["count"] == 2
    assert p1["visibleSteps"] == []
    assert _duration_seconds(p1["duration"]) is not None

    step4 = snaps["step4"]
    p2, p1 = step4["phases"]
    assert [(s["label"], s["open"]) for s in p2["steps"]] == [("步骤 3", False), ("步骤 4", True)]
    assert p2["fold"] == {"hidden": False, "open": False, "label": "展开 1 个已折叠步骤", "count": 1}
    assert p2["visibleSteps"] == ["步骤 4"]
    assert [s["meta"] for s in p2["steps"]] == ["写入 out/a.txt", "思考并生成答复"]
    assert p1["open"] is False and len(p1["steps"]) == 2

    done = snaps["done"]
    assert "collapsed" in done["boxClass"].split() and done["state"] == "已完成"
    assert done["headExpanded"] == "false"
    assert all(not p["open"] for p in done["phases"])
    assert all(not s["open"] for p in done["phases"] for s in p["steps"])
    assert all(not s["current"] for p in done["phases"] for s in p["steps"])
    assert all(p["fold"]["open"] is False and p["fold"]["hidden"] is False for p in done["phases"])
    assert all(p["visibleSteps"] == [] for p in done["phases"])
    assert all(_duration_seconds(s["duration"]) is not None for p in done["phases"] for s in p["steps"])
    assert all(_duration_seconds(p["duration"]) is not None for p in done["phases"])
    assert [(p["id"], p["title"], p["fold"]["count"], p["fold"]["label"]) for p in done["phases"]] == [
        ("p2", "复检并收尾", 2, "展开 2 个已折叠步骤"),
        ("p1", "检查项目资料", 2, "展开 2 个已折叠步骤"),
    ]
    assert [(p["id"], p["title"], sum(len(s["tools"]) for s in p["steps"])) for p in done["phases"]] == [
        ("p2", "复检并收尾", 1), ("p1", "检查项目资料", 2),
    ]

    saved = out["savedFirst"]
    assert [(p["id"], p["archived"], p["status"]) for p in saved["phases"]] == [
        ("p2", False, "completed"), ("p1", True, "completed"),
    ]
    assert all("activeSinceMs" not in p and p.get("durationMs", 0) > 0 for p in saved["phases"])
    assert [(s["label"], s["phaseId"]) for s in saved["steps"]] == [
        ("步骤 1", "p1"), ("步骤 2", "p1"), ("步骤 3", "p2"), ("步骤 4", "p2"),
    ]
    assert all(s.get("durationMs", 0) > 0 and s.get("startedAtMs", 0) > 0 for s in saved["steps"])

    second = snaps["secondPromptLive"]
    assert second["phases"][0]["id"] == "__default__" and second["phases"][0]["title"] == "处理本次请求"
    assert [s["open"] for s in second["phases"][0]["steps"]] == [True]
    assert second["phases"][0]["steps"][0]["meta"] == "思考并生成答复"
    assert _duration_seconds(second["phases"][0]["steps"][0]["duration"]) is not None
    assert _duration_seconds(second["phases"][0]["duration"]) is not None
    assert second["state"] == "运行中 · 步骤 1"
    msgs = out["afterSecondPrompt"]
    assert len(msgs) == 2
    assert [p["id"] for p in msgs[0]["phases"]] == ["p2", "p1"]
    assert [p["id"] for p in msgs[1]["phases"]] == ["__default__"]
    assert all(not p["open"] for msg in msgs for p in msg["phases"])
    assert all(msg["state"] == "已完成" for msg in msgs)
    assert out["afterFailedSend"] == {"assistants": 2, "users": 4}

    reloaded = out["afterReload"]
    assert len(reloaded) == 2 and all("collapsed" in m["boxClass"].split() for m in reloaded)
    assert all(m["headTag"] == "BUTTON" and m["headExpanded"] == "false" for m in reloaded)
    assert [(p["id"], p["title"]) for p in reloaded[0]["phases"]] == [("p2", "复检并收尾"), ("p1", "检查项目资料")]
    rp2, rp1 = reloaded[0]["phases"]
    assert "archived" in rp1["cls"].split()
    assert [s["label"] for s in rp1["steps"]] == ["步骤 1", "步骤 2"]
    assert [s["meta"] for s in rp1["steps"]] == ["浏览 工作目录", "读取 README.md"]
    assert [s["meta"] for s in rp2["steps"]] == ["写入 out/a.txt", "思考并生成答复"]
    assert all(_duration_seconds(s["duration"]) is not None for p in reloaded[0]["phases"] for s in p["steps"])
    assert all(_duration_seconds(p["duration"]) is not None for p in reloaded[0]["phases"])
    assert rp2["fold"] == {"hidden": False, "open": False, "label": "展开 2 个已折叠步骤", "count": 2}
    assert rp1["fold"] == {"hidden": False, "open": False, "label": "展开 2 个已折叠步骤", "count": 2}
    assert rp2["visibleSteps"] == [] and rp1["visibleSteps"] == []
    assert all(not p["open"] for m in reloaded for p in m["phases"])
    assert all(not s["open"] for m in reloaded for p in m["phases"] for s in p["steps"])
    assert reloaded[1]["phases"][0]["id"] == "__default__" and len(reloaded[1]["phases"][0]["steps"]) == 1
    assert reloaded[1]["phases"][0]["fold"]["count"] == 1
    assert reloaded[1]["phases"][0]["steps"][0]["meta"] == "思考并生成答复"
    assert _duration_seconds(reloaded[1]["phases"][0]["steps"][0]["duration"]) is not None

    expanded = out["expandedReload"][0]
    assert "collapsed" not in expanded["boxClass"].split()
    assert expanded["headExpanded"] == "true"
    assert expanded["phases"][0]["open"] is False
    archived = next(p for p in expanded["phases"] if p["id"] == "p1")
    assert archived["open"] is True and [s["open"] for s in archived["steps"]] == [False, False]
    assert archived["fold"]["open"] is False
    expanded_fold = next(p for p in out["expandedFold"][0]["phases"] if p["id"] == "p1")
    assert expanded_fold["fold"]["open"] is True
    assert expanded_fold["fold"]["label"] == "收起这 2 个步骤"
    assert [s["open"] for s in expanded_fold["steps"]] == [False, False]

    legacy = out["legacy"][0]
    assert [p["id"] for p in legacy["phases"]] == ["legacy-phase-1", "legacy-phase-2", "__legacy__"]
    assert [s["label"] for s in legacy["phases"][2]["steps"]] == ["步骤 1", "步骤 2"]
    assert "archived" in legacy["phases"][2]["cls"].split()
    assert all(not p["open"] for p in legacy["phases"])
    assert legacy["phases"][2]["fold"] == {"hidden": False, "open": False, "label": "展开 2 个已折叠步骤", "count": 2}
    assert legacy["phases"][2]["duration"] == "—"
    assert legacy["phases"][2]["durationLabel"] == "阶段用时: 用时未记录"
    assert all(s["duration"] == "—" and s["meta"] == "思考并生成答复" for s in legacy["phases"][2]["steps"])
    assert all(s["durationLabel"] == "步骤用时: 用时未记录" for s in legacy["phases"][2]["steps"])
    assert legacy["phases"][0]["fold"]["hidden"] is True
    assert out["errors"] == []


def test_many_step_phase_refolds_old_steps_and_keeps_scroll_controls_in_sync(
        monkeypatch, isolated_server, tmp_path):
    node = shutil.which("node")
    chrome = _find_chrome()
    if not node or not chrome:
        pytest.skip("Node.js and Chrome/Chromium are required for the long-phase scroll test")
    base, workspace = isolated_server
    monkeypatch.setattr(server.Handler, "log_message", lambda *args, **kwargs: None)
    session = {
        "id": "long-phase-session", "runId": "long-phase-run", "title": "长阶段滚动验证",
        "createdAt": 1797900000000, "updatedAt": 1797900000000, "folder": str(workspace),
        "mode": "agent", "context": "", "fileChanges": {}, "messages": [],
    }
    js_path = tmp_path / "long-phase.cjs"
    result_path = tmp_path / "long-phase.json"
    template = r"""
const fs = require('fs');
const { chromium } = require(__PW__);
const base = __BASE__, session = __SESSION__, resultPath = __RESULT__;
(async () => {
  const browser = await chromium.launch({ headless: true, executablePath: __CHROME__ });
  const context = await browser.newContext({ viewport: { width: 1629, height: 466 }, deviceScaleFactor: 1 });
  await context.addInitScript((initial) => {
    localStorage.setItem('llm-chat-tour-disabled', '1');
    if (!localStorage.getItem('llm-chat-sessions-v1')) localStorage.setItem('llm-chat-sessions-v1', JSON.stringify({ current: initial.id, list: [initial] }));
    const realFetch = window.fetch.bind(window);
    window.fetch = async (input, init) => {
      const url = typeof input === 'string' ? input : (input && input.url) || '';
      if (url === '/chat') return new Response(new ReadableStream({ start(c) {
        const enc = new TextEncoder();
        window.__chat = { push(e) { c.enqueue(enc.encode('data: ' + JSON.stringify(e) + '\n\n')); }, end() { try { c.close(); } catch (_) {} } };
      } }), { status: 200, headers: { 'Content-Type': 'text/event-stream' } });
      if (url.includes('/api/chat/followups')) return new Response(JSON.stringify({ ok: true, followups: [] }), { status: 200, headers: { 'Content-Type': 'application/json' } });
      if (url.includes('/api/chat-history')) {
        const method = String((init && init.method) || 'GET').toUpperCase();
        return new Response(JSON.stringify(method === 'POST' ? { ok: true } : { ok: true, history: null }), { status: 200, headers: { 'Content-Type': 'application/json' } });
      }
      return realFetch(input, init);
    };
  }, session);
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push('pageerror: ' + e.message));
  page.on('console', m => { if (m.type() === 'error') errors.push('console: ' + m.text()); });
  await page.goto(base, { waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(1300);
  for (let i = 0; i < 3; i++) {
    for (const sel of ['#welcomeStart', '#folderIntroSkip', '#folderIntroClose', '#tourSkip', '#keyModalClose', '#setupSkip']) {
      const el = page.locator(sel);
      if (await el.isVisible().catch(() => false)) { await el.click().catch(() => {}); await page.waitForTimeout(220); }
    }
  }
  await page.selectOption('#modeSelect', 'agent').catch(() => {});
  await page.locator('#input').fill('长步骤阶段滚动测试');
  await page.locator('#sendBtn').click();
  await page.waitForFunction(() => !!window.__chat);
  const push = async (event, wait = 0) => { await page.evaluate(e => window.__chat.push(e), event); if (wait) await page.waitForTimeout(wait); };
  await push({ type: 'progress', phases: [
    { id: 'p1', title: '阶段 A：前置处理', status: 'completed', detail: '已完成的前置阶段', model: 'flash' },
    { id: 'p2', title: '阶段 B：长步骤测试', status: 'in_progress', detail: '包含大量步骤', model: 'pro' },
    { id: 'p3', title: '阶段 C：后续处理', status: 'pending', detail: '尚未开始', model: 'flash' },
  ] }, 60);
  for (let i = 1; i <= 45; i++) {
    await push({ type: 'step_start', index: i, model: 'pro' }, 10);
    await push({ type: 'tool_call', index: i, name: (i % 3 === 0 ? 'write_file' : 'run_command'),
      arguments: i % 3 === 0 ? '{"path":"医/scripts/probe_' + i + '.py"}' : '{"command":"python -B 医/scripts/probe_' + i + '.py","timeout":120}' });
    await push({ type: 'tool_result', index: i, result: 'ok' });
  }
  await push({ type: 'reasoning', content: '正在继续处理当前步骤。' }, 150);
  const read = async () => page.evaluate(() => {
    const chat = document.getElementById('chat'); const btn = document.getElementById('scrollDown');
    const msg = [...document.querySelectorAll('.msg.assistant')].pop();
    const p2 = msg && msg.querySelector('.stepper-phase[data-phase-id="p2"]');
    const fold = p2 && p2.querySelector('.steps-fold');
    return {
      chat: { clientHeight: chat.clientHeight, scrollHeight: chat.scrollHeight, scrollTop: chat.scrollTop,
              max: chat.scrollHeight - chat.clientHeight },
      button: getComputedStyle(btn).display,
      p2: p2 ? {
        cls: p2.className, open: p2.querySelector('.stepper-phase-details').open,
        duration: p2.querySelector('.stepper-phase-duration')?.textContent || '',
        fold: fold ? { hidden: fold.hidden, open: fold.open, label: fold.querySelector('.steps-fold-label')?.textContent || '',
          count: fold.querySelectorAll('.steps-fold-list > .step-block').length } : null,
        visible: [...p2.querySelectorAll('.stepper-phase-steps > .step-block')].map(e => e.querySelector('.step-label')?.textContent || ''),
        steps: [...p2.querySelectorAll('.stepper-phase-steps .step-block')].map(e => ({
          label: e.querySelector('.step-label')?.textContent || '', open: e.open,
          current: e.getAttribute('aria-current') || '', meta: e.querySelector('.step-meta')?.textContent || '',
          duration: e.querySelector('.step-duration')?.textContent || '',
        })),
      } : null,
      p3: msg ? {
        duration: msg.querySelector('.stepper-phase[data-phase-id="p3"] .stepper-phase-duration')?.textContent || '',
      } : null,
    };
  });
  const out = { errors };
  out.folded = await read();
  // Welcome/onboarding can finish asynchronously behind a large mock stream; dismiss it before
  // sending pointer input so the modal never intercepts the wheel at the chat.
  for (let i = 0; i < 4; i++) {
    for (const sel of ['#welcomeStart', '#folderIntroSkip', '#folderIntroClose', '#tourSkip', '#keyModalClose', '#setupSkip']) {
      const el = page.locator(sel);
      if (await el.isVisible().catch(() => false)) { await el.click().catch(() => {}); await page.waitForTimeout(220); }
    }
  }
  // A long running phase still overflows after folding: the bottom button must be visible and both
  // wheel and button scrolling must reach the true maximum instead of stopping early.
  await page.mouse.move(1200, 200);
  await page.mouse.wheel(0, 5000);
  await page.waitForTimeout(350);
  out.afterWheel = await read();
  await page.evaluate(() => { document.getElementById('chat').scrollTop = 0; });
  await page.waitForTimeout(250);
  out.topAgain = await read();
  for (let i = 0; i < 3; i++) {
    for (const sel of ['#welcomeStart', '#folderIntroSkip', '#folderIntroClose', '#tourSkip', '#keyModalClose', '#setupSkip']) {
      const el = page.locator(sel);
      if (await el.isVisible().catch(() => false)) { await el.click().catch(() => {}); await page.waitForTimeout(220); }
    }
  }
  await page.locator('.msg.assistant .stepper-phase[data-phase-id="p2"] .steps-fold-summary').click();
  await page.waitForTimeout(250);
  out.expandedFold = await read();
  await page.evaluate(() => { document.getElementById('chat').scrollTop = 0; });
  await page.waitForTimeout(250);
  out.beforeButton = await read();
  await page.locator('#scrollDown').click();
  await page.waitForTimeout(350);
  out.afterButton = await read();
  // A newly arriving step must close the manually expanded fold again and show only the new step.
  await push({ type: 'step_start', index: 46, model: 'pro' }, 180);
  out.newStep = await read();
  out.errors = errors;
  fs.writeFileSync(resultPath, JSON.stringify(out, null, 2), 'utf8');
  await browser.close();
})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
"""
    script = (
        template.replace("__PW__", json.dumps(str(ROOT / "node_modules" / "playwright-core")))
        .replace("__BASE__", json.dumps(base))
        .replace("__SESSION__", json.dumps(session, ensure_ascii=False))
        .replace("__RESULT__", json.dumps(str(result_path)))
        .replace("__CHROME__", json.dumps(chrome))
    )
    js_path.write_text(script, encoding="utf-8")
    proc = subprocess.run([node, str(js_path)], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=120)
    assert proc.returncode == 0, proc.stderr[-4000:]
    out = json.loads(result_path.read_text(encoding="utf-8"))
    assert out["errors"] == []

    folded = out["folded"]
    p2 = folded["p2"]
    assert p2["open"] is True
    assert p2["fold"] == {"hidden": False, "open": False, "label": "展开 44 个已折叠步骤", "count": 44}
    assert p2["visible"] == ["步骤 45"]
    assert len(p2["steps"]) == 45
    assert [(s["label"], s["open"], s["current"]) for s in p2["steps"][-2:]] == [
        ("步骤 44", False, ""), ("步骤 45", True, "step"),
    ]
    assert all(not s["open"] for s in p2["steps"][:-1])
    assert p2["steps"][-2]["meta"] == "运行脚本 probe_44.py"
    assert p2["steps"][-1]["meta"] == "写入 医/scripts/probe_45.py"
    assert _duration_seconds(p2["duration"]) is not None
    assert all(_duration_seconds(s["duration"]) is not None for s in p2["steps"])
    assert folded["p3"]["duration"] == "—"
    assert folded["chat"]["max"] > 0
    assert folded["chat"]["scrollTop"] < folded["chat"]["max"] - 80
    assert folded["button"] == "grid"

    after_wheel = out["afterWheel"]
    assert after_wheel["chat"]["scrollTop"] == after_wheel["chat"]["max"]
    assert after_wheel["button"] == "none"
    assert out["topAgain"]["button"] == "grid"

    expanded = out["expandedFold"]
    assert expanded["p2"]["fold"]["open"] is True
    assert expanded["p2"]["fold"]["count"] == 44
    assert expanded["p2"]["fold"]["label"] == "收起这 44 个步骤"
    assert expanded["p2"]["visible"] == ["步骤 45"]
    assert expanded["chat"]["scrollHeight"] > folded["chat"]["scrollHeight"]
    assert out["beforeButton"]["button"] == "grid"
    after_button = out["afterButton"]
    assert after_button["chat"]["scrollTop"] == after_button["chat"]["max"]
    assert after_button["button"] == "none"

    new_step = out["newStep"]
    assert new_step["p2"]["fold"] == {"hidden": False, "open": False, "label": "展开 45 个已折叠步骤", "count": 45}
    assert new_step["p2"]["visible"] == ["步骤 46"]
    assert [(s["label"], s["open"], s["current"]) for s in new_step["p2"]["steps"][-2:]] == [
        ("步骤 45", False, ""), ("步骤 46", True, "step"),
    ]
    assert new_step["p2"]["steps"][-1]["meta"] == "思考并生成答复"
