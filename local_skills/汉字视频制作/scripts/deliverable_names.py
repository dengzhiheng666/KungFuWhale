#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v1.23.0 交付物命名单一来源：汉字【X】（总结）…

主片 = 汉字【X】（总结）.mp4；附属同前缀加后缀：
  _字幕.srt / _封面.jpg / _考据资料页.html / _脚本与事实核查.md / _制作说明.md
X = script/script.json 的 char；总结 = script/script.json 的 summary（10–25 字、吸引人且有趣的一句话）。
用法：
  python -B deliverable_names.py --project "<P>"            # 打印基名与 6 类最终交付物文件名
  python -B deliverable_names.py --project "<P>" --json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

KINDS = {
    "main": ".mp4",
    "srt": "_字幕.srt",
    "cover": "_封面.jpg",
    "dossier": "_考据资料页.html",
    "factcheck": "_脚本与事实核查.md",
    "readme": "_制作说明.md",
}
_BAD = re.compile(r'[\\/:*?"<>|\r\n\t]+')


def sanitize_summary(s) -> str:
    """去掉 Windows 文件名非法字符与换行，压缩空白，去掉首尾句读/点。"""
    s = _BAD.sub(" ", str(s or ""))
    s = re.sub(r"\s+", " ", s).strip()
    return s.strip(" .。;；,，")


def load_script(project) -> dict:
    p = Path(project) / "script" / "script.json"
    if not p.is_file():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except Exception:
        return {}


def base_name(project, char: str | None = None, summary: str | None = None) -> str:
    """返回 汉字【X】（总结）；缺 char/summary 时抛 SystemExit（不猜）。"""
    data = load_script(project)
    ch = char or data.get("char")
    if not ch:
        raise SystemExit("v1.23.0: script/script.json 缺 char，无法定名")
    sm = sanitize_summary(summary if summary is not None else data.get("summary", ""))
    if not sm:
        raise SystemExit("v1.23.0: script/script.json 缺 summary（10–25 字、吸引人且有趣的总结）；请先写入 summary 再运行")
    return f"汉字【{ch}】（{sm}）"


def deliverable_path(project, kind: str, char: str | None = None, summary: str | None = None) -> Path:
    if kind not in KINDS:
        raise KeyError(kind)
    return Path(project) / "deliverables" / (base_name(project, char, summary) + KINDS[kind])


def main() -> int:
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description="v1.23.0 交付物命名：汉字【X】（总结）…")
    ap.add_argument("--project", required=True)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    base = base_name(a.project)
    paths = {k: str(deliverable_path(a.project, k)) for k in KINDS}
    if a.json:
        print(json.dumps({"base": base, "paths": paths}, ensure_ascii=False, indent=2))
    else:
        print("base:", base)
        for k, p in paths.items():
            print("  %-9s %s" % (k, Path(p).name))
    return 0


if __name__ == "__main__":
    sys.exit(main())
