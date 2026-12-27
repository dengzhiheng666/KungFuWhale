#!/usr/bin/env python3
"""MiniMax-H3-Image: text-to-image or reference-image edit (sync).

Examples:
  python minimax_image.py --endpoint generations --prompt-file bg_prompt.txt --size 2720x1536 --name stage_bg
  python minimax_image.py --endpoint edits --refs family.png --prompt-file pair_prompt.txt --size 2720x1536 --name pair

Downloads generated images to --out-dir; writes a small state json (usage/elapsed/files) to --log-dir.
The request body (reference images as base64) and temporary signed URLs are never logged.
"""
from __future__ import annotations


import sys as _sys
for _stream in (_sys.stdout, _sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
import argparse, base64, json, sys, time
from pathlib import Path
import requests
from env import minimax_settings, safe_error_text

MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}


def data_url(path: Path) -> str:
    if not path.is_file():
        raise SystemExit(f"Reference not found: {path}")
    mime = MIME.get(path.suffix.lower(), "image/png")
    if path.stat().st_size > 63 * 1024 * 1024:
        raise SystemExit(f"Reference too large (>63 MB): {path}")
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--endpoint", choices=["generations", "edits"], required=True)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--prompt")
    g.add_argument("--prompt-file")
    ap.add_argument("--refs", default="", help="comma-separated reference images (required for edits)")
    ap.add_argument("--name", default="image")
    ap.add_argument("--out-dir", default="gen")
    ap.add_argument("--log-dir", default="logs")
    ap.add_argument("--size", default="2720x1536")
    ap.add_argument("--aspect-ratio", default=None, help="optional; do not combine with --size usage if unsupported")
    ap.add_argument("--n", type=int, default=1)
    ap.add_argument("--model", default="MiniMax-H3-Image")
    ap.add_argument("--region", choices=["us", "cn"], default="us",
                    help="MiniMax API edition: us=international (api.minimax.io, MINIMAX_API_KEY_US), "
                         "cn=China (api.minimaxi.com, MINIMAX_API_KEY_CN); must match the user's key")
    ap.add_argument("--timeout", type=int, default=900)
    args = ap.parse_args()

    prompt = args.prompt if args.prompt is not None else Path(args.prompt_file).read_text(encoding="utf-8").strip()
    refs = [Path(x.strip()) for x in args.refs.split(",") if x.strip()]
    if args.endpoint == "edits" and not refs:
        raise SystemExit("--endpoint edits requires --refs")
    if args.endpoint == "generations" and refs:
        raise SystemExit("generations takes no references; use edits")
    base, key, _ = minimax_settings(args.region)
    url = base + ("/v1/images/edits" if args.endpoint == "edits" else "/v1/images/generations")
    payload = {"model": args.model, "prompt": prompt, "n": args.n, "response_format": "url"}
    if args.aspect_ratio:
        payload["aspect_ratio"] = args.aspect_ratio
    elif args.size:
        payload["size"] = args.size
    if refs:
        payload["images"] = [{"image_url": data_url(p)} for p in refs]

    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    print(f"POST {url} refs={len(refs)} size={args.size} n={args.n}", flush=True)
    t0 = time.time()
    r = requests.post(url, headers=headers, json=payload, timeout=args.timeout)
    elapsed = round(time.time() - t0, 1)
    try:
        j = r.json()
    except Exception:
        raise RuntimeError(f"HTTP {r.status_code}: {safe_error_text(r.text)}")
    if r.status_code != 200:
        raise RuntimeError(f"HTTP {r.status_code}: {safe_error_text(json.dumps(j, ensure_ascii=False))}")
    usage = j.get("usage", {})
    print(f"HTTP {r.status_code} elapsed={elapsed}s usage={usage} output_format={j.get('output_format')}", flush=True)

    out_dir, log_dir = Path(args.out_dir), Path(args.log_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    log_dir.mkdir(parents=True, exist_ok=True)
    saved = []
    ext = j.get("output_format") or "jpeg"
    ext = "jpg" if ext in ("jpeg", "jpg") else ext
    for i, it in enumerate(j.get("data", [])):
        if it.get("error"):
            print(f"item {i} error: {it['error']}", flush=True)
            continue
        if it.get("url"):
            rr = requests.get(it["url"], timeout=300)
            rr.raise_for_status()
            data = rr.content
        elif it.get("b64_json"):
            data = base64.b64decode(it["b64_json"])
        else:
            print(f"item {i}: no url/b64_json, keys={list(it)}", flush=True)
            continue
        fn = out_dir / f"{args.name}_{i}.{ext}"
        fn.write_bytes(data)
        saved.append(str(fn))
        print(f"saved {fn} ({len(data)} bytes)", flush=True)
    state = {"name": args.name, "endpoint": args.endpoint, "model": args.model, "refs": [p.name for p in refs],
             "size": args.size, "n": args.n, "sec": elapsed, "usage": usage, "saved": saved,
             "prompt_chars": len(prompt)}
    (log_dir / f"image_{args.name}_state.json").write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    if not saved:
        raise RuntimeError("No images were saved; inspect API error/response summary above.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RuntimeError as e:
        print("ERROR:", e, file=sys.stderr)
        raise SystemExit(1)
