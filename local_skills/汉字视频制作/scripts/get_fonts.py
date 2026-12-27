#!/usr/bin/env python3
"""Optional: download OFL-licensed Noto Serif SC / Noto Sans SC variable fonts from Google Fonts.

Usage:
  python get_fonts.py --out-dir assets/fonts
Then reference via @font-face font-family "FilmSerif"/"FilmSans". Fonts are ~43 MB total and NOT bundled in this skill.
License: SIL Open Font License 1.1 (see https://github.com/google/fonts/tree/main/ofl/notoserifsc).
"""
from __future__ import annotations


import sys as _sys
for _stream in (_sys.stdout, _sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
import argparse, sys
from pathlib import Path
from urllib.request import Request, urlopen

FONTS = {
    "NotoSerifSC-VF.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/notoserifsc/NotoSerifSC%5Bwght%5D.ttf",
    "NotoSansSC-VF.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/notosanssc/NotoSansSC%5Bwght%5D.ttf",
}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out-dir", default="assets/fonts")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--only", default="", help="comma-separated filenames")
    args = ap.parse_args()
    out = Path(args.out_dir); out.mkdir(parents=True, exist_ok=True)
    only = {x.strip() for x in args.only.split(",") if x.strip()}
    for name, url in FONTS.items():
        if only and name not in only:
            continue
        dst = out / name
        if dst.exists() and dst.stat().st_size > 1_000_000 and not args.force:
            print("exists", dst); continue
        print("downloading", name, "...", flush=True)
        req = Request(url, headers={"User-Agent": "hanzi-video-production-skill/1.0"})
        with urlopen(req, timeout=180) as r, dst.open("wb") as f:
            while True:
                b = r.read(1024 * 1024)
                if not b: break
                f.write(b)
        print("saved", dst, dst.stat().st_size, "bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
