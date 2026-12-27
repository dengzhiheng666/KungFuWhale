#!/usr/bin/env python3
"""MiniMax-H3 video generation (async create -> poll -> download).

Modes (auto-selected):
  text          : no reference/frames
  reference     : --refs file1,file2  (each becomes role=reference_image)
  first_frame   : --first-frame file
  first_last    : --first-frame file --last-frame file

Examples:
  python minimax_h3_video.py --prompt-file prompt.txt --refs baby.png,sister.png --duration 9 --resolution 2K --out h3/take1.mp4
  python minimax_h3_video.py --prompt-file prompt.txt --duration 9 --resolution 2K --audio false --out h3/text_take.mp4

Logs contain task id, parameters, usage, file path and status only.
Never writes API keys, base64 request bodies, or temporary signed URLs.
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
QUERY_PATH = "/v2/query/video_generation/{task_id}"


def image_part(path: Path, role: str | None = None) -> dict:
    if not path.is_file():
        raise SystemExit(f"Image not found: {path}")
    if path.stat().st_size > 29 * 1024 * 1024:
        raise SystemExit(f"Image too large (>30 MB): {path}; crop/compress it first")
    mime = MIME.get(path.suffix.lower(), "image/png")
    part = {"type": "image_url", "image_url": {"url": f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode("ascii")}}
    if role:
        part["role"] = role
    return part


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--prompt")
    g.add_argument("--prompt-file")
    ap.add_argument("--refs", default="", help="reference images, comma-separated (mutually exclusive with frames)")
    ap.add_argument("--first-frame", default=None)
    ap.add_argument("--last-frame", default=None)
    ap.add_argument("--duration", type=int, default=9, help="4-15 seconds (integer)")
    ap.add_argument("--resolution", default="2K")
    ap.add_argument("--ratio", default="16:9")
    ap.add_argument("--audio", choices=["true", "false"], default="true")
    ap.add_argument("--model", default="MiniMax-H3")
    ap.add_argument("--out", required=True, help="output mp4 path")
    ap.add_argument("--take", default=None, help="log/state name (default from --out stem)")
    ap.add_argument("--log-dir", default="logs")
    ap.add_argument("--region", choices=["us", "cn"], default="us",
                    help="MiniMax API edition: us=international (api.minimax.io, MINIMAX_API_KEY_US), "
                         "cn=China (api.minimaxi.com, MINIMAX_API_KEY_CN); must match the user's key")
    ap.add_argument("--poll-sec", type=int, default=10)
    ap.add_argument("--timeout-sec", type=int, default=1700)
    args = ap.parse_args()
    if not (4 <= args.duration <= 15):
        raise SystemExit("duration must be an integer between 4 and 15")
    prompt = args.prompt if args.prompt is not None else Path(args.prompt_file).read_text(encoding="utf-8").strip()
    refs = [Path(x.strip()) for x in args.refs.split(",") if x.strip()]
    if refs and (args.first_frame or args.last_frame):
        raise SystemExit("Use either --refs or --first-frame/--last-frame, not both")
    if args.last_frame and not args.first_frame:
        raise SystemExit("--last-frame requires --first-frame")

    content = [{"type": "text", "text": prompt}]
    mode = "text"
    ref_names = [p.name for p in refs]
    if refs:
        mode = "reference"
        content += [image_part(p, "reference_image") for p in refs]
    elif args.first_frame:
        mode = "first_frame" if not args.last_frame else "first_last"
        content.append(image_part(Path(args.first_frame), "first_frame"))
        ref_names = [Path(args.first_frame).name]
        if args.last_frame:
            content.append(image_part(Path(args.last_frame), "last_frame"))
            ref_names.append(Path(args.last_frame).name)

    payload = {"model": args.model, "content": content, "duration": args.duration,
               "resolution": args.resolution, "ratio": args.ratio, "generate_audio": args.audio == "true"}
    base, key, _ = minimax_settings(args.region)
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    take = args.take or Path(args.out).stem
    log_dir = Path(args.log_dir); log_dir.mkdir(parents=True, exist_ok=True)
    state = {"take": take, "region": args.region, "model": args.model, "mode": mode, "refs": ref_names,
             "duration": args.duration, "resolution": args.resolution, "ratio": args.ratio,
             "generate_audio": payload["generate_audio"], "prompt_chars": len(prompt),
             "submitted_at": time.strftime("%Y-%m-%d %H:%M:%S")}
    state_path = log_dir / f"h3_{take}_state.json"

    def save_state():
        state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"POST video_generation mode={mode} refs={len(ref_names)} duration={args.duration} resolution={args.resolution}", flush=True)
    r = requests.post(base + "/v2/video_generation", headers=headers, json=payload, timeout=180)
    print("CREATE HTTP", r.status_code, "request_MB~", round(len(r.request.body or b"") / 1048576, 2), flush=True)
    try:
        j = r.json()
    except Exception:
        raise RuntimeError(f"create HTTP {r.status_code}: {safe_error_text(r.text)}")
    if r.status_code not in (200, 201) or not j.get("task_id"):
        state["create_error"] = safe_error_text(json.dumps(j, ensure_ascii=False))
        save_state()
        raise RuntimeError(state["create_error"])
    tid = j["task_id"]
    state["task_id"] = tid; save_state()
    print("TASK", tid, flush=True)

    t0 = time.time(); last = None; poll = 0; terminal = None
    while time.time() - t0 < args.timeout_sec:
        time.sleep(args.poll_sec); poll += 1
        try:
            q = requests.get(base + QUERY_PATH.format(task_id=tid), headers={"Authorization": f"Bearer {key}"}, timeout=50)
            task = q.json().get("task", {})
        except Exception as e:
            print("poll error", type(e).__name__, flush=True); continue
        st = task.get("status"); elapsed = int(time.time() - t0)
        if st != last or poll % 3 == 0:
            print(f"POLL {poll} +{elapsed}s status={st}", flush=True); last = st
        if st in ("succeeded", "failed", "cancelled"):
            terminal = task; break

    if terminal is None:
        state["error"] = "timeout"; save_state(); print("TIMEOUT", flush=True); return 3
    if terminal.get("status") != "succeeded":
        state["task_status"] = terminal.get("status")
        state["error"] = safe_error_text(json.dumps(task, ensure_ascii=False))[:1500]
        save_state(); print("FAILED status=", terminal.get("status"), flush=True); return 2
    state["usage"] = terminal.get("usage", {})
    url = (terminal.get("content") or {}).get("url")
    print("SUCCEEDED usage", state["usage"], flush=True)
    if not url:
        state["error"] = "no content.url"; save_state(); return 2
    dl = requests.get(url, timeout=900)
    if dl.status_code != 200:
        state["error"] = f"download HTTP {dl.status_code}"; save_state(); return 2
    out = Path(args.out); out.parent.mkdir(parents=True, exist_ok=True); out.write_bytes(dl.content)
    state.update({"file": str(out), "bytes": len(dl.content), "elapsed_sec": round(time.time() - t0, 1)})
    state.pop("task", None)
    save_state()
    print("DOWNLOAD", dl.status_code, len(dl.content), "->", out, flush=True)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RuntimeError as e:
        print("ERROR:", e, file=sys.stderr)
        raise SystemExit(1)
