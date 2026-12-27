#!/usr/bin/env python3
"""Optional MiniMax speech-2.8-hd TTS with word-level timestamps.

The skill's default main narrator is DeepSeek TTS `stella` via KFW text_to_speech (or
DeepSeek's /v1/tools/tts), not this script. Use MiniMax only when the user supplied a
matching regional key and explicitly wants an extra MiniMax voice.

Examples:
  python minimax_tts.py --text "月夜，古戏台的灯忽然亮了。" --id s1 --out-dir audio/tts
  python minimax_tts.py --lines-json lines.json --out-dir audio/tts --region us

lines.json for this script: [{"id":"s1","tts_text":"...","text":"...","speed":1.10,"emotion":"fluent","pitch":-1}, ...]
Writes <id>.mp3, <id>.subtitles.json and manifest.json. Never logs keys or audio hex.
"""
from __future__ import annotations


import sys as _sys
for _stream in (_sys.stdout, _sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
import argparse, json, subprocess, sys, time
from pathlib import Path
import requests
from env import env, minimax_settings, safe_error_text

API_PATH = "/v1/t2a_v2"
DEFAULT_VOICE = "Chinese (Mandarin)_Warm_Bestie"  # optional female MiniMax voice; main narrator is DeepSeek stella


def probe_duration(path: Path) -> float | None:
    exe = env("FFPROBE_PATH", "ffprobe")
    try:
        out = subprocess.check_output(
            [exe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
            text=True, timeout=20,
        )
        return round(float(out.strip()), 3)
    except Exception:
        return None


def synthesize(spec: dict, out_dir: Path, region: str, defaults: dict) -> dict:
    text = spec.get("tts_text") or spec.get("text")
    if not text:
        raise ValueError(f"{spec.get('id')}: missing text/tts_text")
    clip_id = spec.get("id") or "line"
    body = {
        "model": spec.get("model", defaults["model"]),
        "text": text,
        "stream": False,
        "language_boost": spec.get("language_boost", "Chinese"),
        "output_format": "hex",
        "voice_setting": {
            "voice_id": spec.get("voice_id", defaults["voice_id"]),
            "speed": spec.get("speed", defaults["speed"]),
            "vol": spec.get("vol", 1.0),
            "pitch": spec.get("pitch", defaults["pitch"]),
            "emotion": spec.get("emotion", defaults["emotion"]),
        },
        "audio_setting": {
            "sample_rate": defaults["sample_rate"], "bitrate": defaults["bitrate"],
            "format": "mp3", "channel": 1,
        },
        "subtitle_enable": True,
        "subtitle_type": "word",
        "text_normalization_mode": "quality",
    }
    base, key, _ = minimax_settings(region)
    t0 = time.time()
    r = requests.post(base + API_PATH, headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                      json=body, timeout=180)
    try:
        j = r.json()
    except Exception:
        raise RuntimeError(f"{clip_id}: HTTP {r.status_code}: {safe_error_text(r.text)}")
    br = j.get("base_resp", {})
    if r.status_code != 200 or br.get("status_code") != 0:
        raise RuntimeError(f"{clip_id}: HTTP {r.status_code} base_resp={br}: {safe_error_text(str(j))}")
    audio = (j.get("data") or {}).get("audio")
    if not audio:
        raise RuntimeError(f"{clip_id}: no data.audio in response; keys={(j.get('data') or {}).keys()}")
    out_dir.mkdir(parents=True, exist_ok=True)
    mp3 = out_dir / f"{clip_id}.mp3"
    mp3.write_bytes(bytes.fromhex(audio))

    # word-level subtitle file is a temporary URL; download immediately, never store the URL
    subtitles_path = None
    subtitle_url = (j.get("data") or {}).get("subtitle_file")
    subj = None
    if subtitle_url:
        for attempt in range(5):
            try:
                sr = requests.get(subtitle_url, timeout=40)
                if sr.status_code == 200 and sr.text.lstrip().startswith("["):
                    subj = sr.json()
                    subtitles_path = out_dir / f"{clip_id}.subtitles.json"
                    subtitles_path.write_text(json.dumps(subj, ensure_ascii=False, indent=2), encoding="utf-8")
                    break
            except Exception:
                pass
            time.sleep(1.2)

    words = []
    pron = []
    if subj:
        for seg in subj:
            pron.append(seg.get("pronounce_text", ""))
            for w in seg.get("timestamped_words", []):
                words.append({"word": w.get("word"), "time_begin": w.get("time_begin"), "time_end": w.get("time_end")})
    dur = probe_duration(mp3)
    result = {
        "id": clip_id, "text": text, "display": spec.get("text") or spec.get("subtitle") or text,
        "voice_id": body["voice_setting"]["voice_id"], "speed": body["voice_setting"]["speed"],
        "pitch": body["voice_setting"]["pitch"], "emotion": body["voice_setting"]["emotion"],
        "file": str(mp3), "subtitles": str(subtitles_path) if subtitles_path else None,
        "duration_sec": dur, "extra_info": j.get("extra_info", {}),
        "pronounce_text": " / ".join(p for p in pron if p),
        "words": words, "elapsed_sec": round(time.time() - t0, 2),
        "usage_characters": (j.get("extra_info") or {}).get("usage_characters"),
    }
    print(f"{clip_id}: {dur}s, {result['usage_characters']} chars, pron={result['pronounce_text'][:80]!r}, elapsed={result['elapsed_sec']}s")
    return result


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--text", help="single line text")
    src.add_argument("--text-file", help="UTF-8 text file containing one line")
    src.add_argument("--lines-json", help="JSON list of line specs (id, tts_text/text, optional voice settings)")
    ap.add_argument("--id", help="clip id for --text/--text-file (default: line)")
    ap.add_argument("--out-dir", default="tts_out")
    ap.add_argument("--voice-id", default=DEFAULT_VOICE)
    ap.add_argument("--model", default="speech-2.8-hd")
    ap.add_argument("--speed", type=float, default=1.06)
    ap.add_argument("--pitch", type=int, default=-1)
    ap.add_argument("--emotion", default="fluent")
    ap.add_argument("--region", choices=["us", "cn"], default="us",
                    help="MiniMax API edition: us=international (api.minimax.io, MINIMAX_API_KEY_US), "
                         "cn=China (api.minimaxi.com, MINIMAX_API_KEY_CN); must match the user's key")
    ap.add_argument("--sample-rate", type=int, default=44100)
    ap.add_argument("--bitrate", type=int, default=256000)
    ap.add_argument("--only", default="", help="comma-separated ids to synthesize when using --lines-json")
    ap.add_argument("--skip-existing", action="store_true")
    args = ap.parse_args()
    out_dir = Path(args.out_dir)
    defaults = {"model": args.model, "voice_id": args.voice_id, "speed": args.speed, "pitch": args.pitch,
                "emotion": args.emotion, "sample_rate": args.sample_rate, "bitrate": args.bitrate}
    if args.lines_json:
        specs = json.loads(Path(args.lines_json).read_text(encoding="utf-8-sig"))
        if isinstance(specs, dict):
            specs = specs.get("lines", specs.get("cues", []))
        only = {x.strip() for x in args.only.split(",") if x.strip()}
        specs = [s for s in specs if (not only or s.get("id") in only)]
        manifest = {"model": args.model, "voice_id": args.voice_id, "lines": []}
        manifest_path = out_dir / "manifest.json"
        for spec in specs:
            mp3 = out_dir / f"{spec.get('id')}.mp3"
            if args.skip_existing and mp3.exists():
                print(f"{spec.get('id')}: exists, skipped")
                continue
            res = synthesize(spec, out_dir, args.region, defaults)  # fail fast on first error
            manifest["lines"].append(res)
            manifest_path.parent.mkdir(parents=True, exist_ok=True)
            manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"manifest: {manifest_path} ({len(manifest['lines'])} clips)")
    else:
        text = args.text if args.text is not None else Path(args.text_file).read_text(encoding="utf-8").strip()
        spec = {"id": args.id or "line", "text": text, "tts_text": text}
        res = synthesize(spec, out_dir, args.region, defaults)
        (out_dir / f"{res['id']}.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RuntimeError as e:
        print("ERROR:", e, file=sys.stderr)
        raise SystemExit(1)
