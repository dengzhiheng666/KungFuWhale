#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""make_listening_workbook.py — 逐句人工听审工作台（v1.20.0）

生成两样东西：
  1) audio/listening-audit.csv   逐句听审表骨架（每个口播 cue 一行；已有文件默认保留已填内容、只补新 cue）
  2) audio/listening-workbook.html  离线单文件听审工作台：内嵌每句音频（data URI）、字幕原文、tts_text、
     多音字风险词与预期读音；听审人逐句完整试听后填 heard_text / verdict，点「导出 CSV」得到可交门禁的
     audio/listening-audit.csv（再由 check_listening_audit.py 校验）。

用法（从 W 运行，P=W/<汉字>）：
  python -B "<S>/scripts/make_listening_workbook.py" --project "<汉字>"
  python -B "<S>/scripts/make_listening_workbook.py" --script "坏/script/script.json" --audio-dir "坏/audio/lines" \
      --audit-out "坏/audio/listening-audit.csv" --html-out "坏/audio/listening-workbook.html"
选项：--force 重建 CSV（清空旧内容，谨慎）；--no-html 只写 CSV；--no-csv 只写 HTML。
"""
from __future__ import annotations

import argparse
import base64
import csv
import html
import json
import sys
from datetime import datetime
from pathlib import Path

COLS = ["cue_id", "speaker", "text", "tts_text", "polyphone_terms", "audio_file", "listener", "listened_at",
        "listened_full", "heard_text", "polyphone_heard", "verdict", "issue", "action", "retake_file",
        "re_listened_at", "human_attestation", "notes"]


def log(*a):
    print(*a, flush=True)


def load_cues(script_path: Path):
    data = json.loads(script_path.read_text(encoding="utf-8-sig"))
    cues = data.get("cues", data if isinstance(data, list) else [])
    return [c for c in cues if str(c.get("kind", "speech")) != "pause"]


def load_poly(audit_path: Path):
    """cue_id -> [(term, expected)] from pronunciation-audit.csv (if present)."""
    out: dict[str, list[tuple[str, str]]] = {}
    if not audit_path.exists():
        return out
    try:
        with open(audit_path, "r", encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                cid = (r.get("cue_id") or "").strip()
                term = (r.get("review_term") or "").strip()
                exp = (r.get("expected_reading_here") or "").strip()
                if cid and term:
                    out.setdefault(cid, []).append((term, exp))
    except Exception as exc:  # noqa: BLE001
        log("WARN cannot read pronunciation-audit.csv:", exc)
    return out


def find_audio(audio_dir: Path, cid: str) -> Path | None:
    for ext in (".wav", ".mp3", ".m4a", ".ogg"):
        p = audio_dir / (cid + ext)
        if p.exists() and p.stat().st_size > 500:
            return p
    return None


def read_existing(audit_path: Path) -> dict[str, dict]:
    out: dict[str, dict] = {}
    if not audit_path.exists():
        return out
    try:
        with open(audit_path, "r", encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                cid = (r.get("cue_id") or "").strip()
                if cid:
                    out[cid] = {k: (r.get(k) or "") for k in COLS}
    except Exception as exc:  # noqa: BLE001
        log("WARN cannot read existing listening-audit.csv:", exc)
    return out


def write_csv(path: Path, rows: list[dict]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in COLS})


def build_rows(cues, poly, audio_dir: Path, existing: dict[str, dict], force: bool):
    rows, missing = [], []
    for c in cues:
        cid = c["id"]
        audio = find_audio(audio_dir, cid)
        if not audio:
            missing.append(cid)
        old = {} if force else existing.get(cid, {})
        polys = poly.get(cid, [])
        row = {k: old.get(k, "") for k in COLS}
        row.update({
            "cue_id": cid, "speaker": c.get("speaker", ""), "text": c.get("text", ""),
            "tts_text": c.get("tts_text") or c.get("text", ""),
            "polyphone_terms": "；".join(f"{t}（{e}）" if e else t for t, e in polys),
            "audio_file": f"audio/lines/{audio.name}" if audio else "",
        })
        if not row["verdict"]:
            row["verdict"] = "pending"
        rows.append(row)
    return rows, missing


HTML_HEAD = r"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__</title>
<style>
:root{--bg:#071b1d;--card:#0d2a2b;--line:rgba(232,184,106,.3);--gold:#e8b86a;--paper:#f4efe3;--red:#e0705a;--ok:#6fd3a6}
*{box-sizing:border-box}body{margin:0;background:linear-gradient(135deg,#071b1d,#0b2526 55%,#07191b);color:var(--paper);font:15px/1.6 "Microsoft YaHei","PingFang SC",sans-serif}
header{position:sticky;top:0;z-index:9;background:rgba(4,18,20,.96);border-bottom:1px solid var(--line);padding:14px 4vw 10px}
h1{margin:0 0 4px;font-size:22px;color:var(--gold)}.rule{margin:0 0 8px;font-size:13px;color:#ffd9a6}
.bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.bar input{background:#0a2325;border:1px solid var(--line);color:var(--paper);border-radius:8px;padding:6px 10px;font-size:14px;width:190px}
button{background:#123b3c;border:1px solid var(--line);color:var(--gold);border-radius:8px;padding:6px 12px;font-size:14px;cursor:pointer}
button:hover{background:#1a4d4e}button.primary{background:var(--gold);color:#1a2424;font-weight:700}
#progress{margin-left:auto;color:#ffe2ad;font-weight:700}
main{max-width:1100px;margin:0 auto;padding:14px 3vw 60px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px 16px;margin:10px 0}
.card.done{border-color:var(--ok)}.card.bad{border-color:var(--red)}
.head{display:flex;gap:10px;align-items:center;flex-wrap:wrap}.id{font:700 15px Georgia,serif;color:var(--gold)}
.spk{font-size:12px;padding:1px 8px;border-radius:9px;background:#123b3c;color:#9fe3d6}.dur{font-size:12px;color:#9fb3ab}
.pill{margin-left:auto;font-size:12px;padding:2px 9px;border-radius:9px;background:#243b3b;color:#cfe}
.card.done .pill{background:#1d5c4a;color:#d9ffe9}.card.bad .pill{background:#5c2a1d;color:#ffd9cf}
.txt{font-size:17px;font-weight:700;margin:6px 0 2px}.tts{font-size:13px;color:#a9c4bc;margin:0 0 4px}
.poly{font-size:13px;color:#ffe2ad;margin:2px 0}.poly b{color:var(--gold)}
audio{width:100%;height:36px;margin:6px 0}
.fields{display:grid;grid-template-columns:repeat(12,1fr);gap:6px 8px;margin-top:4px}
.fields label{font-size:12px;color:#9fb3ab;display:flex;flex-direction:column;gap:2px}
.fields input,.fields select{background:#0a2325;border:1px solid var(--line);color:var(--paper);border-radius:7px;padding:5px 8px;font-size:14px}
.c2{grid-column:span 2}.c3{grid-column:span 3}.c4{grid-column:span 4}.c6{grid-column:span 6}.c12{grid-column:span 12}
.chk{flex-direction:row!important;align-items:center;gap:6px;font-size:14px!important;color:var(--paper)!important;padding-top:16px}
.chk input{width:18px;height:18px}
.hint{font-size:12px;color:#8fa8a0;margin-top:8px}
</style></head><body>
<header>
<h1>逐句人工听审工作台 · 汉字「__CHAR__」</h1>
<p class="rule">必须由<b>真人听审人</b>戴耳机/音箱逐句<b>完整试听</b>后填写；ASR / F0 只是机器预检，不能代替人耳。结论只能是 ok（读对）/ corrected（已重录并复听）；有问题的句子先填 wrong，重录后必须再听一遍再改 corrected。听审人须填真实姓名，不得填 AI / 自动 / 脚本。</p>
<div class="bar">
<label>听审人（真实姓名）：<input id="listener" placeholder="例如：张工"></label>
<label style="font-size:13px"><input type="checkbox" id="attest"> 本人亲耳逐句试听，以上结论属实</label>
<button id="playAll">▶ 连续播放全部</button><button id="stopAll">■ 停止</button>
<button id="export" class="primary">⬇ 导出 listening-audit.csv</button>
<button id="clear">清空本页记录</button>
<span id="progress">已听 0 / __N__</span><span id="saveState" style="font-size:12px;color:#8fa8a0"></span>
</div>
</header><main id="list"></main>
<p class="hint">提示：记录自动保存在本浏览器 localStorage；导出后用导出的 CSV 覆盖 <code>audio/listening-audit.csv</code>，再运行 <code>check_listening_audit.py --project &lt;汉字&gt;</code>。若重录了某句，必须重新完整试听该句并更新 listened_at / re_listened_at。</p>
<script>
const CUES = __CUES__;
const COLS = __COLS__;
const KEY = 'hanzi-listening-__CHAR__-v1';
let state = {};
try { state = JSON.parse(localStorage.getItem(KEY) || '{}'); } catch (e) { state = {}; }
function save() { localStorage.setItem(KEY, JSON.stringify(state)); document.getElementById('saveState').textContent = '已自动保存 ' + new Date().toLocaleTimeString(); }
</script>
</body></html>"""


