#!/usr/bin/env python3
"""SRT utilities: shift, prepend opening cues, validate, renumber.

Examples:
  python build_srt.py --from-srt body.srt --shift 15 --prepend intro_cues.json --out final.srt --duration 195
  python build_srt.py --validate final.srt --duration 195 --expected-count 51

intro_cues.json: [{"start":0.24,"end":2.78,"text":"..."}, ...]  (or {"cues":[...]})
"""
from __future__ import annotations


import sys as _sys
for _stream in (_sys.stdout, _sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
import argparse, json, re, sys
from pathlib import Path

TIME_RE = re.compile(r"(\d{2}):(\d{2}):(\d{2}),(\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2}),(\d{3})")


def parse_ts(s: str) -> float:
    h, m, rest = s.strip().replace(".", ",").split(":")
    sec, ms = rest.split(",")
    return int(h) * 3600 + int(m) * 60 + int(sec) + int(ms) / 1000.0


def fmt_ts(t: float) -> str:
    ms = int(round(max(0.0, t) * 1000))
    h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); sec, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{sec:02d},{ms:03d}"


def parse_srt(text: str) -> list[dict]:
    text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    cues = []
    for block in re.split(r"\n\s*\n", text):
        lines = block.splitlines()
        if not lines:
            continue
        # allow missing numeric index line
        ti = next((i for i, l in enumerate(lines) if "-->" in l), None)
        if ti is None:
            continue
        m = TIME_RE.search(lines[ti])
        if not m:
            raise ValueError(f"Bad time line: {lines[ti]!r}")
        a = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3)) + int(m.group(4)) / 1000
        b = int(m.group(5)) * 3600 + int(m.group(6)) * 60 + int(m.group(7)) + int(m.group(8)) / 1000
        cues.append({"start": a, "end": b, "text": "\n".join(lines[ti + 1:]).strip()})
    return cues


def to_srt(cues: list[dict]) -> str:
    out = []
    for i, c in enumerate(cues, 1):
        out.append(f"{i}\n{fmt_ts(c['start'])} --> {fmt_ts(c['end'])}\n{c['text'].strip()}\n")
    return "\n".join(out)


def validate(cues: list[dict], duration: float | None = None, expected_count: int | None = None) -> list[str]:
    errs: list[str] = []
    if expected_count is not None and len(cues) != expected_count:
        errs.append(f"count {len(cues)} != expected {expected_count}")
    prev_end = 0.0
    for i, c in enumerate(cues, 1):
        a, b = c["start"], c["end"]
        if b <= a:
            errs.append(f"cue {i}: non-positive duration ({a} -> {b})")
        if a < prev_end - 1e-4:
            errs.append(f"cue {i}: overlaps previous (start {a:.3f} < previous end {prev_end:.3f})")
        if duration is not None and b > duration + 1e-4:
            errs.append(f"cue {i}: end {b:.3f} beyond duration {duration}")
        if not c["text"].strip():
            errs.append(f"cue {i}: empty text")
        prev_end = b
    return errs


# ---------------------------------------------------------------------------
# v1.22.0 每条字幕加拼音（原文行 + 拼音行；多音字用 --pinyin-map 覆盖）
# ---------------------------------------------------------------------------
HAN_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U0002ffff]")
PINYIN_LINE_RE = re.compile(r"^[a-z\u00e0-\u01dc\u01d6-\u01dc\u01ce\u01d0\u01d2\u01d4\u01d6\u01d8\u01da\u01dc\u01ea\u01f0\u01f8\u01fa\u01fc\u01fe\u0254\u0259\u02ca\u02c7\u02cb\u02d9\u00b7\u2019' -]+$", re.I)


def is_pinyin_line(line: str) -> bool:
    """判断一行是否已是拼音行（只含拉丁字母/带调元音/空格/连字符，且至少有一个元音字母）。"""
    s = line.strip()
    if not s or not re.search(r"[aeiou\u00e0-\u01dc]", s, re.I):
        return False
    if HAN_RE.search(s):
        return False
    return bool(re.fullmatch(r"[A-Za-z\u00c0-\u024f\u0100-\u024f\u00b7' \-]+", s))


def load_pinyin_map(paths) -> dict:
    d = {}
    for p in paths or []:
        if p and Path(p).is_file():
            j = json.loads(Path(p).read_text(encoding="utf-8-sig"))
            if isinstance(j, dict):
                d.update({str(k): str(v) for k, v in j.items()})
    return d


