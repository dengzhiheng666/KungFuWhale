#!/usr/bin/env python3
"""Deterministic QA report for a rendered video: streams, frames, decode, loudness, chapters, SRT, faststart.

Example:
  python qa_video.py final.mp4 --expected-duration 195 --frames 5850 --srt final.srt --expected-chapters 8 --json logs/qa.json
"""
from __future__ import annotations


import sys as _sys
for _stream in (_sys.stdout, _sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
import argparse, json, os, re, subprocess, sys
from pathlib import Path


def exe(name: str) -> str:
    envk = name.upper() + "_PATH"
    envval = os.environ.get(envk)
    if envval:
        return envval
    if name == "ffprobe" and os.environ.get("FFMPEG_PATH"):
        p = Path(os.environ["FFMPEG_PATH"]); return str(p.with_name("ffprobe.exe" if p.suffix.lower() == ".exe" else "ffprobe"))
    return name


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--expected-duration", type=float, default=None)
    ap.add_argument("--frames", type=int, default=None)
    ap.add_argument("--srt", default=None)
    ap.add_argument("--expected-chapters", type=int, default=None)
    ap.add_argument("--width", type=int, default=1920)
    ap.add_argument("--height", type=int, default=1080)
    ap.add_argument("--fps", type=float, default=30.0)
    ap.add_argument("--lufs-target", type=float, default=-14.5)
    ap.add_argument("--lufs-tol", type=float, default=0.8)
    ap.add_argument("--tp-max", type=float, default=-0.5, help="maximum acceptable ebur128 true peak (dBFS)")
    ap.add_argument("--json", default=None)
    ap.add_argument("--duration-tol", type=float, default=0.05)
    args = ap.parse_args()
    path = Path(args.file)
    errs: list[str] = []
    if not path.is_file():
        raise SystemExit(f"not found: {path}")
    try:
        info = json.loads(subprocess.check_output([exe("ffprobe"), "-v", "error", "-show_format", "-show_streams", "-show_chapters", "-of", "json", str(path)], text=True, encoding="utf-8"))
    except subprocess.CalledProcessError as e:
        print(e.stderr, file=sys.stderr); return 2
    v = next((s for s in info["streams"] if s.get("codec_type") == "video"), None)
    a = next((s for s in info["streams"] if s.get("codec_type") == "audio"), None)
    fmt = info["format"]; chapters = info.get("chapters", [])
    if not v: errs.append("no video stream"); raise SystemExit("no video stream")
    try:
        nrf = json.loads(subprocess.check_output([exe("ffprobe"), "-v", "error", "-select_streams", "v:0", "-count_frames", "-show_entries", "stream=nb_read_frames", "-of", "json", str(path)], text=True))
        nb_read = int(nrf["streams"][0].get("nb_read_frames", 0))
    except Exception:
        nb_read = None
    duration = float(fmt.get("duration", 0)); size_mb = round(int(fmt.get("size", 0)) / 1048576, 2)
    if args.expected_duration is not None and abs(duration - args.expected_duration) > args.duration_tol:
        errs.append(f"duration {duration} != expected {args.expected_duration}")
    if args.frames is not None and nb_read != args.frames:
        errs.append(f"decoded frames {nb_read} != expected {args.frames}")
    if v.get("width") != args.width or v.get("height") != args.height:
        errs.append(f"size {v.get('width')}x{v.get('height')} != {args.width}x{args.height}")
    if v.get("pix_fmt") != "yuv420p": errs.append(f"pix_fmt {v.get('pix_fmt')} != yuv420p")
    if abs(eval(v.get("r_frame_rate", "0/1")) - args.fps) > 0.01:
        errs.append(f"fps {v.get('r_frame_rate')} != {args.fps}")
    if not a:
        errs.append("no audio stream")
        ainfo = {}
    else:
        ainfo = {"codec": a.get("codec_name"), "sample_rate": a.get("sample_rate"), "channels": a.get("channels"), "bit_rate": a.get("bit_rate")}
        if a.get("codec_name") != "aac": errs.append(f"audio codec {a.get('codec_name')} != aac")
        if a.get("sample_rate") != "48000": errs.append(f"sample_rate {a.get('sample_rate')} != 48000")
        if a.get("channels") != 2: errs.append(f"channels {a.get('channels')} != 2")
    if args.expected_chapters is not None and len(chapters) != args.expected_chapters:
        errs.append(f"chapters {len(chapters)} != expected {args.expected_chapters}")

    # full decode error check
    dec = subprocess.run([exe("ffmpeg"), "-v", "error", "-i", str(path), "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    dec_err = dec.stderr.strip()
    if dec.returncode != 0 or dec_err:
        errs.append(f"decode errors: {dec_err[:500]}")

    # loudness (EBU R128)
    lufs = tp = lra = None
    try:
        run = subprocess.run([exe("ffmpeg"), "-hide_banner", "-nostats", "-i", str(path), "-filter_complex", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace")
        tail = run.stderr[run.stderr.rfind("Summary:"):]
        mi = re.search(r"I:\s+(-?[0-9.]+)\s+LUFS", tail)
        mp = re.search(r"Peak:\s+(-?[0-9.]+)\s+dBFS", tail)
        ml = re.search(r"LRA:\s+([0-9.]+)\s+LU", tail)
        lufs = float(mi.group(1)) if mi else None
        tp = float(mp.group(1)) if mp else None
        lra = float(ml.group(1)) if ml else None
        if lufs is None: errs.append("could not measure LUFS")
        elif abs(lufs - args.lufs_target) > args.lufs_tol: errs.append(f"LUFS {lufs} outside {args.lufs_target}±{args.lufs_tol}")
        if tp is not None and tp > args.tp_max: errs.append(f"true peak {tp} dBFS above {args.tp_max}")
    except Exception as e:
        errs.append(f"loudness measurement failed: {e}")

    # faststart: moov before mdat in the first bytes (a simple check)
    head = path.read_bytes()[:5 * 1024 * 1024]
    mo, md = head.find(b"moov"), head.find(b"mdat")
    faststart = bool(mo >= 0 and (md < 0 or mo < md))

    srt_info = None
    if args.srt:
        try:
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            from build_srt import parse_srt, validate, fmt_ts
            cues = parse_srt(Path(args.srt).read_text(encoding="utf-8-sig"))
            se = validate(cues, duration)
            if se: errs.extend(se)
            srt_info = {"count": len(cues), "first": fmt_ts(cues[0]["start"]) if cues else None, "last_end": fmt_ts(cues[-1]["end"]) if cues else None}
        except Exception as e:
            errs.append(f"SRT error: {e}")

    report = {
        "file": str(path), "size_mb": size_mb, "duration_sec": duration, "frames_decoded": nb_read,
        "video": {"codec": v.get("codec_name"), "profile": v.get("profile"), "width": v.get("width"), "height": v.get("height"),
                  "r_frame_rate": v.get("r_frame_rate"), "pix_fmt": v.get("pix_fmt"), "nb_frames": v.get("nb_frames")},
        "audio": ainfo,
        "loudness": {"integrated_lufs": lufs, "true_peak_dbfs": tp, "lra_lu": lra},
        "chapters": [{"start": c.get("start_time"), "end": c.get("end_time"), "title": c.get("tags", {}).get("title")} for c in chapters],
        "faststart": faststart, "decode_errors": dec_err[:1000] if dec_err else "", "srt": srt_info,
        "tags": {k: fmt.get("tags", {}).get(k) for k in ("title", "artist", "comment")},
        "errors": errs, "ok": not errs,
    }
    if not faststart: errs.append("faststart check failed (moov after mdat or missing)")
    report["ok"] = not errs
    print(f"{path.name}: {duration:.3f}s, {nb_read} frames, {v.get('width')}x{v.get('height')}@{v.get('r_frame_rate')}, audio={ainfo.get('codec')}/{ainfo.get('sample_rate')}/{ainfo.get('channels')}ch, chapters={len(chapters)}, LUFS={lufs}, TP={tp}, LRA={lra}, faststart={faststart}, decode_errors={len(dec_err)}")
    if srt_info: print("SRT:", srt_info)
    if errs:
        print("QA FAILED:")
        for e in errs: print(" -", e)
    else:
        print("QA OK")
    if args.json:
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print("wrote", args.json)
    return 0 if not errs else 1


if __name__ == "__main__":
    raise SystemExit(main())
