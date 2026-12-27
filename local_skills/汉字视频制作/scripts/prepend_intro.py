#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Prepend the fixed 字侦探事务所 brand intro to a finished main video (default 10 s).

What it does (without re-encoding the 180 s main video):
  1. normalises the supplied intro to the main's resolution / fps / H.264 yuv420p (10.0 s, 300 frames);
  2. stream-copies intro + main video into one continuous H.264 track;
  3. keeps the intro's original sound (default +6 dB, true peak safely below -1 dBFS),
     delays the main audio by the intro duration, with a 0.25 s J-cut crossfade at the boundary;
  4. shifts an external SRT and FFMETADATA chapters by the intro duration, adds an intro chapter;
  5. writes a new final MP4 with faststart and returns a JSON verification report.

Example (from W):
  python -B "<global-skill>/scripts/prepend_intro.py" \
    --main "陈/deliverables/main_180s.mp4" \
    --out "陈/deliverables/汉字陈_一个字三重身份_片头版_190秒.mp4" \
    --srt-in "陈/deliverables/main_180s.srt" --srt-out "陈/logs/final_with_intro.srt" \
    --ffmeta-in "陈/build/chapters.ffmeta" --ffmeta-out "陈/build/chapters_with_intro.ffmeta" \
    --title "汉字「陈」· 一个字，三重身份（片头+180秒正片）" \
    --report "陈/logs/intro_merge_report.json"

Requires ffmpeg/ffprobe (or FFMPEG_PATH / FFPROBE_PATH). The default --intro is the
10.048 s clip bundled at assets/intro/开头_去水印.mp4.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from fractions import Fraction
from pathlib import Path


def exe(name: str) -> str:
    value = os.environ.get(name.upper() + "_PATH")
    if value:
        return value
    if name == "ffprobe" and os.environ.get("FFMPEG_PATH"):
        p = Path(os.environ["FFMPEG_PATH"])
        return str(p.with_name("ffprobe.exe" if p.suffix.lower() == ".exe" else "ffprobe"))
    found = shutil.which(name)
    if found:
        return found
    raise SystemExit(f"Cannot find {name}; set {name.upper()}_PATH or put it on PATH")


def run(cmd, *, capture=False):
    print("RUN:", " ".join(str(x) for x in cmd[:9]), "...")
    if capture:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode:
            raise SystemExit("command failed (%s)\n%s\n%s" % (r.returncode, r.stdout[-3000:], r.stderr[-5000:]))
        return r.stdout
    subprocess.run(cmd, check=True)


def probe(path: Path):
    data = json.loads(subprocess.check_output([
        exe("ffprobe"), "-v", "error", "-show_format", "-show_streams", "-show_chapters", "-of", "json", str(path)
    ], text=True, encoding="utf-8", errors="replace"))
    v = next(s for s in data["streams"] if s.get("codec_type") == "video")
    a = next((s for s in data["streams"] if s.get("codec_type") == "audio"), None)
    return data, v, a


def fps_of(stream):
    return Fraction(stream.get("avg_frame_rate") or stream.get("r_frame_rate") or "30/1")


