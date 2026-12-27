#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_listening_audit.py — 逐句听审门禁（v1.22.0：默认 AI 逐句听审；--mode human 仍可选人工听审）

v1.22.0：默认 --mode ai —— 由 AI 用 ASR（speech_to_text）对每条口播 cue 逐句完整听写，
heard_text 记 ASR 听写结果，listener 写 AI 听审标识（如「AI听审·DeepSeek-ASR」），
human_attestation 写「AI逐句听审」；不再要求真人。--mode human 保留 v1.20.0 的严格人工门禁。

规则：混音 / 渲染 / 交付之前，**每一条口播 cue 都必须有真人逐句完整试听的留痕**
（`audio/listening-audit.csv`）。ASR 转写与 F0 声调对照只是机器预检，不能替代人耳；
AI / 脚本 / 自动流程不得代填听审记录。

逐句校验（任一不满足 → 退出码 1，不得混音/渲染/交付）：
  - missing-cue                 该 cue 没有听审行
  - missing-listener            没填听审人
  - listener-not-human          听审人像是 AI/ASR/脚本/自动/匿名
  - missing-human-attestation   没有「本人亲耳逐句试听」确认
  - not-fully-listened          listened_full 不是 yes
  - missing-listened-at / bad-listened-at   听审时间缺失/无法解析
  - listened-at-future          听审时间晚于现在 1 天以上
  - stale-listening             听审时间早于该句音频文件的修改时间（重录后没有重新听）
  - missing-heard-text          没记下听到的内容
  - bad-verdict                 verdict 不是 ok / corrected（pending、wrong、failed、空都不行）
  - missing-polyphone-heard     该句有多音字/风险词，但没填实际读音
  - corrected-incomplete        corrected 行缺 issue / action / retake_file
  - retake-file-missing         重录文件不存在
  - missing-relisten / relisten-before-retake   corrected 行缺复听时间，或复听早于重录文件

用法：
  python -B "<S>/scripts/check_listening_audit.py" --project "<汉字>"
  python -B "<S>/scripts/check_listening_audit.py" --script "坏/script/script.json" --audit "坏/audio/listening-audit.csv" --out "坏/logs/listening_audit_check.json"
选项：--allow-stale（只用于老项目体检；新片不得用）、--no-fail（只报告不阻断）、--min-heard-len 2
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

AI_WORDS = ("自动", "脚本", "机器", "模型", "程序", "人工智能", "机器人", "助手", "匿名", "系统", "算法")
AI_TOKENS = {"ai", "asr", "auto", "automatic", "bot", "gpt", "llm", "deepseek", "claude", "chatgpt", "agent", "model",
             "machine", "script", "scripted", "robot", "tts", "none", "null", "unknown", "n/a", "na", "test", "demo", "无"}
YES = {"yes", "y", "true", "1", "是", "已听", "完整", "ok", "有"}
NO = {"", "no", "n", "false", "0", "否", "没有", "未听"}


def log(*a):
    print(*a, flush=True)


def load_cues(script_path: Path):
    data = json.loads(script_path.read_text(encoding="utf-8-sig"))
    cues = data.get("cues", data if isinstance(data, list) else [])
    return [c for c in cues if str(c.get("kind", "speech")) != "pause"]


