#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_polyphone_audit.py — 多音字审核门禁（v1.16.0）

对 script.json 的每个口播 cue，同时扫描「字幕原文 text」与「TTS 文本 tts_text」，
用内置常用多音字表找出所有多音字命中；要求 audio/pronunciation-audit.csv 对每个
命中都有裁决（预期读音 + 依据 + 状态 ok/corrected）。拒绝把「ASR 音近」当作读对证据。

用法：
  python -B check_polyphone_audit.py --project 医
  python -B check_polyphone_audit.py --script 医/script/script.json --audit 医/audio/pronunciation-audit.csv \
      --out 医/logs/polyphone_audit_check.json
  python -B check_polyphone_audit.py --project 医 --skeleton 医/audio/polyphone-skeleton.csv

退出码：0 通过；1 门禁失败；2 用法/文件错误。
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# 内置常用多音字表：字 -> 读音（拼音，空格分隔，第一个为最常见读音）
# 词表覆盖现代汉语高频多音字；用于「找出来让人裁决」，不代替词典。
# ---------------------------------------------------------------------------
POLYPHONES: dict[str, str] = {
    "盛": "chéng shèng", "中": "zhōng zhòng", "行": "xíng háng", "长": "cháng zhǎng",
    "重": "chóng zhòng", "数": "shǔ shù shuò", "说": "shuō shuì yuè", "读": "dú dòu",
    "得": "dé děi de", "地": "dì de", "着": "zhe zháo zhuó zhāo", "了": "le liǎo",
    "还": "hái huán", "只": "zhǐ zhī", "朝": "cháo zhāo", "解": "jiě jiè xiè",
    "藏": "cáng zàng", "为": "wéi wèi", "乐": "lè yuè", "宿": "sù xiǔ xiù",
    "教": "jiào jiāo", "降": "jiàng xiáng", "弹": "tán dàn", "调": "tiáo diào",
    "空": "kōng kòng", "间": "jiān jiàn", "相": "xiāng xiàng", "应": "yīng yìng",
    "处": "chù chǔ", "传": "chuán zhuàn", "差": "chā chà chāi cī", "便": "biàn pián",
    "干": "gān gàn", "发": "fā fà", "分": "fēn fèn", "号": "hào háo",
    "会": "huì kuài", "几": "jǐ jī", "假": "jiǎ jià", "将": "jiāng jiàng",
    "角": "jiǎo jué", "觉": "jué jiào", "看": "kàn kān", "落": "luò là lào",
    "难": "nán nàn", "宁": "níng nìng", "强": "qiáng qiǎng jiàng", "曲": "qū qǔ",
    "散": "sàn sǎn", "色": "sè shǎi", "什": "shén shí", "识": "shí zhì",
    "似": "sì shì", "提": "tí dī", "听": "tīng tìng", "吐": "tǔ tù",
    "兴": "xīng xìng", "血": "xuè xiě", "要": "yào yāo", "与": "yǔ yù yú",
    "语": "yǔ yù", "种": "zhǒng zhòng", "转": "zhuǎn zhuàn", "作": "zuò zuō",
    "背": "bèi bēi", "奔": "bēn bèn", "薄": "báo bó bò", "泊": "bó pō",
    "参": "cān shēn cēn", "曾": "céng zēng", "乘": "chéng shèng", "称": "chēng chèn",
    "冲": "chōng chòng", "臭": "chòu xiù", "畜": "chù xù", "创": "chuàng chuāng",
    "待": "dài dāi", "担": "dān dàn", "单": "dān shàn chán", "当": "dāng dàng",
    "倒": "dǎo dào", "度": "dù duó", "恶": "è wù ě", "缝": "féng fèng",
    "佛": "fó fú", "给": "gěi jǐ", "更": "gèng gēng", "供": "gōng gòng",
    "冠": "guān guàn", "观": "guān guàn", "横": "héng hèng", "划": "huá huà",
    "晃": "huǎng huàng", "混": "hùn hún", "系": "xì jì", "夹": "jiā jiá",
    "结": "jié jiē", "尽": "jìn jǐn", "劲": "jìn jìng", "禁": "jìn jīn",
    "据": "jù jū", "卷": "juǎn juàn", "卡": "kǎ qiǎ", "壳": "ké qiào",
    "累": "lèi lěi léi", "量": "liàng liáng", "笼": "lóng lǒng", "露": "lù lòu",
    "绿": "lǜ lù", "埋": "mái mán", "蒙": "méng mēng měng", "模": "mó mú",
    "磨": "mó mò", "脉": "mài mò", "弄": "nòng lòng", "迫": "pò pǎi",
    "胖": "pàng pán", "炮": "pào páo bāo", "喷": "pēn pèn", "片": "piàn piān",
    "漂": "piāo piǎo piào", "屏": "píng bǐng", "铺": "pū pù", "朴": "pǔ pò pō",
    "奇": "qí jī", "悄": "qiāo qiǎo", "翘": "qiào qiáo", "切": "qiē qiè",
    "亲": "qīn qìng", "圈": "quān juàn", "任": "rèn rén", "塞": "sāi sè sài",
    "丧": "sāng sàng", "扫": "sǎo sào", "厦": "shà xià", "折": "zhé shé zhē",
    "舍": "shě shè", "省": "shěng xǐng", "属": "shǔ zhǔ", "术": "shù zhú",
    "遂": "suì suí", "缩": "suō sù", "踏": "tà tā", "苔": "tái tāi",
    "帖": "tiē tiě tiè", "挑": "tiāo tiǎo", "拓": "tuò tà", "瓦": "wǎ wà",
    "尾": "wěi yǐ", "委": "wěi wēi", "尉": "wèi yù", "鲜": "xiān xiǎn",
    "纤": "xiān qiàn", "旋": "xuán xuàn", "咽": "yān yàn yè", "殷": "yīn yān",
    "燕": "yàn yān", "叶": "yè xié", "遗": "yí wèi", "佣": "yōng yòng",
    "员": "yuán yún yùn", "晕": "yūn yùn", "载": "zài zǎi", "择": "zé zhái",
    "粘": "zhān nián", "占": "zhàn zhān", "涨": "zhǎng zhàng", "正": "zhèng zhēng",
    "症": "zhèng zhēng", "轴": "zhóu zhòu", "钻": "zuān zuàn", "仔": "zǐ zǎi zī",
    "综": "zōng zèng", "卒": "zú cù", "仇": "chóu qiú", "区": "qū ōu",
    "盖": "gài gě", "华": "huá huà", "那": "nà nèi nā", "哪": "nǎ něi na",
    "句": "jù gōu", "缪": "miù móu miào", "祭": "jì zhài", "俟": "sì qí",
    "万": "wàn mò", "番": "fān pān", "龟": "guī jūn qiū",
    "的": "de dí dì", "过": "guò guo",
}

