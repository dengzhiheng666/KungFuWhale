#!/usr/bin/env python3
"""Voice / music / SFX mix starter for Hanzi Video Production (48 kHz stereo float -> loudnorm master).

Example (run from your project root, with config paths relative to that root):
  python skills/汉字视频制作/templates/voice/mix_template.py --config audio/mix_config.json

Config fields: duration, sample_rate, out, voice_target_rms, voice_lines[{file,start,pan,optional gain}],
music{file,rms,duck_db,gain}, sfx_gain (default 2.8), sfx[{file,start,gain,pan}], loudnorm{I,TP,LRA,fade_in,fade_out}.
All paths in the config are relative to the current working directory.
Needs: numpy, scipy, ffmpeg; loudnorm_master.py from the skill scripts directory.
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
import numpy as np
from scipy.io import wavfile
from scipy.signal import fftconvolve

FF = os.environ.get("FFMPEG_PATH", "ffmpeg")


def decode(path: str, sr: int, stereo: bool = False) -> np.ndarray:
    cmd = [FF, "-v", "error", "-i", path, "-ar", str(sr), "-ac", "2" if stereo else "1", "-f", "f32le", "-"]
    p = subprocess.run(cmd, capture_output=True)
    if p.returncode != 0:
        raise RuntimeError("decode failed: " + path + "\n" + p.stderr.decode("utf-8", "replace")[-1000:])
    x = np.frombuffer(p.stdout, dtype=np.float32).astype(np.float64)
    return x.reshape(-1, 2) if stereo else x


def norm_active(x: np.ndarray, target: float, sr: int = 48000) -> tuple[np.ndarray, np.ndarray]:
    fr = 960; m = len(x) // fr
    if m < 1:
        return x, np.zeros(len(x), dtype=bool)
    frames = np.sqrt(np.mean(x[:m * fr].reshape(m, fr) ** 2, axis=1))
    thr = max(.002, float(frames.max()) * .075); mask = frames > thr
    ra = np.sqrt(np.mean(frames[mask] ** 2)) if mask.any() else np.sqrt(np.mean(x * x))
    y = x * target / max(ra, 1e-8)
    pk = float(np.max(np.abs(y)))
    if pk > .82: y *= .82 / pk
    return y, mask


def pan_gains(pan: float) -> tuple[float, float]:
    a = (float(pan) + 1) * np.pi / 4
    return float(np.cos(a)), float(np.sin(a))


def add(buf: np.ndarray, start: float, x: np.ndarray, gain: float, pan: float = 0.0) -> None:
    i = int(round(start * SR))
    if i >= len(buf): return
    if i < 0: x = x[-i:]; i = 0
    n = min(len(x), len(buf) - i)
    if n <= 0: return
    L, R = pan_gains(pan)
    if x.ndim == 2:
        buf[i:i + n, 0] += x[:n, 0] * gain * L * 1.41421356
        buf[i:i + n, 1] += x[:n, 1] * gain * R * 1.41421356
    else:
        buf[i:i + n, 0] += x[:n] * gain * L; buf[i:i + n, 1] += x[:n] * gain * R


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("--skill-scripts", default=None, help="directory containing loudnorm_master.py (default: inferred)")
    args = ap.parse_args()
    global SR
    cfg = json.loads(Path(args.config).read_text(encoding="utf-8-sig"))
    SR = int(cfg.get("sample_rate", 48000))
    N = int(round(float(cfg["duration"]) * SR))
    vo_bus = np.zeros((N, 2)); send = np.zeros((N, 2)); act = np.zeros(N); norm_mask = np.zeros(N, bool)
    vrms = float(cfg.get("voice_target_rms", .13))
    for i, v in enumerate(cfg.get("voice_lines", [])):
        x = decode(v["file"], SR, stereo=False)
        y, mask = norm_active(x, vrms)
        n = int(SR * .005); y[:n] *= np.linspace(0, 1, n); y[-n:] *= np.linspace(1, 0, n)
        st = float(v["start"]); gain = float(v.get("gain", 1.0))
        add(vo_bus, st, y, gain, float(v.get("pan", 0.0))); add(send, st, y, gain, float(v.get("pan", 0.0)))
        a = np.zeros(len(x), bool)
        for k, ok in enumerate(mask):
            if ok: a[k * 960:min(len(x), (k + 1) * 960)] = True
        j = int(round(st * SR)); nj = min(len(a), N - j)
        if nj > 0: act[j:j + nj] = np.maximum(act[j:j + nj], a[:nj].astype(float))
    # light mono-compatible hall reverb + tiny echo on VO (optional, modest)
    rng = np.random.default_rng(808); ln = int(1.5 * SR); t = np.arange(ln) / SR
    ir = rng.standard_normal(ln) * np.exp(-t * 4.2)
    k = np.array([.12, .24, .28, .24, .12]); ir = np.convolve(ir, k, "same"); ir[: int(.018 * SR)] = 0; ir /= np.sqrt(np.sum(ir ** 2))
    wet = np.column_stack([fftconvolve(send[:, 0], ir, "full")[:N], fftconvolve(send[:, 1], ir, "full")[:N]])
    vo_bus += wet * .08
    d = int(.095 * SR); echo = np.zeros((N, 2)); echo[d:] = vo_bus[:-d] * .08; vo_bus += echo

    # music: normalize whole track RMS; optional ducking under speech activity
    mcfg = cfg.get("music")
    if mcfg:
        r, m = wavfile.read(mcfg["file"])
        if r != SR: raise RuntimeError(f"music sample rate {r} != {SR}; pre-resample to 48k stereo")
        m = m.astype(np.float64)
        if m.ndim == 1: m = np.column_stack([m, m])
        if np.max(np.abs(m)) > 1.5: m /= 32768.0
        m = m[:N] if len(m) >= N else np.vstack([m, np.zeros((N - len(m), 2))])
        m *= float(mcfg.get("rms", .020)) / max(np.sqrt(np.mean(m ** 2)), 1e-9)
        win = np.hanning(int(.5 * SR)); win /= win.sum()
        env = np.clip(fftconvolve(act, win, "same") * 1.35, 0, 1)
        duck_db = float(mcfg.get("duck_db", 9.0)); duck = 1 - (1 - 10 ** (-duck_db / 20)) * env
        music_bus = m * duck[:, None] * float(mcfg.get("gain", 1.0))
    else:
        music_bus = np.zeros((N, 2))

    sfx_bus = np.zeros((N, 2))
    for s in cfg.get("sfx", []):
        x = decode(s["file"], SR, stereo=False); add(sfx_bus, float(s["start"]), x, float(s.get("gain", .1)), float(s.get("pan", 0.0)))
    # v1.8.0: effects must be clearly audible; old 0.95x was buried under narration.
    sfx_gain = float(cfg.get("sfx_gain", 2.8))
    mix = vo_bus + music_bus + sfx_gain * sfx_bus
    pk = float(np.max(np.abs(mix)))
    if pk > .97: mix *= .97 / pk
    out = Path(cfg["out"]); out.parent.mkdir(parents=True, exist_ok=True)
    raw = out.parent / (out.stem + "_raw.wav")
    # float32 WAV -> loudnorm master (24-bit PCM)
    wavfile.write(raw, SR, mix.astype(np.float32))
    for name, bus in (("vo", vo_bus), ("music", music_bus), ("sfx", sfx_bus)):
        peak = max(1e-6, float(np.max(np.abs(bus))))
        wavfile.write(out.parent / (out.stem + f"_{name}_bus.wav"), SR, (np.clip(bus / peak, -1, 1) * 32767).astype(np.int16))
    lncfg = cfg.get("loudnorm", {}); scripts_dir = Path(args.skill_scripts) if args.skill_scripts else Path(__file__).resolve().parents[2] / "scripts"
    cmd = [sys.executable, str(scripts_dir / "loudnorm_master.py"), "--in", str(raw), "--out", str(out),
           "--I", str(lncfg.get("I", -14.5)), "--TP", str(lncfg.get("TP", -1.0)), "--LRA", str(lncfg.get("LRA", 7.0)),
           "--duration", str(cfg["duration"]), "--fade-in", str(lncfg.get("fade_in", .12)), "--fade-out", str(lncfg.get("fade_out", .53))]
    subprocess.run(cmd, check=True)
    print("MIX DONE ->", out)
    print("Check loudness with: ffmpeg -hide_banner -i", out, "-filter_complex ebur128=peak=true -f null -")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RuntimeError as e:
        print("ERROR:", e, file=sys.stderr); raise SystemExit(1)