def pinyin_line(text: str, overrides: dict | None = None) -> str:
    """把一句字幕转成带调拼音行：汉字逐字注音，标点丢弃，音节用空格分隔。
    overrides 支持词/字级覆盖（如 {"盛":"chéng"} 或 {"盛弓":"chéng gōng"}），长词优先。"""
    from pypinyin import lazy_pinyin, Style
    ov = overrides or {}
    keys = sorted([k for k in ov if k], key=len, reverse=True)
    t = re.sub(r"\s+", "", text)
    out, i = [], 0
    while i < len(t):
        ch = t[i]
        if not HAN_RE.match(ch):
            i += 1
            continue
        hit = next((k for k in keys if t.startswith(k, i)), None)
        if hit:
            out.append(ov[hit]); i += len(hit); continue
        if ch in ov:
            out.append(ov[ch]); i += 1; continue
        j = i
        while j < len(t) and HAN_RE.match(t[j]) and t[j] not in ov and not any(t.startswith(k, j) for k in keys):
            j += 1
        out.extend(lazy_pinyin(t[i:j], style=Style.TONE, errors="ignore"))
        i = j
    return " ".join(x for x in out if x)


def add_pinyin_to_text(text: str, overrides: dict | None = None) -> str:
    """去掉旧的拼音行后，在原文末尾追加一行拼音（幂等）。"""
    lines = [l.rstrip() for l in text.replace("\r\n", "\n").split("\n")]
    while len(lines) > 1 and is_pinyin_line(lines[-1]):
        lines.pop()
    base = "\n".join(lines).strip()
    py = pinyin_line(base, overrides)
    return (base + "\n" + py) if py else base


def check_pinyin(cues: list[dict]) -> list[str]:
    errs = []
    for i, c in enumerate(cues, 1):
        lines = [l for l in c["text"].split("\n") if l.strip()]
        if len(lines) < 2 or not is_pinyin_line(lines[-1]):
            errs.append(f"cue {i}: missing pinyin line")
    return errs


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--from-srt", help="body SRT to shift/merge")
    ap.add_argument("--pinyin", action="store_true", default=True, help="每条字幕追加拼音行（v1.22.0 默认开启）")
    ap.add_argument("--no-pinyin", dest="pinyin", action="store_false", help="关闭拼音行")
    ap.add_argument("--pinyin-map", action="append", default=[], help="多音字/专名读音覆盖 JSON（可多次），如 {\"盛\":\"chéng\"}")
    ap.add_argument("--require-pinyin", action="store_true", help="校验时要求每条字幕都有拼音行")
    ap.add_argument("--shift", type=float, default=0.0)
    ap.add_argument("--prepend", help="JSON list of opening cues (seconds, relative to final start)")
    ap.add_argument("--append", help="optional JSON list of cues (seconds, relative to final start)")
    ap.add_argument("--out", help="write output SRT")
    ap.add_argument("--validate", help="validate this SRT only")
    ap.add_argument("--duration", type=float, default=None)
    ap.add_argument("--expected-count", type=int, default=None)
    ap.add_argument("--json", action="store_true", help="print parsed cues as JSON")
    args = ap.parse_args()
    if args.validate:
        cues = parse_srt(Path(args.validate).read_text(encoding="utf-8-sig"))
    elif args.from_srt:
        body = parse_srt(Path(args.from_srt).read_text(encoding="utf-8-sig"))
        body = [{"start": c["start"] + args.shift, "end": c["end"] + args.shift, "text": c["text"]} for c in body]
        def load_list(p: str | None) -> list[dict]:
            if not p:
                return []
            j = json.loads(Path(p).read_text(encoding="utf-8-sig"))
            if isinstance(j, dict):
                j = j.get("cues", [])
            return [{"start": float(x.get("start", x.get("start_sec"))), "end": float(x.get("end", x.get("end_sec"))), "text": str(x["text"])} for x in j]
        cues = load_list(args.prepend) + body + load_list(args.append)
        cues.sort(key=lambda c: (c["start"], c["end"]))
    else:
        raise SystemExit("Provide --from-srt or --validate")
    if args.pinyin and not args.validate:
        pmap = load_pinyin_map(args.pinyin_map)
        for c in cues:
            c["text"] = add_pinyin_to_text(c["text"], pmap)
    errs = validate(cues, args.duration, args.expected_count)
    if args.require_pinyin:
        errs += check_pinyin(cues)
    if args.json:
        print(json.dumps(cues, ensure_ascii=False, indent=2))
    if errs:
        print("SRT VALIDATION FAILED:", file=sys.stderr)
        for e in errs:
            print(" -", e, file=sys.stderr)
    else:
        print(f"SRT OK: {len(cues)} cues, first={fmt_ts(cues[0]['start'])} last_end={fmt_ts(cues[-1]['end'])}")
    if args.out:
        Path(args.out).write_text(to_srt(cues), encoding="utf-8")
        print("wrote", args.out)
    return 1 if errs else 0


if __name__ == "__main__":
    raise SystemExit(main())