# 「虚词/语气词」类多音字：现代汉语里几乎永远读轻声/常见音，只做提醒（warning），不阻断。
# 注意：得/地/只/还/都 等实义多音字不在白名单里（必须逐条裁决）。
ADVISORY = {"的", "了", "着", "过", "们", "吧", "呢", "吗", "啊", "呀", "嘛", "啦", "哦", "哪"}

# 证据关键词：出现其一才认为「不只是 ASR 文本」
TONE_EVIDENCE = ("f0", "基频", "声调", "音高", "听审", "人听", "试听", "拼音", "音素", "对照")
ASR_RATIONALIZE = ("判为读对", "音近", "音近对应", "可判", "视为读对")


def load_script(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    cues = data.get("cues", data if isinstance(data, list) else [])
    return [c for c in cues if str(c.get("kind", "speech")) != "pause"]


def load_audit(path: Path) -> tuple[list[dict], dict[str, str]]:
    """Return (rows, column_map). column_map maps logical name -> actual column name."""
    if not path.exists():
        return [], {}
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        rows = [dict(r) for r in reader]
        cols = reader.fieldnames or []
    lower = {c.lower().strip(): c for c in cols}

    def pick(*names: str) -> str | None:
        for n in names:
            if n in lower:
                return lower[n]
        return None

    colmap = {
        "cue_id": pick("cue_id", "id", "cue"),
        "term": pick("review_term", "risk_terms", "term", "terms", "word"),
        "expected": pick("expected_reading_here", "expected", "expected_reading", "reading"),
        "status": pick("status", "result"),
        "note": pick("notes", "note", "observed_pronunciation", "evidence"),
        "check_method": pick("check_method", "method"),
        "tone": pick("f0_evidence", "tone_evidence", "tone_check", "f0"),
    }
    return rows, {k: v for k, v in colmap.items() if v}


def split_terms(value: str) -> set[str]:
    out: set[str] = set()
    for tok in (value or "").replace("、", " ").replace("，", " ").replace(",", " ").replace(";", " ").replace("/", " ").split():
        out.add(tok.strip())
    return {t for t in out if t}


def main() -> int:
    ap = argparse.ArgumentParser(description="多音字审核门禁：内置多音字表全量扫描 + 审核表覆盖/证据校验")
    ap.add_argument("--project", help="项目目录 P（读 P/script/script.json 与 P/audio/pronunciation-audit.csv）")
    ap.add_argument("--script", help="script.json 路径")
    ap.add_argument("--audit", help="pronunciation-audit.csv 路径")
    ap.add_argument("--out", default=None, help="门禁 JSON 报告输出路径")
    ap.add_argument("--skeleton", default=None, help="把未覆盖的多音字命中写成待裁决 CSV 骨架")
    ap.add_argument("--no-fail", action="store_true", help="只报告不阻断（退出码恒 0）")
    args = ap.parse_args()

    if args.project:
        p = Path(args.project)
        script_path = Path(args.script) if args.script else p / "script" / "script.json"
        audit_path = Path(args.audit) if args.audit else p / "audio" / "pronunciation-audit.csv"
        out_path = Path(args.out) if args.out else p / "logs" / "polyphone_audit_check.json"
    elif args.script:
        script_path = Path(args.script)
        audit_path = Path(args.audit) if args.audit else script_path.parent.parent / "audio" / "pronunciation-audit.csv"
        out_path = Path(args.out) if args.out else script_path.parent.parent / "logs" / "polyphone_audit_check.json"
    else:
        ap.error("need --project <P> or --script <script.json>")

    if not script_path.exists():
        print(f"ERROR: script not found: {script_path}", file=sys.stderr)
        return 2

    cues = load_script(script_path)
    rows, colmap = load_audit(audit_path)

    # cue_id -> list of (term, row)
    covered: dict[str, set[str]] = {}
    global_terms: set[str] = set()
    for r in rows:
        cid = (r.get(colmap.get("cue_id", ""), "") or "").strip()
        terms = split_terms(r.get(colmap.get("term", ""), "") or "")
        if cid in ("*", "ALL", "all", "全局"):
            global_terms |= terms
        else:
            covered.setdefault(cid, set()).update(terms)

    errors: list[dict] = []
    warnings: list[dict] = []
    hits_total = 0
    uncovered: list[dict] = []

    for c in cues:
        cid = str(c.get("id", ""))
        text = c.get("text", "") or ""
        tts = c.get("tts_text", "") or ""
        chars = [ch for ch in dict.fromkeys(text + tts) if ch in POLYPHONES]
        if not chars:
            continue
        hit_terms = covered.get(cid, set()) | global_terms
        for ch in chars:
            hits_total += 1
            adv = ch in ADVISORY
            if ch in hit_terms:
                continue
            rec = {"cue_id": cid, "term": ch, "readings": POLYPHONES[ch],
                   "text": text, "tts_text": tts, "advisory": adv}
            if adv:
                warnings.append({"code": "advisory-polyphone-uncovered", **rec})
            else:
                uncovered.append(rec)
                errors.append({"code": "uncovered-polyphone", **rec})

    # 状态 / 证据校验
    bad_status = {"pending", "wrong", "failed", ""}
    for r in rows:
        cid = (r.get(colmap.get("cue_id", ""), "") or "").strip()
        status = (r.get(colmap.get("status", ""), "") or "").strip().lower()
        term = (r.get(colmap.get("term", ""), "") or "").strip()
        expected = (r.get(colmap.get("expected", ""), "") or "").strip() if colmap.get("expected") else ""
        note = (r.get(colmap.get("note", ""), "") or "").strip()
        method = (r.get(colmap.get("check_method", ""), "") or "").strip() if colmap.get("check_method") else ""
        tone = (r.get(colmap.get("tone", ""), "") or "").strip() if colmap.get("tone") else ""
        blob = f"{note} {method} {tone}".lower()
        if status in bad_status:
            errors.append({"code": "bad-status", "cue_id": cid, "term": term, "status": status})
        if colmap.get("expected") and not expected:
            errors.append({"code": "missing-expected-reading", "cue_id": cid, "term": term})
        if not colmap.get("expected") and not note:
            errors.append({"code": "missing-evidence", "cue_id": cid, "term": term})
        if "asr" in blob and any(k in blob for k in ASR_RATIONALIZE) and not any(k in blob for k in TONE_EVIDENCE):
            errors.append({"code": "asr-only-evidence", "cue_id": cid, "term": term, "note": note[:120]})
        if status == "corrected" and not any(k in blob for k in TONE_EVIDENCE):
            warnings.append({"code": "corrected-without-tone-check", "cue_id": cid, "term": term})

    report = {
        "ok": not errors,
        "script": str(script_path),
        "audit": str(audit_path),
        "audit_exists": audit_path.exists(),
        "cues_scanned": len(cues),
        "polyphone_hits": hits_total,
        "uncovered": len(uncovered),
        "audit_rows": len(rows),
        "errors": errors,
        "warnings": warnings,
        "dictionary_size": len(POLYPHONES),
    }
    if out_path:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"polyphone audit gate: {'PASS' if report['ok'] else 'FAIL'} | cues={len(cues)} hits={hits_total} "
          f"uncovered={len(uncovered)} errors={len(errors)} warnings={len(warnings)} dict={len(POLYPHONES)}")
    for e in errors[:20]:
        print("  ✗", e.get("code"), e.get("cue_id", ""), e.get("term", ""), e.get("readings", ""))
    for w in warnings[:10]:
        print("  ⚠", w.get("code"), w.get("cue_id", ""), w.get("term", ""))

    if args.skeleton and uncovered:
        sk = Path(args.skeleton)
        sk.parent.mkdir(parents=True, exist_ok=True)
        new = not sk.exists()
        with open(sk, "a", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["cue_id", "text", "review_term", "expected_reading_here", "other_readings",
                            "context_evidence", "check_method", "observed_pronunciation", "status",
                            "correction_action", "retry_count", "final_audio_file", "notes"])
            for u in uncovered:
                readings = u["readings"].split()
                w.writerow([u["cue_id"], u["text"], u["term"], "", " ".join(readings[1:]) or "—",
                            "", "听审 + F0 声调对照（ASR 仅辅助）", "", "pending", "", 0, "", "待裁决"])
        print(f"skeleton written: {sk} ({len(uncovered)} rows)")
    return 0 if (report["ok"] or args.no_fail) else 1


if __name__ == "__main__":
    sys.exit(main())
