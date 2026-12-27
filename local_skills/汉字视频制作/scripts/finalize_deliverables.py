#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v1.23.0 交付定名 + 重修只留最终版。

按 script/script.json 的 char + summary，把 <P>/deliverables/ 里的最终交付物统一命名为：
  汉字【X】（总结）.mp4 / _字幕.srt / _封面.jpg / _考据资料页.html / _脚本与事实核查.md / _制作说明.md
并删除被替换的旧成片、旧封面、旧 SRT、旧文档等旧版文件（deliverables/ 只留最终版）；
写 logs/deliverables_sha256.txt 与 logs/finalize_report.json。
build/、audio/、video/frames/、logs/ 等中间产物与门禁证据不动。

用法：
  python -B "<S>/scripts/finalize_deliverables.py" --project "<P>"            # 执行
  python -B "<S>/scripts/finalize_deliverables.py" --project "<P>" --dry-run  # 只预览
  --keep "<glob>"（可多次）：额外保留件（如明确启用 H3 开场时的 *开场* 文件）
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from deliverable_names import KINDS, base_name, load_script  # noqa: E402

PATTERNS = {
    "main": ["*.mp4"],
    "srt": ["*.srt"],
    "cover": ["*封面*.jpg", "*封面*.jpeg", "*封面*.png"],
    "dossier": ["*考据资料页*.html", "*资料页*.html"],
    "factcheck": ["*脚本与事实核查*.md", "*事实核查*.md"],
    "readme": ["*制作说明*.md"],
}
REQUIRED = ("main", "srt", "cover", "dossier", "factcheck", "readme")


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def matches(name: str, pats) -> bool:
    return any(fnmatch.fnmatch(name.lower(), p.lower()) for p in pats)


def main() -> int:
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description="v1.23.0 交付定名 + 只留最终版")
    ap.add_argument("--project", required=True)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--keep", action="append", default=[], help="额外保留的 glob（如 *开场*）")
    a = ap.parse_args()
    P = Path(a.project).resolve()
    D = P / "deliverables"
    if not D.is_dir():
        print("ERROR: deliverables/ not found:", D); return 2
    base = base_name(P)
    data = load_script(P)
    files = sorted([f for f in D.iterdir() if f.is_file()], key=lambda x: x.stat().st_mtime, reverse=True)
    kept = [f for f in files if matches(f.name, a.keep)] if a.keep else []
    kept_names = {f.name for f in kept}
    pool = [f for f in files if f.name not in kept_names]
    final = {}      # kind -> Path (target)
    renamed = []    # (from, to)
    deleted = []
    missing = []
    taken = set()
    for kind in KINDS:
        target = D / (base + KINDS[kind])
        cands = [f for f in pool if f not in taken and matches(f.name, PATTERNS[kind])]
        # 排除属于其它 kind 明确命名的文件（避免误配：如 *_字幕.srt 已属 srt）
        if target.exists() and target in cands:
            chosen = target
        elif cands:
            chosen = cands[0]  # pool 已按 mtime 降序：最新的是最终版
        else:
            missing.append(kind)
            continue
        for c in cands:
            if c != chosen:
                taken.add(c); deleted.append(c.name)
        taken.add(chosen)
        final[kind] = target
        if chosen.name != target.name:
            renamed.append((chosen.name, target.name))
            if not a.dry_run:
                if target.exists():
                    target.unlink()
                os.replace(chosen, target)
    for f in pool:
        if f not in taken and f.name not in {t.name for t in final.values()} and f.name not in deleted:
            deleted.append(f.name)
    final_list = []
    for kind in KINDS:
        if kind in final:
            f = final[kind]
            final_list.append({"kind": kind, "file": f.name, "bytes": f.stat().st_size if f.exists() else None,
                               "sha256": sha256(f) if (f.exists() and not a.dry_run) else None})
    ok = not missing
    report = {"ok": ok, "project": str(P), "base": base, "dry_run": a.dry_run, "renamed": [{"from": x, "to": y} for x, y in renamed],
              "deleted": deleted, "kept": [f.name for f in kept], "missing": missing, "final": final_list}
    if not a.dry_run:
        logs = P / "logs"; logs.mkdir(exist_ok=True)
        for name in deleted:
            try:
                (D / name).unlink()
            except FileNotFoundError:
                pass
        (logs / "finalize_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
        rows = []
        for it in final_list:
            if it["sha256"]:
                rows.append("%s  %s  (%d bytes)" % (it["sha256"], it["file"], it["bytes"]))
        (logs / "deliverables_sha256.txt").write_text("\n".join(rows) + "\n", encoding="utf-8")
    print("finalize_deliverables v1.23.0 | base=%s | %s" % (base, "DRY-RUN" if a.dry_run else "APPLIED"))
    for x, y in renamed:
        print("  rename  %s  ->  %s" % (x, y))
    for n in deleted:
        print("  delete  %s" % n)
    for n in report["kept"]:
        print("  keep    %s" % n)
    for m in missing:
        print("  MISSING %s" % m)
    print("  final   %d file(s); ok=%s" % (len(final_list), ok))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
