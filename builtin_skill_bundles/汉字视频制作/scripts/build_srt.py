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


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--from-srt", help="body SRT to shift/merge")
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
    errs = validate(cues, args.duration, args.expected_count)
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
