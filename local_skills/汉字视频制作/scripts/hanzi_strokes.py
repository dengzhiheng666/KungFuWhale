#!/usr/bin/env python3
"""Fetch Makemeahanzi stroke outlines + medians for any Hanzi.

First run downloads graphics.txt (~30 MB) to a cache dir. The data is NOT bundled in this skill.
Makemeahanzi: https://github.com/skishore/makemeahanzi  (check its COPYING/LGPL/APL notices).

Usage:
  python -B hanzi_strokes.py --char 医 --out-dir 医/research/stroke-study/cache
  python hanzi_strokes.py --char 医 --out-json strokes.json --out-js strokes_data.js --js-var YI_DATA

If --out-dir is omitted, the cache is <cwd>/<char>/research/stroke-study/cache so a
single-character KFW run never drops shared cache files in the workspace root.

Each output JSON: {character, strokes:[SVG path outlines in stroke order], medians:[[[x,y],...]], source, ...}
These describe the MODERN glyph shape; they are not etymology evidence.

COORDINATE SYSTEM (important): strokes/medians are in Makemeahanzi's y-UP space
(origin bottom-left, roughly 0..1024; baseline ~0, cap ~900). SVG/canvas are y-DOWN,
so any SVG that draws them MUST flip, e.g.
  <svg viewBox="0 0 1024 1024"><g transform="scale(1,-1) translate(0,-900)">...</g></svg>
Skipping the flip renders the glyph upside-down (a real bug fixed in 宸 2026-12-23).
For solid stroke-order animation use templates/stroke-writer/ and gate it with
scripts/check_stroke_glyph.mjs.
"""
from __future__ import annotations


import sys as _sys
for _stream in (_sys.stdout, _sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
import argparse, json, os, sys, tempfile, time
from pathlib import Path
from urllib.request import Request, urlopen

GRAPHICS_URL = "https://raw.githubusercontent.com/skishore/makemeahanzi/master/graphics.txt"
DICTIONARY_URL = "https://raw.githubusercontent.com/skishore/makemeahanzi/master/dictionary.txt"


def download(url: str, dest: Path, refresh: bool = False) -> None:
    if dest.exists() and dest.stat().st_size > 1000 and not refresh:
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    print(f"Downloading {url} -> {dest} (one time) ...", flush=True)
    req = Request(url, headers={"User-Agent": "hanzi-video-production-skill/1.0"})
    fd, tmp = tempfile.mkstemp(suffix=".part", dir=dest.parent)
    try:
        with urlopen(req, timeout=120) as r, os.fdopen(fd, "wb") as f:
            while True:
                chunk = r.read(1024 * 1024)
                if not chunk:
                    break
                f.write(chunk)
        os.replace(tmp, dest)
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass
    print(f"Downloaded {dest.stat().st_size} bytes", flush=True)


def find_char(graphics: Path, char: str) -> dict | None:
    with graphics.open("r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            line = line.strip()
            if f'"character":"{char}"' in line.replace(" ", ""):
                rec = json.loads(line)
                if rec.get("character") == char:
                    return rec
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--char", required=True, help="one Hanzi / Chinese character")
    ap.add_argument("--out-dir", default=None, help="cache/output directory (default: <char>/research/stroke-study/cache under cwd)")
    ap.add_argument("--out-json", default=None)
    ap.add_argument("--out-js", default=None)
    ap.add_argument("--js-var", default="HANZI_STROKES", help="window.<VAR> for --out-js")
    ap.add_argument("--refresh-cache", action="store_true")
    ap.add_argument("--print-summary", action="store_true")
    args = ap.parse_args()
    char = args.char.strip()
    if len(char) != 1:
        raise SystemExit("--char must be exactly one Unicode character")
    out_dir = Path(args.out_dir) if args.out_dir else Path.cwd() / char / "research" / "stroke-study" / "cache"
    out_dir.mkdir(parents=True, exist_ok=True)
    graphics = out_dir / "graphics.txt"
    download(GRAPHICS_URL, graphics, args.refresh_cache)
    rec = find_char(graphics, char)
    if rec is None:
        raise SystemExit(f"Character {char!r} (U+{ord(char):04X}) not found in Makemeahanzi graphics.")
    data = {
        "character": rec["character"], "codepoint": f"U+{ord(char):04X}",
        "strokes": rec.get("strokes", []), "medians": rec.get("medians", []),
        "stroke_count": len(rec.get("strokes", [])),
        "coord_system": "makemeahanzi y-up (origin bottom-left); SVG y-down must flip with transform=\"scale(1,-1) translate(0,-900)\" (or translate(0,900) scale(1,-1))",
        "source": "Makemeahanzi graphics.txt (derived from Arphic PL fonts; check repository COPYING)",
        "source_url": "https://github.com/skishore/makemeahanzi",
        "fetched": time.strftime("%Y-%m-%d"), "note": "Modern glyph outline/median data for geometry; not etymology evidence.",
    }
    out_json = Path(args.out_json) if args.out_json else out_dir / f"{char}.strokes.json"
    out_json.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    if args.print_summary:
        print(f"{char}: {data['stroke_count']} strokes -> {out_json}")
        for i, (d, m) in enumerate(zip(data["strokes"], data["medians"]), 1):
            print(f"  {i}: path_chars={len(d)}, median_points={len(m)}, median_start={m[0] if m else None}")
    if args.out_js:
        out_js = Path(args.out_js); out_js.parent.mkdir(parents=True, exist_ok=True)
        js = "// Generated by hanzi_strokes.py from Makemeahanzi. Respect upstream license.\nwindow." + args.js_var + "=" + json.dumps(data, ensure_ascii=False) + ";\n"
        out_js.write_text(js, encoding="utf-8")
        print("JS ->", out_js)
    print("JSON ->", out_json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