def sha256(path: Path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def srt_shift(text: str, ms: int) -> str:
    def conv(m):
        h, mi, s, milli = map(int, m.groups())
        total = ((h * 60 + mi) * 60 + s) * 1000 + milli + ms
        h2, total = divmod(total, 3600000)
        mi2, total = divmod(total, 60000)
        s2, milli2 = divmod(total, 1000)
        return f"{h2:02d}:{mi2:02d}:{s2:02d},{milli2:03d}"
    return re.sub(r"(\d{2}):(\d{2}):(\d{2}),(\d{3})", conv, text)


def ffmeta_shift(text: str, ms: int, intro_ms: int, intro_title: str, title=None) -> str:
    lines = text.splitlines()
    first = next((i for i, line in enumerate(lines) if line.strip() == "[CHAPTER]"), len(lines))
    head = lines[:first]
    if title:
        head = ["title=" + title if line.startswith("title=") else line for line in head]
    body = lines[first:]
    blocks = []
    cur = None
    for line in body:
        if line.strip() == "[CHAPTER]":
            cur = []
            blocks.append(cur)
        elif cur is not None:
            cur.append(line)
    out_blocks = [[
        "[CHAPTER]", "TIMEBASE=1/1000", "START=0", f"END={intro_ms}", "title=" + intro_title
    ]]
    for block in blocks:
        new = []
        for line in block:
            m = re.match(r"^(START|END)=(\d+)$", line.strip())
            if m:
                new.append(m.group(1) + "=" + str(int(m.group(2)) + ms))
            else:
                new.append(line)
        out_blocks.append(["[CHAPTER]"] + new)
    return "\n".join(head + [x for b in out_blocks for x in b]) + "\n"


def main() -> int:
    here = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--intro", default=str(here.parent / "assets" / "intro" / "开头_去水印.mp4"))
    ap.add_argument("--main", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workdir", default=None)
    ap.add_argument("--duration", type=float, default=10.0, help="intro duration after normalisation (s)")
    ap.add_argument("--xfade", type=float, default=0.25, help="audio J-cut crossfade at the boundary (s)")
    ap.add_argument("--intro-gain-db", type=float, default=6.0, help="gain on the intro's original audio")
    ap.add_argument("--srt-in", default=None)
    ap.add_argument("--srt-out", default=None)
    ap.add_argument("--ffmeta-in", default=None)
    ap.add_argument("--ffmeta-out", default=None)
    ap.add_argument("--intro-title", default="片头｜字侦探事务所")
    ap.add_argument("--title", default=None, help="optional replacement for FFMETADATA title")
    ap.add_argument("--report", default=None)
    ap.add_argument("--keep-work", action="store_true")
    args = ap.parse_args()

    intro = Path(args.intro).resolve()
    main = Path(args.main).resolve()
    out = Path(args.out).resolve()
    if not intro.is_file() or not main.is_file():
        raise SystemExit("intro or main input missing")
    if out == main:
        raise SystemExit("--out must differ from --main: keep the un-intro'd master")
    out.parent.mkdir(parents=True, exist_ok=True)
    work = Path(args.workdir).resolve() if args.workdir else out.parent / (out.stem + "_intro_work")
    work.mkdir(parents=True, exist_ok=True)
    info, mv, ma = probe(main)
    _, iv, ia = probe(intro)
    w, h = int(mv["width"]), int(mv["height"])
    fps = fps_of(mv)
    intro_frames = int(round(args.duration * float(fps)))
    intro_dur = intro_frames / float(fps)
    main_dur = float(info["format"]["duration"])
    main_frames = int(mv.get("nb_frames") or round(main_dur * float(fps)))
    total_dur = intro_dur + main_dur
    total_frames = intro_frames + main_frames
    ms = int(round(intro_dur * 1000))
    xfade = float(args.xfade)
    if xfade <= 0 or xfade >= intro_dur:
        raise SystemExit("invalid --xfade")

    # 1) normalised intro: video only, H.264 High / yuv420p / bt709, exactly 300 frames @ 30 fps
    iv_norm = work / "intro_norm_video.mp4"
    level = mv.get("level")
    cmd = [
        exe("ffmpeg"), "-y", "-hide_banner", "-loglevel", "error", "-i", str(intro),
        "-t", f"{intro_dur:.6f}", "-an", "-sn", "-dn",
        "-vf", f"fps={float(fps):.6f},scale={w}:{h}:flags=lanczos,format=yuv420p,setsar=1",
        "-r", str(fps), "-frames:v", str(intro_frames),
        "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-profile:v", "high",
    ]
    if level:
        cmd += ["-level:v", str(float(level) / 10)]
    cmd += [
        "-pix_fmt", "yuv420p", "-color_range", "tv", "-colorspace", "bt709",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-video_track_timescale", "15360",
        "-movflags", "+faststart", str(iv_norm),
    ]
    run(cmd)

    # 2) video-only main stream copy, then stream-copy concat (main frames are not re-encoded)
    main_v = work / "main_video_only.mp4"
    run([
        exe("ffmpeg"), "-y", "-hide_banner", "-loglevel", "error", "-i", str(main),
        "-map", "0:v:0", "-an", "-sn", "-dn", "-c:v", "copy", "-map_metadata", "-1", "-map_chapters", "-1",
        "-movflags", "+faststart", str(main_v),
    ])
    lst = work / "concat.txt"
    lst.write_text("".join("file '%s'\n" % str(p).replace("\\", "/").replace("'", "'\\''") for p in (iv_norm, main_v)), encoding="utf-8")
    combined = work / "video_combined.mp4"
    run([
        exe("ffmpeg"), "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
        "-map", "0:v:0", "-c:v", "copy", "-video_track_timescale", "15360", "-movflags", "+faststart", str(combined),
    ])

    # 3) audio: intro original sound (gain) fades into main audio's first 0.25 s, then main audio continues.
    #    The first 0.25 s of main is a J-cut heard under the intro tail; rest starts exactly at intro_dur.
    #    Total audio == total video == intro_dur + main_dur.
    fade_ms = int(round(xfade * 1000))
    dur_ms = int(round(intro_dur * 1000))
    tail_start = (dur_ms - fade_ms) / 1000.0
    graph = (
        f"[0:a]atrim=start=0:duration={intro_dur:.6f},asetpts=PTS-STARTPTS,"
        f"aresample=48000:first_pts=0,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
        f"volume={args.intro_gain_db}dB,afade=t=out:st={tail_start:.3f}:d={xfade:.3f}[ai];"
        f"[1:a]asplit=2[b1][b2];"
        f"[b1]atrim=start=0:duration={xfade:.3f},asetpts=PTS-STARTPTS,aresample=48000,"
        f"aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
        f"afade=t=in:st=0:d={xfade:.3f},adelay={dur_ms-fade_ms}|{dur_ms-fade_ms}[bh];"
        f"[b2]atrim=start={xfade:.3f}:end={main_dur:.6f},asetpts=PTS-STARTPTS,aresample=48000,"
        f"aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
        f"adelay={dur_ms}|{dur_ms}[br];"
        f"[ai][bh][br]amix=inputs=3:normalize=0:duration=longest,"
        f"atrim=duration={total_dur:.6f},asetpts=PTS-STARTPTS[a]"
    )
    audio_out = work / "audio_with_intro.wav"
    run([
        exe("ffmpeg"), "-y", "-hide_banner", "-loglevel", "error", "-i", str(intro), "-i", str(main),
        "-filter_complex", graph, "-map", "[a]", "-c:a", "pcm_f32le", "-ar", "48000", "-ac", "2", str(audio_out),
    ])

    # 4) shifted subtitle/chapter sidecars
    if bool(args.srt_in) != bool(args.srt_out):
        raise SystemExit("--srt-in and --srt-out must be supplied together")
    if args.srt_in:
        src = Path(args.srt_in).read_text(encoding="utf-8-sig")
        Path(args.srt_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.srt_out).write_text(srt_shift(src, ms), encoding="utf-8")
        print("shifted SRT +%d ms ->" % ms, args.srt_out)
    if bool(args.ffmeta_in) != bool(args.ffmeta_out):
        raise SystemExit("--ffmeta-in and --ffmeta-out must be supplied together")
    meta_out = Path(args.ffmeta_out) if args.ffmeta_out else None
    if args.ffmeta_in:
        meta_src = Path(args.ffmeta_in).read_text(encoding="utf-8-sig")
        meta_out.parent.mkdir(parents=True, exist_ok=True)
        meta_out.write_text(ffmeta_shift(meta_src, ms, ms, args.intro_title, args.title), encoding="utf-8")
        print("shifted chapters +%d ms and prepended intro chapter ->" % ms, meta_out)
    elif args.title:
        meta_out = work / "chapters.ffmeta"
        meta_out.write_text(";FFMETADATA1\ntitle=%s\n[CHAPTER]\nTIMEBASE=1/1000\nSTART=0\nEND=%d\ntitle=%s\n" % (args.title, ms, args.intro_title), encoding="utf-8")

    # 5) final mux: video copy, AAC 256k audio, shifted chapters/title, faststart.
    ff = [exe("ffmpeg"), "-y", "-hide_banner", "-loglevel", "error", "-i", str(combined), "-i", str(audio_out)]
    if meta_out:
        ff += ["-i", str(meta_out), "-map_metadata", "2", "-map_chapters", "2"]
    else:
        ff += ["-map_metadata", "-1", "-map_chapters", "-1"]
    ff += [
        "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k",
        "-ar", "48000", "-ac", "2", "-t", f"{total_dur:.6f}", "-movflags", "+faststart", str(out),
    ]
    run(ff)

    # 6) verify the actual output
    oi, ov, oa = probe(out)
    actual_frames = int(ov.get("nb_frames") or 0)
    errors = []
    if abs(float(oi["format"]["duration"]) - total_dur) > 0.05:
        errors.append("duration %.3f != %.3f" % (float(oi["format"]["duration"]), total_dur))
    if actual_frames and actual_frames != total_frames:
        errors.append("frames %d != %d" % (actual_frames, total_frames))
    if int(ov["width"]) != w or int(ov["height"]) != h:
        errors.append("resolution changed")
    if fps_of(ov) != fps:
        errors.append("fps changed")
    report = {
        "ok": not errors, "errors": errors, "intro": str(intro), "intro_sha256": sha256(intro),
        "main": str(main), "main_sha256": sha256(main), "out": str(out), "out_sha256": sha256(out),
        "out_bytes": out.stat().st_size, "intro_duration": intro_dur, "intro_frames": intro_frames,
        "main_duration": main_dur, "main_frames": main_frames, "total_duration": total_dur,
        "total_frames": total_frames, "xfade": xfade, "intro_gain_db": args.intro_gain_db,
        "main_video_reencoded": False, "video": {
            "codec": ov.get("codec_name"), "pix_fmt": ov.get("pix_fmt"), "width": w, "height": h,
            "fps": str(fps), "frame_count": actual_frames, "bit_rate": ov.get("bit_rate")
        },
        "audio": {"codec": oa.get("codec_name") if oa else None, "sample_rate": oa.get("sample_rate") if oa else None,
                  "channels": oa.get("channels") if oa else None, "bit_rate": oa.get("bit_rate") if oa else None},
        "chapters": len(oi.get("chapters", [])),
        "ffmeta_out": str(meta_out) if meta_out else None,
        "srt_out": str(Path(args.srt_out).resolve()) if args.srt_out else None,
        "workdir": str(work),
    }
    if args.report:
        Path(args.report).parent.mkdir(parents=True, exist_ok=True)
        Path(args.report).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("INTRO MERGE %s: %.3f s / %d frames (%d intro + %d main), chapter(s)=%d, bytes=%d" % (
        "OK" if not errors else "FAIL", total_dur, total_frames, intro_frames, main_frames,
        len(oi.get("chapters", [])), out.stat().st_size))
    print("out:", out, "sha256:", report["out_sha256"])
    if not args.keep_work and not errors:
        # Keep only the normalized intro cache and small sidecars; combined intermediates are reproducible.
        for p in (main_v, combined, audio_out):
            try: p.unlink()
            except OSError: pass
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
