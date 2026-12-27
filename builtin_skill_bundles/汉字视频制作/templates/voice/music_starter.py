#!/usr/bin/env python3
"""15-second original guzheng-led cue starter: 古筝为主，箫/笛只作稀疏点缀（无采样、无版权音乐）。

Run from the workspace root W (KFW) and keep the cue inside this character's folder:
  python -B "<S>/templates/voice/music_starter.py" --out "陈/audio/music/music_starter.wav"

默认（v1.6.1 柔化）：F 宫五声，古筝以较轻的力度和老弦般的柔和音色担纲旋律/轮指/滑音/泛音，
箫、笛只作少量气声对话；不用鼓点、钟琴、沙锤或噪声 riser 抢戏。默认是给人声让路的低音量铺底。
The 15 s cue is a finished-sounding phrase; extend the motifs with your own score.
Played under narration it is still just the raw cue: normalize to low RMS (~.034) and duck -6~-8 dB in the mix.
"""
from __future__ import annotations

import sys as _sys
for _stream in (_sys.stdout, _sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

import argparse, sys
from pathlib import Path
import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt
from scipy.io import wavfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from synth_instruments import SR, mtof, guzheng, xiao, dizi


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True, help="output WAV path (put it under <汉字>/audio/music/)")
    ap.add_argument("--duration", type=float, default=15.0, help="length of this cue in seconds (default 15)")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    if args.duration < 6 or args.duration > 120:
        raise SystemExit("--duration must be between 6 and 120 seconds for this starter")
    rng = np.random.default_rng(args.seed)
    n_total = int(args.duration * SR)
    music = np.zeros((n_total, 2)); send = np.zeros((n_total, 2))

    def add(buf, t, mono, gain=1.0, pan=0.0):
        i = int(round(t * SR))
        if i >= n_total or i < 0: return
        n = min(len(mono), n_total - i)
        if n <= 0: return
        a = (pan + 1) * np.pi / 4
        buf[i:i + n, 0] += mono[:n] * gain * np.cos(a) * 1.12
        buf[i:i + n, 1] += mono[:n] * gain * np.sin(a) * 1.12

    def gz(t, midi, gain=.2, dur=3.2, pan=0.0, glide=0.0, vib=4.5, harm=False, bright=.56, seed=0, send_g=.44):
        # Guzheng is the lead voice: each pluck keeps its own pitch curve, slide and vibrato.
        gain *= .68
        s = guzheng(mtof(midi), dur, bright=min(.46, bright), seed=args.seed * 1000 + seed, glide=glide,
                    vibrato_cents=0 if harm else vib, harmonic=harm)
        add(music, t, s, gain, pan); add(send, t, s, gain * send_g, 0)

    def x(t, midi, gain=.055, dur=2.8, pan=.2, seed=0, bright=.26, vib=7):
        s = xiao(mtof(midi), dur, bright=bright, vibrato_cents=vib, seed=args.seed * 2000 + seed)
        add(music, t, s, gain, pan); add(send, t, s, gain * .75, 0)

    def d(t, midi, gain=.050, dur=1.6, pan=-.2, seed=0, bright=.30):
        s = dizi(mtof(midi), dur, bright=bright, seed=args.seed * 3000 + seed)
        add(music, t, s, gain, pan); add(send, t, s, gain * .8, 0)

    # F 宫五声（F G A C D）：F2=41 F3=53 G3=55 A3=57 C4=60 D4=62 F4=65 G4=67 A4=69 C5=72 D5=74 F5=77 G5=79 A5=81 C6=84 D6=86
    # rolled arpeggios (just slightly behind the beat - human, unhurried)
    chords = [
        (0.00, [(41, -.22), (48, .00), (53, .20), (60, -.08), (65, .10)]),
        (3.00, [(50, -.16), (57, .08), (62, .22), (69, -.12)]),
        (6.00, [(48, -.18), (55, .06), (60, .20), (67, -.06)]),
        (9.00, [(41, -.2), (48, .0), (53, .16), (60, -.1), (69, .18)]),
        (12.00, [(50, -.12), (57, .06), (62, .18), (65, -.08)]),
    ]
    for bt, notes in chords:
        for k, (m, pan) in enumerate(notes):
            gz(bt + k * .105, m, gain=.15 if k < 2 else .115, dur=3.6, pan=pan, vib=3.2, bright=.48,
               seed=100 + int(bt * 10) + k)

    # Main guzheng melody — clear pentatonic contour, descending answers, 滑音/吟揉 and phrase-ending 泛音.
    melody = [
        # t, midi, gain, dur, pan, glide, vib, harmonic
        (0.74, 72, .245, 3.8, -.12, 0, 5.0, False), (1.32, 74, .235, 3.2, .14, 2.0, 4.8, False),
        (1.82, 72, .195, 3.0, -.04, 0, 4.5, False), (2.22, 69, .190, 3.0, -.16, 0, 4.3, False),
        (2.61, 67, .160, 2.8, .08, 0, 3.8, False),
        (3.12, 69, .205, 3.2, .06, 0, 4.4, False), (3.52, 72, .210, 3.2, -.10, 1.5, 4.6, False),
        (4.00, 74, .235, 3.4, .15, 0, 5.0, False), (4.45, 72, .190, 3.0, -.04, 0, 4.3, False),
        (4.90, 69, .185, 3.0, -.16, 0, 4.1, False), (5.28, 67, .165, 2.8, .08, 0, 3.8, False),
        (5.63, 69, .180, 2.9, .03, 1.2, 4.2, False),
        (6.12, 77, .225, 3.6, .16, -1.8, 5.2, False), (6.72, 74, .205, 3.3, .04, 0, 4.5, False),
        (7.20, 72, .195, 3.1, -.06, 0, 4.4, False), (7.62, 69, .190, 3.0, -.15, 0, 4.2, False),
        (8.00, 72, .190, 3.0, .02, 0, 4.2, False), (8.40, 74, .205, 3.2, .12, 0, 4.4, False),
        (8.79, 72, .180, 3.0, -.04, 0, 4.1, False),
        (9.16, 77, .215, 3.5, .15, 0, 4.8, False), (9.52, 74, .185, 3.1, .04, 0, 4.2, False),
        (9.92, 72, .175, 3.0, -.06, 0, 4.1, False), (10.28, 69, .185, 3.1, -.14, 0, 4.2, False),
        (10.68, 67, .155, 2.8, .08, 0, 3.9, False), (11.04, 69, .180, 3.0, .03, 1.4, 4.2, False),
        (11.42, 72, .185, 3.1, -.05, 0, 4.3, False), (11.78, 74, .175, 3.2, .12, 0, 4.4, False),
        (12.06, 65, .190, 4.0, -.10, 0, 4.5, False), (12.48, 72, .182, 3.4, .08, 0, 4.4, False),
        (12.86, 69, .172, 3.4, -.04, 0, 4.2, False), (13.24, 67, .155, 3.3, .10, 0, 3.9, False),
        (13.62, 65, .190, min(4.8, max(1.8, args.duration - 13.62)), .0, 0, 4.5, False),
        (14.15, 84, .100, min(3.2, max(1.2, args.duration - 14.15)), .18, 0, 0, True),
        (14.43, 86, .085, min(2.4, max(1.0, args.duration - 14.43)), -.15, 0, 0, True),
    ]
    # Guzheng sweep (刮奏) leading into the 6 s and 12 s downbeats: airy, no percussion.
    for k, m in enumerate([65, 67, 69, 72, 74, 77]):
        gz(5.70 + k * .048, m, .058 + k * .004, dur=1.9, pan=-.28 + .11 * k, bright=.54, seed=500 + k)
    for k, m in enumerate([81, 79, 77, 74, 72, 69]):
        gz(11.74 + k * .047, m, .052 + k * .003, dur=1.9, pan=.28 - .11 * k, bright=.52, seed=540 + k)

    # 箫: low, soft counter-line in the spaces; 笛: two restrained high brush-strokes only.
    if args.duration > 7.2:
        x(4.08, 62, .060, 2.9, -.24, seed=1, bright=.24, vib=7.0)
        x(7.58, 65, .055, 3.0, .25, seed=2, bright=.25, vib=6.6)
        x(12.90, 65, .050, min(2.4, max(1.0, args.duration - 12.9)), -.22, seed=3, bright=.22, vib=6.4)
        d(10.02, 79, .046, 1.55, .24, seed=4, bright=.30)
        d(10.58, 81, .040, 1.5, .18, seed=5, bright=.29)
        d(13.00, 84, .036, 1.25, .26, seed=6, bright=.27)

    # Hall bloom: warm, modest, no digital echo. Keep consonant tail and gentle fades.
    ln = int(1.9 * SR); tt = np.arange(ln) / SR
    irL = rng.standard_normal(ln) * np.exp(-tt * 3.9); irR = rng.standard_normal(ln) * np.exp(-tt * 3.9)
    k = np.array([.12, .24, .28, .24, .12])
    irL = np.convolve(irL, k, "same"); irR = np.convolve(irR, k, "same")
    irL /= np.sqrt(np.sum(irL ** 2)); irR /= np.sqrt(np.sum(irR ** 2))
    wet = np.column_stack([fftconvolve(send[:, 0], irL, "full")[:n_total], fftconvolve(send[:, 1], irR, "full")[:n_total]])
    music += wet * .52
    hp = butter(2, 70, btype="high", fs=SR, output="sos"); lp = butter(2, 6000, btype="low", fs=SR, output="sos")
    music = np.column_stack([sosfilt(lp, sosfilt(hp, music[:, 0])), sosfilt(lp, sosfilt(hp, music[:, 1]))])
    fi = min(int(.35 * SR), n_total // 4); fo = min(int(1.1 * SR), n_total // 3)
    music[:fi] *= np.linspace(0, 1, fi)[:, None] ** 1.2
    music[-fo:] *= (np.linspace(1, 0, fo) ** 1.5)[:, None]
    music -= music.mean(axis=0, keepdims=True)
    peak = float(np.max(np.abs(music)))
    music = music / max(1e-8, peak) * .82
    out = Path(args.out); out.parent.mkdir(parents=True, exist_ok=True)
    wavfile.write(out, SR, np.clip(music * 32767, -32768, 32767).astype(np.int16))
    rms = float(np.sqrt(np.mean(music ** 2)))
    print("wrote", out, "sec", len(music) / SR, "peak", round(float(np.max(np.abs(music))), 3), "rms", round(rms, 4))
    print("voices: guzheng lead (plucks/sweeps/harmonics), xiao 3 accents, dizi 3 accents; no drums/bells/noise risers")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
