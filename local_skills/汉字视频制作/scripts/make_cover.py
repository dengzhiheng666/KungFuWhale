#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""古字环绕版封面生成器（汉字视频制作 v1.15.0）。

输入：节点配置 JSON（templates/cover/glyph-orbit/nodes.example.json 为示例）
流程：可选 MiniMax 图像 edits 生成“黑底暖光甲骨”背景 → 填 cover.template.html → 无头 Chrome 1920×1080 截图
      → JPEG 写入 deliverables/汉字【X】（总结）_封面.jpg（v1.23.0 默认名，读 script.json 的 summary；
        缺 summary 时回退旧名 汉字<char>_封面_古字环绕版.jpg）→ 写 logs/cover_report.json。
依赖：Python 3.10+、requests、Pillow、Chrome/Chromium（CHROME_PATH 或默认安装路径）。

示例：
  python -B scripts/make_cover.py --project "<P>" --nodes "<P>/cover/nodes.json" \
      --minimax-ref "<P>/assets/visual/oracle_scapula.jpg" --region us
  python -B scripts/make_cover.py --project "<P>" --nodes "<P>/cover/nodes.json" \
      --bg "<P>/assets/cover/cover_bg_0.jpg"
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import math
import os
import subprocess
import sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

SKILL = Path(__file__).resolve().parents[1]
TEMPLATE = SKILL / "templates" / "cover" / "glyph-orbit" / "cover.template.html"
PROMPT = SKILL / "templates" / "cover" / "glyph-orbit" / "prompt_bg.txt"
DEFAULT_CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"


def rel(url_path: Path, start_dir: Path) -> str:
    """Relative URL from the cover.html directory to a file (forward slashes)."""
    return os.path.relpath(str(url_path), str(start_dir)).replace("\\", "/")


def orbit_svg(cfg: dict, pts: list[tuple[float, float]]) -> str:
    o = cfg.get("orbit", {})
    cx, cy = float(o.get("cx", 960)), float(o.get("cy", 520))
    rx, ry = float(o.get("rx", 650)), float(o.get("ry", 360))
    irx, iry = float(o.get("inner_rx", 470)), float(o.get("inner_ry", 258))
    lines = "\n".join(
        f'      <line x1="{cx:g}" y1="{cy:g}" x2="{x:.1f}" y2="{y:.1f}"/>' for x, y in pts
    )
    return (
        '<svg class="orbit" viewBox="0 0 1920 1080" xmlns="http://www.w3.org/2000/svg">\n'
        f'    <ellipse cx="{cx:g}" cy="{cy:g}" rx="{rx:g}" ry="{ry:g}" fill="none" stroke="rgba(232,184,106,.26)" stroke-width="2" stroke-dasharray="3 12"/>\n'
        f'    <ellipse cx="{cx:g}" cy="{cy:g}" rx="{irx:g}" ry="{iry:g}" fill="none" stroke="rgba(232,184,106,.12)" stroke-width="2" stroke-dasharray="2 14"/>\n'
        '    <g stroke="rgba(232,184,106,.30)" stroke-width="2">\n'
        f"{lines}\n"
        "    </g>\n"
        "  </svg>"
    )


def build_nodes(cfg: dict, html_dir: Path, project: Path):
    o = cfg.get("orbit", {})
    cx, cy = float(o.get("cx", 960)), float(o.get("cy", 520))
    rx, ry = float(o.get("rx", 650)), float(o.get("ry", 360))
    bad = [str(n.get("label") or n.get("char") or "?") for n in cfg["nodes"] if n.get("borrow")]
    if bad:
        raise SystemExit("v1.21.0: 封面禁止「借字/借形」小标（%s）。未见确证的阶段请直接省略该节点；不得用其它字的字形顶替，也不得用拼合摹写冒充古字字形。" % "、".join(bad))
    pts, html = [], []
    for n in cfg["nodes"]:
        ang = float(n.get("angle", 0))
        x = cx + rx * math.cos(math.radians(ang))
        y = cy + ry * math.sin(math.radians(ang))
        pts.append((x, y))
        if n.get("kind", "img") == "text":
            glyph = f'<div class="ch">{n["char"]}</div>'
            alt = n.get("label", n["char"])
        else:
            src = project / n["src"]
            if not src.exists():
                raise SystemExit(f"node glyph not found: {src}")
            glyph = f'<img src="{rel(src, html_dir)}" alt="{n.get("label", "")}">'
            alt = n.get("label", "")
        lab = n.get("label", "")
        if n.get("sub"):
            lab += f'<span class="sub">{n["sub"]}</span>'
        html.append(
            f'  <div class="node" style="left:{x:.1f}px;top:{y:.1f}px" data-angle="{ang:g}" title="{alt}">\n'
            f'    <div class="tile">{glyph}</div>\n'
            f'    <div class="lab">{lab}</div>\n'
            f"  </div>"
        )
    return pts, "\n".join(html)