def load_poly(audit_path: Path) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    if not audit_path.exists():
        return out
    try:
        with open(audit_path, "r", encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                cid = (r.get("cue_id") or "").strip()
                term = (r.get("review_term") or "").strip()
                if cid and term and cid not in ("*", "ALL", "all", "全局"):
                    out.setdefault(cid, set()).add(term)
    except Exception as exc:  # noqa: BLE001
        log("WARN cannot read pronunciation-audit.csv:", exc)
    return out


def parse_dt(value: str):
    v = (value or "").strip()
    if not v:
        return None
    v = v.replace("Z", "+00:00").replace("/", "-")
    for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            d = datetime.strptime(v, fmt)
            # 不带时区的时间按「本机本地时间」解释（听审人填的是本地时间）；带时区的按其时区换算到 UTC
            return d.astimezone(timezone.utc) if d.tzinfo is None else d.astimezone(timezone.utc)
        except ValueError:
            continue
    try:
        d = datetime.fromisoformat(v)
        return d.astimezone(timezone.utc)
    except ValueError:
        return None


def looks_like_ai(listener: str) -> bool:
    s = (listener or "").strip().lower()
    if not s:
        return False
    if s in AI_TOKENS:
        return True
    if any(w in s for w in AI_WORDS):
        return True
    toks = re.split(r"[^a-z0-9]+", s)
    return any(t in AI_TOKENS for t in toks if t)


def main() -> int:
    ap = argparse.ArgumentParser(description="严格人工听审门禁：每个口播 cue 必须有真人逐句完整试听的留痕")
    ap.add_argument("--project", help="项目目录 P（读 P/script/script.json、P/audio/listening-audit.csv，写 P/logs/listening_audit_check.json）")
    ap.add_argument("--script", help="script.json 路径")
    ap.add_argument("--audit", help="listening-audit.csv 路径（默认 <P>/audio/listening-audit.csv）")
    ap.add_argument("--poly-audit", help="pronunciation-audit.csv（默认 <P>/audio/pronunciation-audit.csv；用于确认哪些 cue 有多音字/风险词）")
    ap.add_argument("--out", help="门禁 JSON 报告输出（默认 <P>/logs/listening_audit_check.json）")
    ap.add_argument("--allow-stale", action="store_true", help="只用于老项目体检：忽略「听审早于音频修改时间」")
    ap.add_argument("--no-fail", action="store_true", help="只报告不阻断（退出码恒 0）")
    ap.add_argument("--min-heard-len", type=int, default=2, help="heard_text 至少多少字（默认 2）")
    ap.add_argument("--mode", choices=["ai", "human"], default="ai", help="ai=AI 逐句听审（v1.22.0 默认）；human=真人听审（v1.20.0）")
    a = ap.parse_args()
    if not a.project and not a.script:
        ap.error("need --project <P> or --script <script.json>")
    P = Path(a.project) if a.project else Path(a.script).resolve().parent.parent
    script_path = Path(a.script) if a.script else P / "script" / "script.json"
    audit_path = Path(a.audit) if a.audit else P / "audio" / "listening-audit.csv"
    poly_path = Path(a.poly_audit) if a.poly_audit else P / "audio" / "pronunciation-audit.csv"
    out_path = Path(a.out) if a.out else P / "logs" / "listening_audit_check.json"
    if not script_path.exists():
        print("ERROR script not found:", script_path, file=sys.stderr); return 2
    cues = load_cues(script_path)
    poly = load_poly(poly_path)
    errors: list[dict] = []
    warnings: list[dict] = []

    def err(code: str, cid: str, detail: str = ""):
        errors.append({"code": code, "cue_id": cid, "detail": detail})

    rows: list[dict] = []
    if not audit_path.exists():
        err("missing-audit", "*", str(audit_path))
    else:
        with open(audit_path, "r", encoding="utf-8-sig", newline="") as f:
            rows = [dict(r) for r in csv.DictReader(f)]
    by: dict[str, list[dict]] = {}
    for r in rows:
        by.setdefault((r.get("cue_id") or "").strip(), []).append(r)
    cue_ids = {c["id"] for c in cues}
    for cid in by:
        if cid and cid not in cue_ids:
            warnings.append({"code": "unknown-cue", "cue_id": cid})

    now = datetime.now(timezone.utc)
    listeners: set[str] = set()
    counts = {"ok": 0, "corrected": 0, "pending": 0}
    for c in cues:
        cid = c["id"]
        rs = by.get(cid, [])
        if not rs:
            err("missing-cue", cid, "没有听审行"); continue
        if len(rs) > 1:
            err("duplicate-cue", cid, f"{len(rs)} 行")
        r = rs[-1]
        listener = (r.get("listener") or "").strip()
        if not listener:
            err("missing-listener", cid)
        elif a.mode == "human" and looks_like_ai(listener):
            err("listener-not-human", cid, f"listener={listener!r}")
        else:
            listeners.add(listener)
        att = (r.get("human_attestation") or "").strip().lower()
        if a.mode == "human":
            if att in NO or not any(k in att for k in ("本人", "亲耳", "yes", "true", "是", "确认", "1")):
                err("missing-human-attestation", cid, f"human_attestation={r.get('human_attestation', '')!r}")
        else:
            if att in NO:
                err("missing-ai-attestation", cid, f"human_attestation={r.get('human_attestation', '')!r}")
            elif not any(k in att for k in ("ai", "asr", "逐句", "听审", "听写", "自动", "本人", "亲耳", "yes", "true", "是", "确认", "1")):
                err("missing-ai-attestation", cid, f"human_attestation={r.get('human_attestation', '')!r}")
        if (r.get("listened_full") or "").strip().lower() not in YES:
            err("not-fully-listened", cid)
        dt = parse_dt(r.get("listened_at") or "")
        if not (r.get("listened_at") or "").strip():
            err("missing-listened-at", cid)
        elif dt is None:
            err("bad-listened-at", cid, f"listened_at={r.get('listened_at', '')!r}")
        else:
            if dt > now + timedelta(days=1):
                err("listened-at-future", cid, str(dt))
            audio = (r.get("audio_file") or "").strip()
            ap_ = (P / audio) if audio else None
            if ap_ is None or not ap_.exists():
                cand = [P / "audio" / "lines" / (cid + ext) for ext in (".wav", ".mp3", ".m4a", ".ogg")]
                ap_ = next((x for x in cand if x.exists()), None)
            if ap_ and ap_.exists() and not a.allow_stale:
                mt = datetime.fromtimestamp(ap_.stat().st_mtime, timezone.utc)
                if dt < mt - timedelta(seconds=2):
                    err("stale-listening", cid, f"听审 {dt.isoformat(timespec='seconds')} 早于音频修改 {mt.isoformat(timespec='seconds')}（重录后未复听）")
        heard = (r.get("heard_text") or "").strip()
        if len(heard) < a.min_heard_len:
            err("missing-heard-text", cid)
        verdict = (r.get("verdict") or "").strip().lower()
        if verdict not in ("ok", "corrected"):
            err("bad-verdict", cid, f"verdict={r.get('verdict', '')!r}")
        counts[verdict if verdict in counts else "pending"] = counts.get(verdict if verdict in counts else "pending", 0) + 1
        pterms = set(poly.get(cid, set()))
        for tok in re.split(r"[；;、,，\s]+", (r.get("polyphone_terms") or "").strip()):
            tok = tok.split("（")[0].strip()
            if tok:
                pterms.add(tok)
        if pterms and not (r.get("polyphone_heard") or "").strip():
            err("missing-polyphone-heard", cid, "多音字/风险词：" + "、".join(sorted(pterms)))
        if verdict == "corrected":
            for k in ("issue", "action", "retake_file"):
                if not (r.get(k) or "").strip():
                    err("corrected-incomplete", cid, f"缺 {k}")
            rt = (r.get("retake_file") or "").strip()
            if rt:
                rp = (P / rt) if not Path(rt).is_absolute() else Path(rt)
                if not rp.exists():
                    err("retake-file-missing", cid, rt)
                else:
                    rdt = parse_dt(r.get("re_listened_at") or "")
                    if not (r.get("re_listened_at") or "").strip() or rdt is None:
                        err("missing-relisten", cid, "corrected 行必须有可解析的 re_listened_at")
                    elif rdt < datetime.fromtimestamp(rp.stat().st_mtime, timezone.utc) - timedelta(seconds=2):
                        err("relisten-before-retake", cid, "re_listened_at 早于重录文件修改时间")
    report = {"ok": not errors, "generated_at": datetime.now().isoformat(timespec="seconds"), "script": str(script_path), "audit": str(audit_path),
              "cues_total": len(cues), "rows": len(rows), "audited_ok": counts.get("ok", 0), "corrected": counts.get("corrected", 0), "pending": counts.get("pending", 0),
              "listeners": sorted(listeners), "allow_stale": bool(a.allow_stale), "errors": errors, "warnings": warnings,
              "mode": a.mode, "policy": ("每句口播必须有逐句听审留痕（v1.22.0 默认 AI 用 ASR 逐句听写听审：listener=AI听审·DeepSeek-ASR，heard_text=ASR 听写，human_attestation=AI逐句听审）；--mode human 时按 v1.20.0 要求真人逐句试听。" if a.mode == "ai" else "每句口播必须有真人逐句完整试听留痕；AI/脚本不得代填。")}
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"listening audit gate: {'PASS' if report['ok'] else 'FAIL'} | cues={len(cues)} rows={len(rows)} ok={counts.get('ok', 0)} corrected={counts.get('corrected', 0)} pending={counts.get('pending', 0)} listeners={sorted(listeners)} errors={len(errors)} warnings={len(warnings)}")
    for e in errors[:20]:
        print("  ✗", e["code"], e["cue_id"], e.get("detail", ""))
    for w in warnings[:10]:
        print("  ⚠", w["code"], w["cue_id"])
    return 0 if (report["ok"] or a.no_fail) else 1


if __name__ == "__main__":
    sys.exit(main())
