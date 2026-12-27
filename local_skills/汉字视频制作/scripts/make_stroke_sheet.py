#!/usr/bin/env python3
"""Create a self-contained HTML stroke-study sheet for a Hanzi (stroke order, outlines, medians).

Usage:
  python -B make_stroke_sheet.py --char 医 --out-dir 医/research/stroke-study/cache --out 医/research/stroke-study/医_strokes.html
  python make_stroke_sheet.py --char 信 --json path/to/信.strokes.json --out path/to/信_strokes.html

If --json is omitted, reads/creates <out-dir>/<char>.strokes.json via hanzi_strokes.py.
When --out-dir is omitted, defaults to <cwd>/<char>/research/stroke-study/cache.

COORDINATES: Makemeahanzi outlines/medians are y-UP (origin bottom-left, ~0..1024).
Every SVG that draws them (main figure AND per-stroke cards) must wrap the paths in
<g transform="translate(0,900) scale(1,-1)"> (or scale(1,-1) translate(0,-900)),
otherwise the glyph renders upside-down. Fill the outline (solid), never fill:none + thick stroke.
"""
from __future__ import annotations


import sys as _sys
for _stream in (_sys.stdout, _sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
import argparse, json
from pathlib import Path

PALETTE = ["#ffd166", "#ff8c69", "#7ae582", "#70d6ff", "#c77dff", "#ff9770", "#f4f1de", "#9ef01a", "#ffafcc", "#a2d2ff", "#f28482", "#cdb4db"]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--char", required=True)
    ap.add_argument("--json", default=None)
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    char = args.char
    out_dir = Path(args.out_dir) if args.out_dir else Path.cwd() / char / "research" / "stroke-study" / "cache"
    if args.json:
        data = json.loads(Path(args.json).read_text(encoding="utf-8"))
    else:
        import hanzi_strokes
        import sys
        old = sys.argv
        try:
            sys.argv = ["hanzi_strokes.py", "--char", char, "--out-dir", str(out_dir)]
            hanzi_strokes.main()
        finally:
            sys.argv = old
        data = json.loads((out_dir / f"{char}.strokes.json").read_text(encoding="utf-8"))
    strokes, medians = data["strokes"], data.get("medians", [])
    out = Path(args.out) if args.out else out_dir / f"{char}_strokes.html"
    out.parent.mkdir(parents=True, exist_ok=True)

    # Main SVG (Makemeahanzi convention: scale(1,-1) translate(0,-900), viewBox 0 0 1024 1024)
    main_parts = []
    for i, d in enumerate(strokes):
        col = PALETTE[i % len(PALETTE)]
        main_parts.append(f'<path d="{d}" fill="{col}" fill-opacity="0.88" stroke="#061517" stroke-width="3" data-stroke="{i+1}"/>')
    for i, m in enumerate(medians):
        pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in m)
        if pts:
            main_parts.append(f'<polyline points="{pts}" fill="none" stroke="#ffffff" stroke-width="5" stroke-dasharray="14 14" opacity=".8"/>')
    for i, m in enumerate(medians):
        if m:
            x, y = m[0]
            main_parts.append(f'<g transform="translate({x:.1f},{900-y:.1f})"><circle r="25" fill="#061517" stroke="#fff" stroke-width="3"/><text y="10" text-anchor="middle" font-size="34" font-weight="700" fill="#fff">{i+1}</text></g>')
    main_svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024"><rect width="1024" height="1024" fill="#0c2225"/><g transform="translate(0,900) scale(1,-1)">{"".join(main_parts)}</g></svg>'

    rows = []
    cards = []
    for i, d in enumerate(strokes):
        col = PALETTE[i % len(PALETTE)]
        rows.append({"i": i + 1, "fill": col, "chars": len(d), "median_points": len(medians[i]) if i < len(medians) else 0,
                     "start": medians[i][0] if i < len(medians) and medians[i] else None,
                     "end": medians[i][-1] if i < len(medians) and medians[i] else None})
        cards.append(f'<div class="card"><div class="num">{i+1}</div><svg viewBox="0 0 1024 1024"><rect width="1024" height="1024" fill="#102d31"/><g transform="translate(0,900) scale(1,-1)"><path d="{d}" fill="{col}" stroke="#061517" stroke-width="3"/></g></svg><div class="meta">path {len(d)} chars · median {rows[-1]["median_points"]} pts</div></div>')
    table = "".join(f'<tr><td>{r["i"]}</td><td><span class="sw" style="background:{r["fill"]}"></span></td><td>{r["median_points"]}</td><td>{r["start"]}</td><td>{r["end"]}</td></tr>' for r in rows)
    html = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><title>{char} · 笔画研究页</title>
<style>body{{margin:0;background:#071517;color:#f4ead6;font-family:"Noto Sans SC","Microsoft YaHei",sans-serif;padding:32px}}h1{{font-family:"Noto Serif SC","SimSun",serif;font-weight:900;font-size:48px;margin:0 0 8px}}.lead{{color:#c5bda5;max-width:1100px;line-height:1.7}}.wrap{{display:flex;gap:32px;flex-wrap:wrap;margin-top:24px}}.main{{width:640px;max-width:100%}}.main svg{{width:100%;border-radius:16px;border:1px solid #2a5050}}.side{{flex:1;min-width:340px}}table{{border-collapse:collapse;width:100%;font-size:14px}}td,th{{border-bottom:1px solid #315051;padding:8px 10px;text-align:left;vertical-align:top}}.sw{{display:inline-block;width:18px;height:18px;border-radius:5px}}.cards{{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:14px;margin-top:28px}}.card{{background:#0d2a2d;border:1px solid #315051;border-radius:14px;padding:10px;position:relative}}.card svg{{width:100%;display:block;border-radius:8px}}.num{{position:absolute;top:16px;left:16px;z-index:1;background:#061517;border:1px solid #fff;border-radius:999px;width:30px;height:30px;display:grid;place-items:center;font-weight:700}}.meta{{color:#aeb8ad;font-size:12px;margin-top:6px}}code{{color:#f2bd5c}}.note{{margin-top:20px;border-left:4px solid #f2bd5c;padding:10px 18px;color:#c5bda5;line-height:1.7}}.grid{{display:flex;flex-wrap:wrap;gap:30px}}</style></head>
<body><h1>{char} · 笔画研究页</h1><div class="lead">字形：<b>{char}</b>（{data.get("codepoint", f"U+{ord(char):04X}")}） · {len(strokes)} 笔。主图按笔顺分色，虚线是 Makemeahanzi 给出的笔画中线，圆编号为笔顺起点（坐标经过 y 翻转，便于阅读）。</div>
<div class="wrap"><div class="main">{main_svg}</div><div class="side"><h3>笔画表</h3><table><thead><tr><th>#</th><th>颜色</th><th>中线点数</th><th>起点</th><th>终点</th></tr></thead><tbody>{table}</tbody></table>
<div class="note">注意：这里展示的是<b>现代字形几何</b>，不是字源证据。用于“物体→笔画”对应表时，把每一笔编号、形状与来源物体写进 claims/对应表，再做逐帧验证。数据：Makemeahanzi（Arphic PL 字体派生；见仓库 COPYING/LGPL/APL）。</div></div></div>
<h3 style="margin-top:32px">单笔放大</h3><div class="cards">{"".join(cards)}</div>
<script>window.STUDY={{char:{json.dumps(char, ensure_ascii=False)}, strokeCount:{len(strokes)}, rows:{json.dumps(rows, ensure_ascii=False)}}};</script></body></html>"""
    out.write_text(html, encoding="utf-8")
    print("wrote", out, "with", len(strokes), "strokes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