JS_MAIN = r"""
const list = document.getElementById('list');
const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const SPK = {narrator:'字侦探', azha:'阿查', ziling:'字灵', curator:'老馆长'};
const ATTEST_KEY = KEY + '-attest';
const $ = id => document.getElementById(id);
CUES.forEach(c => {
  const st = state[c.id] || {};
  const card = document.createElement('div'); card.className = 'card'; card.id = 'card-' + c.id;
  card.innerHTML =
   '<div class="head"><span class="id">' + esc(c.id) + '</span><span class="spk">' + esc(SPK[c.speaker] || c.speaker) + '</span><span class="dur">' + esc(c.dur || '') + '</span><span class="pill" id="pill-' + c.id + '">' + esc(st.verdict || 'pending') + '</span></div>' +
   '<p class="txt">' + esc(c.text) + '</p>' +
   (c.ttsText && c.ttsText !== c.text ? '<p class="tts">TTS 文本：' + esc(c.ttsText) + '</p>' : '') +
   (c.poly && c.poly.length ? '<p class="poly">多音字 / 风险词（预期读音）：<b>' + c.poly.map(esc).join('　') + '</b></p>' : '') +
   (c.audio ? '<audio id="au-' + c.id + '" controls preload="none" src="' + c.audio + '"></audio>' : '<p class="tts" style="color:#e0705a">缺少音频文件：' + esc(c.audioFile || c.id) + '</p>') +
   '<div class="fields">' +
   '<label class="chk c2"><input type="checkbox" id="full-' + c.id + '"' + (st.listened_full === 'yes' ? ' checked' : '') + '>已完整试听</label>' +
   '<label class="c3">听到的内容（关键处）<input id="heard-' + c.id + '" value="' + esc(st.heard_text || '') + '" placeholder="照实记下你听到的"></label>' +
   '<label class="c3">多音字 / 风险词实际读音<input id="poly-' + c.id + '" value="' + esc(st.polyphone_heard || '') + '" placeholder="例：读 dú ✓"></label>' +
   '<label class="c2">结论<select id="verdict-' + c.id + '"><option value="pending">pending</option><option value="ok">ok 读对</option><option value="corrected">corrected 重录复听</option><option value="wrong">wrong 有问题</option></select></label>' +
   '<label class="c4">问题（wrong / corrected 必填）<input id="issue-' + c.id + '" value="' + esc(st.issue || '') + '"></label>' +
   '<label class="c4">处理（改写 / 重录说明）<input id="action-' + c.id + '" value="' + esc(st.action || '') + '"></label>' +
   '<label class="c4">重录文件（corrected 必填）<input id="retake-' + c.id + '" value="' + esc(st.retake_file || '') + '" placeholder="audio/lines/xx.wav"></label>' +
   '<label class="c2">复听时间<input id="relisten-' + c.id + '" value="' + esc(st.re_listened_at || '') + '" placeholder="2026-12-24T18:00"></label>' +
   '</div>';
  list.appendChild(card);
  $('verdict-' + c.id).value = st.verdict || 'pending';
  card.querySelectorAll('input,select').forEach(el => {
    el.addEventListener('input', () => { collect(c); save(); paint(c); });
    el.addEventListener('change', () => { collect(c); save(); paint(c); });
  });
  const au = $('au-' + c.id);
  if (au) au.addEventListener('ended', () => { $('full-' + c.id).checked = true; collect(c); save(); paint(c); if (playing) playNext(); });
  paint(c);
});
function nowLocal() { const d = new Date(); const p = n => String(n).padStart(2, '0'); const off = -d.getTimezoneOffset(); const sign = off >= 0 ? '+' : '-'; const oh = p(Math.floor(Math.abs(off) / 60)); const om = p(Math.abs(off) % 60); return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate()) + 'T' + p(d.getHours()) + ':' + p(d.getMinutes()) + ':' + p(d.getSeconds()) + sign + oh + ':' + om; }
function collect(c) {
  const st = state[c.id] || (state[c.id] = {});
  st.listener = $('listener').value.trim();
  st.listened_full = $('full-' + c.id).checked ? 'yes' : '';
  st.heard_text = $('heard-' + c.id).value.trim();
  st.polyphone_heard = $('poly-' + c.id).value.trim();
  st.verdict = $('verdict-' + c.id).value;
  st.issue = $('issue-' + c.id).value.trim();
  st.action = $('action-' + c.id).value.trim();
  st.retake_file = $('retake-' + c.id).value.trim();
  st.re_listened_at = $('relisten-' + c.id).value.trim();
  if (st.verdict === 'ok' || st.verdict === 'corrected') { if (!st.listened_at) st.listened_at = nowLocal(); }
  else { st.listened_at = ''; }
  if (st.verdict === 'corrected' && !st.re_listened_at) st.re_listened_at = nowLocal();
}
function paint(c) {
  const st = state[c.id] || {}; const card = $('card-' + c.id); const pill = $('pill-' + c.id);
  pill.textContent = st.verdict || 'pending';
  card.className = 'card' + ((st.verdict === 'ok' || st.verdict === 'corrected') && st.listened_full === 'yes' ? ' done' : (st.verdict === 'wrong' ? ' bad' : ''));
  let n = 0; CUES.forEach(x => { const s = state[x.id] || {}; if ((s.verdict === 'ok' || s.verdict === 'corrected') && s.listened_full === 'yes') n++; });
  $('progress').textContent = '已听 ' + n + ' / ' + CUES.length;
}
let playing = false, playIdx = -1;
function playNext() {
  playIdx++;
  while (playIdx < CUES.length && !$('au-' + CUES[playIdx].id)) playIdx++;
  if (playIdx >= CUES.length) { playing = false; return; }
  const c = CUES[playIdx]; $('card-' + c.id).scrollIntoView({block: 'center'}); const au = $('au-' + c.id); au.currentTime = 0; au.play();
}
$('playAll').onclick = () => { playing = true; playIdx = -1; playNext(); };
$('stopAll').onclick = () => { playing = false; document.querySelectorAll('audio').forEach(a => a.pause()); };
function csvCell(v) { v = String(v == null ? '' : v); return /[",\n\r]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; }
$('export').onclick = () => {
  const listener = $('listener').value.trim();
  const attest = $('attest').checked ? '本人亲耳逐句试听' : '';
  localStorage.setItem(ATTEST_KEY, attest);
  const lines = [COLS.join(',')];
  CUES.forEach(c => {
    const st = state[c.id] || {};
    const row = { cue_id: c.id, speaker: c.speaker, text: c.text, tts_text: c.ttsText || c.text, polyphone_terms: (c.poly || []).join('；'), audio_file: c.audioFile || '',
      listener: listener || st.listener || '', listened_at: st.listened_at || '', listened_full: st.listened_full || '', heard_text: st.heard_text || '', polyphone_heard: st.polyphone_heard || '',
      verdict: st.verdict || 'pending', issue: st.issue || '', action: st.action || '', retake_file: st.retake_file || '', re_listened_at: st.re_listened_at || '',
      human_attestation: (st.verdict === 'ok' || st.verdict === 'corrected') ? attest : '', notes: st.notes || '' };
    lines.push(COLS.map(k => csvCell(row[k])).join(','));
  });
  const blob = new Blob(['\ufeff' + lines.join('\r\n') + '\r\n'], { type: 'text/csv;charset=utf-8' });
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'listening-audit.csv'; a.click();
  $('saveState').textContent = '已导出 listening-audit.csv：请覆盖 audio/listening-audit.csv 后运行 check_listening_audit.py';
};
$('clear').onclick = () => { if (confirm('清空本浏览器保存的听审记录？')) { localStorage.removeItem(KEY); location.reload(); } };
$('listener').value = (Object.values(state)[0] || {}).listener || '';
$('attest').checked = localStorage.getItem(ATTEST_KEY) === '本人亲耳逐句试听';
$('listener').addEventListener('input', () => { CUES.forEach(c => { const s = state[c.id]; if (s) s.listener = $('listener').value.trim(); }); save(); });
$('attest').addEventListener('change', () => { localStorage.setItem(ATTEST_KEY, $('attest').checked ? '本人亲耳逐句试听' : ''); save(); });
"""


