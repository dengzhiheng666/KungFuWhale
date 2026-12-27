#!/usr/bin/env python3
"""Assemble final MP4: stream-copy video concat (intro + body), audio concat, chapters/metadata, faststart.

Inputs should be silent, same-format H.264 1920x1080@30 yuv420p High@4.2 streams (ffmpeg-generated).
Example:
  python assemble_final.py --intro-video build/intro_silent.mp4 --body-video build/body_silent.mp4 \
    --intro-audio audio/intro_mix.wav --body-audio audio/body_mix.wav --chapters chapters.ffmeta \
    --out final.mp4 --title "..."
"""
from __future__ import annotations


import sys as _sys
for _stream in (_sys.stdout, _sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
import argparse, json, os, subprocess, sys, tempfile
from pathlib import Path


def ff() -> str: return os.environ.get("FFMPEG_PATH", "ffmpeg")
def fp() -> str:
    if os.environ.get("FFPROBE_PATH"): return os.environ["FFPROBE_PATH"]
    p = os.environ.get("FFMPEG_PATH")
    if p: return str(Path(p).with_name("ffprobe.exe" if Path(p).suffix.lower() == ".exe" else "ffprobe"))
    return "ffprobe"


def probe(path: str) -> dict:
    return json.loads(subprocess.check_output([fp(), "-v", "error", "-show_format", "-show_streams", "-show_chapters", "-of", "json", path], text=True, encoding="utf-8"))


def run(cmd: list[str]) -> None:
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        raise RuntimeError("ffmpeg failed:\n" + p.stderr[-3000:])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--intro-video", default=None)
    ap.add_argument("--body-video", required=True)
    au = ap.add_mutually_exclusive_group(required=True)
    au.add_argument("--intro-audio")
    au.add_argument("--full-audio", help="single already-concatenated full audio")
    ap.add_argument("--body-audio", default=None)
    ap.add_argument("--chapters", default=None, help="ffmetadata file (include title/artist/comment if desired)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--title", default=None)
    ap.add_argument("--artist", default=None)
    ap.add_argument("--comment", default=None)
    ap.add_argument("--work-dir", default=None)
    args = ap.parse_args()
    out = Path(args.out); out.parent.mkdir(parents=True, exist_ok=True)
    work = Path(args.work_dir) if args.work_dir else out.parent / ("_assemble_" + out.stem)
    work.mkdir(parents=True, exist_ok=True)

    # 1) video stream concat (copy, no re-encode)
    full_silent = work / "full_silent.mp4"
    intro_dur = 0.0
    if args.intro_video:
        iv = probe(args.intro_video); bv = probe(args.body_video)
        for label, info in (("intro", iv), ("body", bv)):
            v = next(s for s in info["streams"] if s["codec_type"] == "video")
            print(label, v.get("codec_name"), v.get("profile"), v.get("width"), v.get("height"), v.get("pix_fmt"), v.get("r_frame_rate"), "dur", info["format"].get("duration"))
        intro_dur = float(iv["format"]["duration"])
        lst = work / "concat_list.txt"
        lst.write_text("\n".join("file '" + str(Path(p).resolve()).replace("\\", "/") + "'" for p in (args.intro_video, args.body_video)) + "\n", encoding="utf-8")
        run([ff(), "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", "-an", str(full_silent)])
    else:
        full_silent = Path(args.body_video)

    # 2) audio (concat or use already-concatenated full)
    total_dur = None
    if args.full_audio:
        full_audio = Path(args.full_audio)
        total_dur = float(probe(str(full_audio))["format"]["duration"])
    else:
        if not args.body_audio:
            raise SystemExit("--body-audio is required with --intro-audio")
        full_audio = work / "full_mix.wav"
        bd = float(probe(args.body_audio)["format"]["duration"])
        idur = float(probe(args.intro_audio)["format"]["duration"])
        total_dur = idur + bd
        fc = f"[0:a]atrim=0:{idur},asetpts=PTS-STARTPTS[a];[1:a]atrim=0:{bd},asetpts=PTS-STARTPTS[b];[a][b]concat=n=2:v=0:a=1[out]"
        run([ff(), "-y", "-hide_banner", "-loglevel", "error", "-i", args.intro_audio, "-i", args.body_audio, "-filter_complex", fc,
             "-map", "[out]", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s24le", str(full_audio)])

    # total duration from video if audio unavailable
    if total_dur is None:
        total_dur = float(probe(str(full_silent))["format"]["duration"])
    vid_dur = float(probe(str(full_silent))["format"]["duration"])
    if abs(vid_dur - total_dur) > 0.06:
        print(f"WARNING: video duration {vid_dur:.3f}s vs audio {total_dur:.3f}s", file=sys.stderr)
    total_dur = min(vid_dur, total_dur)

    # 3) metadata: chapters file may carry tags; CLI overrides
    meta_file = None
    if args.chapters or args.title or args.artist or args.comment:
        meta_file = work / "final.ffmeta"
        if args.chapters:
            txt = Path(args.chapters).read_text(encoding="utf-8-sig").strip()
        else:
            txt = ";FFMETADATA1"
        # replace/insert simple tags at top (only simple values, escape = ; # \ newline)
        def esc(s: str) -> str: return str(s).replace("\\", "\\\\").replace("=", "\\=").replace(";", "\\;").replace("#", "\\#").replace("\n", " ")
        if args.title: txt = txt.replace(";FFMETADATA1", ";FFMETADATA1\ntitle=" + esc(args.title), 1) if "\ntitle=" not in txt else txt
        if args.artist: txt = txt.replace(";FFMETADATA1", ";FFMETADATA1\nartist=" + esc(args.artist), 1) if "\nartist=" not in txt else txt
        if args.comment: txt = txt.replace(";FFMETADATA1", ";FFMETADATA1\ncomment=" + esc(args.comment), 1) if "\ncomment=" not in txt else txt
        meta_file.write_text(txt + "\n", encoding="utf-8")

    # 4) final mux
    cmd = [ff(), "-y", "-hide_banner", "-loglevel", "error", "-i", str(full_silent), "-i", str(full_audio)]
    if meta_file:
        cmd += ["-i", str(meta_file)]
        cmd += ["-map", "0:v:0", "-map", "1:a:0", "-map_metadata", "2", "-map_chapters", "2"]
    else:
        cmd += ["-map", "0:v:0", "-map", "1:a:0"]
    cmd += ["-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-ac", "2", "-t", f"{total_dur:.6f}", "-movflags", "+faststart", str(out)]
    run(cmd)
    info = probe(str(out)); v = next(s for s in info["streams"] if s["codec_type"] == "video"); a = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    print(f"wrote {out}: {float(info['format']['duration']):.3f}s, {v['width']}x{v['height']} {v['r_frame_rate']} {v['codec_name']}, audio={a['codec_name'] if a else None}/{a.get('sample_rate') if a else None}/{a.get('channels') if a else None}, chapters={len(info.get('chapters', []))}, size={int(info['format']['size'])/1048576:.1f}MB")
    print("Now run qa_video.py on the result before delivery.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RuntimeError as e:
        print("ERROR:", e, file=sys.stderr); raise SystemExit(1)
