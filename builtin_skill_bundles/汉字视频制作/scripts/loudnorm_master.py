#!/usr/bin/env python3
"""Two-pass EBU R128 loudness master with exact-duration trim and fades (WAV 48 kHz stereo 24-bit).

Example:
  python loudnorm_master.py --in raw_mix.wav --out intro_mix.wav --I -14.5 --TP -1.0 --duration 15 --fade-in 0.12 --fade-out 0.53

Requires ffmpeg on PATH or FFPEG_PATH env variable. Prints measured input stats; no API keys involved.
"""
from __future__ import annotations


import sys as _sys
for _stream in (_sys.stdout, _sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
import argparse, json, os, re, subprocess, sys, tempfile
from pathlib import Path


def ffmpeg() -> str:
    return os.environ.get("FFMPEG_PATH") or os.environ.get("FFPEG_PATH") or "ffmpeg"


def run(cmd: list[str]) -> str:
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        raise RuntimeError("ffmpeg failed:\n" + p.stderr[-2500:])
    return p.stderr


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--in", dest="src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--I", type=float, default=-14.5, help="integrated target LUFS")
    ap.add_argument("--TP", type=float, default=-1.0, help="true peak ceiling dBFS")
    ap.add_argument("--LRA", type=float, default=7.0)
    ap.add_argument("--duration", type=float, default=None, help="exact output duration seconds (pad/trim)")
    ap.add_argument("--fade-in", type=float, default=0.0)
    ap.add_argument("--fade-out", type=float, default=0.0)
    ap.add_argument("--sample-rate", type=int, default=48000)
    args = ap.parse_args()
    src = Path(args.src); dst = Path(args.out); dst.parent.mkdir(parents=True, exist_ok=True)
    target = f"loudnorm=I={args.I}:TP={args.TP}:LRA={args.LRA}"
    err = run([ffmpeg(), "-hide_banner", "-i", str(src), "-af", target + ":print_format=json", "-f", "null", "-"])
    try:
        m = re.search(r'\{\s*"input_i".*?\}', err, re.S)
        stats = json.loads(m.group(0)) if m else None
    except Exception:
        stats = None
    if not stats:
        raise RuntimeError("Could not parse loudnorm measurement. ffmpeg output tail:\n" + err[-1500:])
    print(f"pass1: I={stats['input_i']} LUFS, TP={stats['input_tp']} dBFS, LRA={stats['input_lra']}, thresh={stats['input_thresh']}")
    filt = (f"{target}:measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:measured_LRA={stats['input_lra']}:"
            f"measured_thresh={stats['input_thresh']}:offset={stats['target_offset']}:linear=true:print_format=json")
    fd, tmp_name = tempfile.mkstemp(suffix=".wav", dir=str(dst.parent))
    os.close(fd)
    tmp = Path(tmp_name)
    try:
        run([ffmpeg(), "-y", "-hide_banner", "-i", str(src), "-af", filt, "-ar", str(args.sample_rate), "-ac", "2", "-c:a", "pcm_s24le", str(tmp)])
        af = []
        if args.duration:
            af += [f"apad=whole_dur={args.duration}", f"atrim=0:{args.duration}"]
        if args.fade_in > 0:
            af.append(f"afade=t=in:st=0:d={args.fade_in}")
        if args.fade_out > 0:
            if args.duration:
                af.append(f"afade=t=out:st={max(0.0, args.duration - args.fade_out):.3f}:d={args.fade_out}")
            else:
                # no duration: apply fade-out relative to actual length via reverse trick is awkward; require duration
                raise SystemExit("--fade-out needs --duration so the start time is unambiguous")
        cmd = [ffmpeg(), "-y", "-hide_banner", "-loglevel", "error", "-i", str(tmp)]
        if af:
            cmd += ["-af", ",".join(af)]
        cmd += ["-ar", str(args.sample_rate), "-ac", "2", "-c:a", "pcm_s24le", str(dst)]
        run(cmd)
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass
    (dst.parent / (dst.stem + "_loudnorm_stats.json")).write_text(json.dumps({"target": {"I": args.I, "TP": args.TP, "LRA": args.LRA}, "pass1": stats, "duration": args.duration}, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", dst)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RuntimeError as e:
        print("ERROR:", e, file=sys.stderr)
        raise SystemExit(1)