def fmt_dur(sec: float) -> str:
    try:
        sec = float(sec)
    except Exception:  # noqa: BLE001
        return ""
    return f"{sec:.1f}s"


def build_html(cues, poly, audio_dir: Path, char: str) -> tuple[str, int]:
    items, embedded = [], 0
    for c in cues:
        cid = c["id"]
        audio = find_audio(audio_dir, cid)
        uri = ""
        if audio:
            mime = "audio/wav" if audio.suffix.lower() == ".wav" else "audio/mpeg" if audio.suffix.lower() == ".mp3" else "audio/mp4" if audio.suffix.lower() == ".m4a" else "audio/ogg"
            uri = f"data:{mime};base64," + base64.b64encode(audio.read_bytes()).decode("ascii")
            embedded += 1
        items.append({"id": cid, "speaker": c.get("speaker", ""), "text": c.get("text", ""),
                      "ttsText": c.get("tts_text") or c.get("text", ""),
                      "poly": [f"{t}（{e}）" if e else t for t, e in poly.get(cid, [])],
                      "audio": uri, "audioFile": f"audio/lines/{audio.name}" if audio else ""})
    out = HTML_HEAD.replace("__TITLE__", f"逐句人工听审工作台 · 汉字「{html.escape(char)}」").replace("__CHAR__", html.escape(char))
    out = out.replace("__N__", str(len(items)))
    out = out.replace("</body></html>", "<script>" + JS_MAIN + "</script></body></html>")
    out = out.replace("__CUES__", json.dumps(items, ensure_ascii=False)).replace("__COLS__", json.dumps(COLS, ensure_ascii=False))
    return out, embedded


