#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_tone.py — F0 声调对照（多音字读音复核，v1.16.0）

对 TTS 音频做基频（F0）轮廓测量，判断音节窗口内的声调走向（升 / 降 / 降升 / 平），
用于「改写前 vs 改写后」的客观对照：阳平（2 声）应上升、去声（4 声）应下降。
ASR 会把同音异调归一同一个字，不能单独证明多音字读对；F0 走向是可直接复算的客观证据。

用法：
  python -B check_tone.py h08.wav --t0 2.0 --t1 2.2
  python -B check_tone.py h08.wav --t0 2.0 --t1 2.2 --expect rising
  python -B check_tone.py --compare old.wav new.wav --t0 2.0 --t1 2.2
  python -B check_tone.py a.wav b.wav --t0 2.0 --t1 2.2 --json logs/tone.json

退出码：0 正常（或 --expect 匹配）；1 --expect 不匹配；2 用法/文件错误。
依赖：numpy（TTS 管线已装）。
"""
from __future__ import annotations

import argparse
import json
import sys
import wave
from pathlib import Path

import numpy as np

EXPECT_ALIASES = {
    "1": "flat", "阴平": "flat", "flat": "flat", "level": "flat",
    "2": "rising", "阳平": "rising", "rising": "rising",
    "3": "dip", "上声": "dip", "dip": "dip",
    "4": "falling", "去声": "falling", "falling": "falling",
}


def load_wav(path: str) -> tuple[np.ndarray, int]:
    with wave.open(path, "rb") as w:
        sr, n, ch = w.getframerate(), w.getnframes(), w.getnchannels()
        raw = w.readframes(n)
    x = np.frombuffer(raw, dtype="<i2").astype(np.float64) / 32768.0
    if ch > 1:
        x = x.reshape(-1, ch).mean(axis=1)
    return x, sr


def resample(x: np.ndarray, sr: int, target: int = 16000) -> np.ndarray:
    if sr == target:
        return x
    n = int(round(len(x) * target / sr))
    t_old = np.linspace(0, 1, len(x), endpoint=False)
    t_new = np.linspace(0, 1, n, endpoint=False)
    return np.interp(t_new, t_old, x)


def f0_track(x: np.ndarray, sr: int = 16000, hop: float = 0.02, win: float = 0.045,
             fmin: float = 70, fmax: float = 420) -> list[tuple[float, float]]:
    """Autocorrelation F0 track -> [(t_sec, f0_hz or 0.0)]."""
    n = int(win * sr)
    h = int(hop * sr)
    out: list[tuple[float, float]] = []
    for i in range(0, max(0, len(x) - n), h):
        fr = x[i:i + n] - x[i:i + n].mean()
        t = (i + n / 2) / sr
        if float(np.sqrt(np.mean(fr ** 2))) < 0.012:
            out.append((t, 0.0))
            continue
        ac = np.correlate(fr, fr, mode="full")[n - 1:]
        if ac[0] <= 0:
            out.append((t, 0.0))
            continue
        ac = ac / ac[0]
        lo, hi = int(sr / fmax), min(int(sr / fmin), n - 1)
        seg = ac[lo:hi]
        k = int(np.argmax(seg))
        out.append((t, sr / (lo + k) if float(seg[k]) > 0.42 else 0.0))
    return out


def summarize(track: list[tuple[float, float]], t0: float, t1: float) -> dict:
    """Classify the tone shape of voiced F0 inside [t0, t1]."""
    vals = [f for t, f in track if t0 <= t <= t1 and f > 0]
    res: dict = {"t0": t0, "t1": t1, "voiced_frames": len(vals)}
    if len(vals) < 4:
        res.update({"shape": "unvoiced", "start_hz": None, "end_hz": None, "delta_pct": None})
        return res
    a = max(1, len(vals) // 4)
    start = float(np.median(vals[:a]))
    end = float(np.median(vals[-a:]))
    mid = float(np.min(vals[a:-a])) if len(vals) > 2 * a else float(np.min(vals))
    delta = (end - start) / start * 100.0
    if delta >= 6:
        shape = "rising"
    elif delta <= -6:
        shape = "falling"
    elif mid < min(start, end) * 0.93:
        # 先降后升：语流中阳平常低起后升；上声则是降后回升不到起点
        shape = "dip-rise" if end >= start * 0.97 else "dip-fall"
    else:
        shape = "flat"
    res.update({"shape": shape, "start_hz": round(start, 1), "end_hz": round(end, 1),
                "mid_hz": round(mid, 1), "delta_pct": round(delta, 1)})
    return res


# --expect 接受集合：阳平(2) 在语流中可呈 rising 或 dip-rise；上声(3) 可呈 dip-fall 或 dip-rise
EXPECT_ACCEPT = {
    "rising": {"rising", "dip-rise"},
    "dip": {"dip-fall", "dip-rise"},
    "falling": {"falling"},
    "flat": {"flat"},
}


def show(path: str, track: list[tuple[float, float]], t0: float, t1: float) -> None:
    line = []
    for t, f in track:
        if t0 <= t <= t1:
            line.append(f"{t:.2f}:{f:.0f}" if f > 0 else f"{t:.2f}:--")
    for i in range(0, len(line), 10):
        print("  " + " ".join(line[i:i + 10]))


def main() -> int:
    ap = argparse.ArgumentParser(description="F0 声调对照（多音字读音复核）：升=阳平 / 降=去声 / 降升=上声 / 平=阴平")
    ap.add_argument("wavs", nargs="*", help="待测 wav（16-bit PCM）")
    ap.add_argument("--compare", nargs=2, metavar=("OLD", "NEW"), help="对比改写前/改写后两段音频")
    ap.add_argument("--t0", type=float, default=0.0, help="窗口起点（秒）")
    ap.add_argument("--t1", type=float, default=99.0, help="窗口终点（秒）")
    ap.add_argument("--expect", default=None, help="期望声调：rising/falling/dip/flat 或 1/2/3/4")
    ap.add_argument("--json", default=None, help="把结果写到 JSON")
    args = ap.parse_args()

    files = list(args.wavs)
    if args.compare:
        files = list(args.compare)
    if not files:
        ap.error("give at least one wav, or --compare OLD NEW")

    out = []
    rc = 0
    for p in files:
        if not Path(p).exists():
            print(f"ERROR: wav not found: {p}", file=sys.stderr)
            return 2
        x, sr = load_wav(p)
        x = resample(x, sr)
        track = f0_track(x)
        s = summarize(track, args.t0, args.t1)
        s["file"] = p
        out.append(s)
        print(f"== {p}  ({len(x) / 16000:.2f}s)")
        show(p, track, args.t0, args.t1)
        print(f"   -> shape={s['shape']}  start={s['start_hz']} Hz  end={s['end_hz']} Hz  "
              f"delta={s['delta_pct']}%  voiced={s['voiced_frames']}")
        if args.expect:
            want = EXPECT_ALIASES.get(str(args.expect).strip().lower(), str(args.expect).strip().lower())
            ok = s["shape"] in EXPECT_ACCEPT.get(want, {want})
            print(f"   expect={want} -> {'PASS' if ok else 'FAIL'}")
            if not ok:
                rc = 1
    if args.compare:
        a, b = out[0], out[1]
        same = a["shape"] == b["shape"]
        print(f"\nCOMPARE: old={a['shape']} ({a['start_hz']}->{a['end_hz']} Hz)  "
              f"new={b['shape']} ({b['start_hz']}->{b['end_hz']} Hz)  -> {'SAME' if same else 'DIFFERENT'}")
    if args.json:
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json).write_text(json.dumps({"window": [args.t0, args.t1], "results": out},
                                              ensure_ascii=False, indent=1), encoding="utf-8")
    return rc


if __name__ == "__main__":
    sys.exit(main())