def run_minimax(project: Path, ref: Path, prompt: Path, region: str, name: str, size: str, timeout: int) -> Path:
    """Call minimax_image.py edits; return the generated background path."""
    out_dir = project / "assets" / "cover"
    log_dir = project / "logs" / "minimax"
    out_dir.mkdir(parents=True, exist_ok=True)
    log_dir.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, "-B", str(SKILL / "scripts" / "minimax_image.py"), "--endpoint", "edits",
           "--refs", str(ref), "--prompt-file", str(prompt), "--size", size, "--name", name,
           "--out-dir", str(out_dir), "--log-dir", str(log_dir), "--region", region, "--timeout", str(timeout)]
    print("MiniMax image edits ->", " ".join(cmd[:6]), "...")
    r = subprocess.run(cmd, cwd=str(project), capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise SystemExit("minimax_image.py failed:\n" + (r.stderr or r.stdout)[-1500:])
    state = log_dir / f"image_{name}_state.json"
    if not state.exists():
        raise SystemExit(f"minimax state json not found: {state}")
    st = json.loads(state.read_text(encoding="utf-8"))
    saved = st.get("saved") or []
    if not saved:
        raise SystemExit("minimax returned no saved file")
    p = Path(saved[0])
    for cand in (p, project / p, project.parent / p):
        if cand.exists():
            return cand
    raise SystemExit(f"saved background not found: {saved[0]}")


def main() -> int:
    ap = argparse.ArgumentParser(description="古字环绕版封面生成器（汉字视频制作 v1.15.0）")
    ap.add_argument("--project", default=".", help="项目根目录 P=W/<汉字>/（默认当前目录）")
    ap.add_argument("--nodes", required=True, help="节点配置 JSON（参考 templates/cover/glyph-orbit/nodes.example.json）")
    ap.add_argument("--bg", default="", help="已有背景图（跳过 MiniMax）")
    ap.add_argument("--minimax-ref", default="", help="用 MiniMax 图像 edits 生成背景时的参考图（本片真实甲骨照片）")
    ap.add_argument("--minimax-prompt", default=str(PROMPT), help="MiniMax 提示词文件（默认模板 prompt_bg.txt）")
    ap.add_argument("--region", choices=["us", "cn"], default="us", help="MiniMax 区域（须与 key 匹配）")
    ap.add_argument("--bg-size", default="2720x1536", help="MiniMax 输出尺寸（默认 16:9）")
    ap.add_argument("--name", default="", help="输出名（默认取节点配置的 char）")
    ap.add_argument("--work-dir", default="", help="cover.html 工作目录（默认 <P>/cover）")
    ap.add_argument("--out", default="", help="封面 JPEG 输出（默认 <P>/deliverables/汉字【X】（总结）_封面.jpg，v1.23.0；缺 summary 回退 汉字<char>_封面_古字环绕版.jpg）")
    ap.add_argument("--brand-base", default="", help="官方 logo 底图（默认 <P>/video/stage/assets/brand/logo_zhizhen_base.png，回退 S/assets/brand/）")
    ap.add_argument("--brand-lens", default="", help="官方 logo 放大镜层（默认同上 logo_zhizhen_lens.png）")
    ap.add_argument("--chrome", default=os.environ.get("CHROME_PATH", DEFAULT_CHROME), help="Chrome/Chromium 可执行文件")
    ap.add_argument("--quality", type=int, default=93, help="JPEG 质量（默认 93）")
    ap.add_argument("--timeout", type=int, default=900, help="MiniMax 请求超时秒（默认 900）")
    ap.add_argument("--html-only", action="store_true", help="只写 cover.html，不截图（调试用）")
    a = ap.parse_args()

    project = Path(a.project).resolve()
    cfg = json.loads(Path(a.nodes).read_text(encoding="utf-8"))
    char = cfg.get("char", "")
    if not char:
        raise SystemExit("nodes json missing 'char'")
    name = a.name or char
    work = Path(a.work_dir).resolve() if a.work_dir else project / "cover"
    work.mkdir(parents=True, exist_ok=True)
    html_path = work / "cover.html"

    # ---- background ----
    bg_info = {"mode": "existing"}
    if a.bg:
        bg = Path(a.bg).resolve()
    elif a.minimax_ref:
        ref = Path(a.minimax_ref).resolve()
        if not ref.exists():
            raise SystemExit(f"minimax ref not found: {ref}")
        bg = run_minimax(project, ref, Path(a.minimax_prompt), a.region, f"{name}_cover_bg", a.bg_size, a.timeout)
        st_path = project / "logs" / "minimax" / f"image_{name}_cover_bg_state.json"
        bg_info = {"mode": "minimax_edits", "model": "MiniMax-H3-Image", "region": a.region, "ref": str(ref),
                   "state": str(st_path), "usage": json.loads(st_path.read_text(encoding="utf-8")).get("usage", {}) if st_path.exists() else {}}
    else:
        raise SystemExit("需要 --bg <已有背景> 或 --minimax-ref <参考图> 之一")
    if not bg.exists():
        raise SystemExit(f"background not found: {bg}")

    # ---- brand logos ----
    def pick(explicit: str, fname: str) -> Path:
        cands = [Path(explicit)] if explicit else []
        cands += [project / "video" / "stage" / "assets" / "brand" / fname, SKILL / "assets" / "brand" / fname]
        for c in cands:
            if c.exists():
                return c.resolve()
        raise SystemExit(f"brand logo not found: {fname}")

    brand_base = pick(a.brand_base, "logo_zhizhen_base.png")
    brand_lens = pick(a.brand_lens, "logo_zhizhen_lens.png")

    # ---- compose html ----
    pts, nodes_html = build_nodes(cfg, work, project)
    c = cfg.get("center", {})
    center_size = int(c.get("size", 420)); center_top = int(c.get("top", 514)); center_left = int(c.get("left", 960))
    halo_top = center_top - 6
    rep = {
        "{{PAGE_TITLE}}": cfg.get("page_title", f"汉字「{char}」· 封面（古字前身环绕版）"),
        "{{BG_URL}}": rel(bg, work),
        "{{BRAND_BASE_URL}}": rel(brand_base, work),
        "{{BRAND_LENS_URL}}": rel(brand_lens, work),
        "{{CENTER_CHAR}}": char,
        "{{CENTER_STYLE}}": f"left:{center_left}px;top:{center_top}px;font-size:{center_size}px;",
        "{{HALO_STYLE}}": f"top:{halo_top}px;",
        "{{ORBIT_SVG}}": orbit_svg(cfg, pts),
        "{{NODES_HTML}}": nodes_html,
        "{{TITLE}}": cfg.get("title", ""),
        "{{SUBTITLE}}": cfg.get("subtitle", ""),
        "{{BRAND_SUB}}": cfg.get("brand_sub", ""),
        "{{CASE}}": cfg.get("case", "字侦探事务所 · 汉字科普"),
        "{{FOOT}}": cfg.get("foot", ""),
    }
    html = TEMPLATE.read_text(encoding="utf-8")
    for k, v in rep.items():
        html = html.replace(k, str(v))
    if "{{" in html:
        left = sorted(set(p.split("}}")[0] + "}}" for p in html.split("{{")[1:]))
        raise SystemExit("unreplaced placeholders: " + ", ".join(left))
    html_path.write_text(html, encoding="utf-8")
    print("html", html_path, len(html), "chars; nodes", len(cfg["nodes"]))
    if a.html_only:
        return 0

    # ---- screenshot ----
    raw = work / "cover_raw.png"
    url = "file:///" + str(html_path).replace("\\", "/")
    r = subprocess.run([a.chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
                        "--window-size=1920,1080", f"--screenshot={raw}", "--virtual-time-budget=4000", url],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
    if r.returncode != 0 or not raw.exists():
        raise SystemExit("chrome screenshot failed: " + (r.stderr or "")[-600:])
    from PIL import Image
    im = Image.open(raw).convert("RGB")
    if im.size != (1920, 1080):
        im = im.crop((0, 0, min(1920, im.size[0]), min(1080, im.size[1])))
    if a.out:
        out = Path(a.out).resolve()
    else:
        # v1.23.0：默认 deliverables/汉字【X】（总结）_封面.jpg（读 script.json 的 summary；缺则回退旧名）
        out = None
        try:
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            from deliverable_names import deliverable_path
            out = deliverable_path(project, "cover", char=char)
        except SystemExit:
            out = None
        except Exception:
            out = None
        if out is None:
            out = project / "deliverables" / f"汉字{char}_封面_古字环绕版.jpg"
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out, "JPEG", quality=a.quality, optimize=True)

    # ---- report ----
    report_path = project / "logs" / "cover_report.json"
    report = {}
    if report_path.exists():
        try:
            report = json.loads(report_path.read_text(encoding="utf-8"))
        except Exception:
            report = {}
    report["cover"] = {
        "generated_at": _dt.datetime.now().isoformat(timespec="seconds"),
        "title": out.stem, "html": str(html_path), "raw_png": str(raw), "out": str(out), "out_bytes": out.stat().st_size,
        "size": list(im.size), "quality": a.quality, "center": {"char": char, "size": center_size, "top": center_top},
        "nodes": [{"angle": n.get("angle"), "kind": n.get("kind", "img"), "label": n.get("label", ""), "src": n.get("src") or n.get("char", ""),
                   "borrow": n.get("borrow", ""), "sub": n.get("sub", "")} for n in cfg["nodes"]],
        "background": {"file": str(bg), **bg_info},
        "brand": {"base": str(brand_base), "lens": str(brand_lens)},
        "note": cfg.get("note", ""),
        "aigc_disclosure": "封面背景若为 MiniMax 图像编辑生成，须在制作说明披露，不得冒充文物照片" if bg_info["mode"] != "existing" else "背景为已有图片（记录来源与授权）",
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("saved", out, out.stat().st_size, "bytes; report", report_path)
    print("NEXT: 用 vision_read 复检 1–3 轮（中心字是否醒目、节点字形/标签是否清晰、有无重叠裁切），再写入制作说明。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