def main() -> int:
    ap = argparse.ArgumentParser(description="生成逐句人工听审工作台（离线 HTML + listening-audit.csv 骨架）")
    ap.add_argument("--project", help="项目目录 P（读 P/script/script.json，写 P/audio/listening-audit.csv 与 P/audio/listening-workbook.html）")
    ap.add_argument("--script", help="script.json 路径")
    ap.add_argument("--audio-dir", help="音频目录（默认 <P>/audio/lines）")
    ap.add_argument("--poly-audit", help="pronunciation-audit.csv 路径（默认 <P>/audio/pronunciation-audit.csv）")
    ap.add_argument("--audit-out", help="听审表 CSV 输出（默认 <P>/audio/listening-audit.csv）")
    ap.add_argument("--html-out", help="听审工作台 HTML 输出（默认 <P>/audio/listening-workbook.html）")
    ap.add_argument("--char", default="", help="汉字（默认读 script.json 的 char）")
    ap.add_argument("--force", action="store_true", help="重建 CSV，清空已有听审内容（谨慎）")
    ap.add_argument("--no-html", action="store_true", help="只写 CSV 骨架")
    ap.add_argument("--no-csv", action="store_true", help="只写 HTML 工作台")
    a = ap.parse_args()
    if not a.project and not a.script:
        ap.error("need --project <P> or --script <script.json>")
    P = Path(a.project) if a.project else Path(a.script).resolve().parent.parent
    script_path = Path(a.script) if a.script else P / "script" / "script.json"
    if not script_path.exists():
        print("ERROR script not found:", script_path, file=sys.stderr); return 2
    audio_dir = Path(a.audio_dir) if a.audio_dir else P / "audio" / "lines"
    poly_audit = Path(a.poly_audit) if a.poly_audit else P / "audio" / "pronunciation-audit.csv"
    audit_out = Path(a.audit_out) if a.audit_out else P / "audio" / "listening-audit.csv"
    html_out = Path(a.html_out) if a.html_out else P / "audio" / "listening-workbook.html"
    data = json.loads(script_path.read_text(encoding="utf-8-sig"))
    char = a.char or data.get("char", "")
    cues = load_cues(script_path)
    poly = load_poly(poly_audit)
    existing = {} if a.force else read_existing(audit_out)
    rows, missing = build_rows(cues, poly, audio_dir, existing, a.force)
    if not a.no_csv:
        write_csv(audit_out, rows)
        print(f"listening-audit.csv: {audit_out} ({len(rows)} rows, {'rebuilt' if a.force else 'merged'})")
    if not a.no_html:
        html_out.parent.mkdir(parents=True, exist_ok=True)
        out, embedded = build_html(cues, poly, audio_dir, char)
        html_out.write_text(out, encoding="utf-8")
        print(f"listening-workbook.html: {html_out} ({len(out):,} chars, audio embedded {embedded}/{len(cues)})")
    if missing:
        print("WARN missing audio for:", ",".join(missing))
    print("NEXT: 真人逐句试听后导出 CSV 覆盖", audit_out, "→ python -B \"<S>/scripts/check_listening_audit.py\" --project", a.project or P)
    return 0


if __name__ == "__main__":
    sys.exit(main())
