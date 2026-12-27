"""Reusable original-synthesis instrument library for Hanzi Video Production (from project v6).

All sounds are synthesized with numpy/scipy; no external samples or copyrighted music.
Functions use global SR=48000; buffer helpers add()/add_st() clip at N (180s). For longer scores,
change N/DUR or write into your own buffer (see templates/voice/music_starter.py).
Main instruments: pluck, glock, bass, sub_boom, kick, shaker, clap, woodblock, rim, noise_whoosh, pad_chord.
"""


import sys as _sys
for _stream in (_sys.stdout, _sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt
from scipy.io import wavfile
from pathlib import Path
import wave

SR = 48000
DUR = 180.0
N = int(SR * DUR)
BEAT = 0.625
BAR = BEAT * 4
rng = np.random.default_rng(20261220)
ROOT = Path(__file__).resolve().parent

# MIDI helpers
def mtof(m):
    return 440.0 * 2 ** ((m - 69) / 12)
F2, G2, A2, Bb2, C3, D3, E3, F3, G3, A3, Bb3, C4, D4, E4, F4, G4, A4, Bb4, C5, D5, E5, F5, G5, A5, C6, D6, F6 = [41,43,45,46,48,50,52,53,55,57,58,60,62,64,65,67,69,70,72,74,76,77,79,81,84,86,89]
ROOTS = [F2, D3 - 12, Bb2 - 12, C3 - 12]  # F, D, Bb, C bass roots
CHORDS = [
    [F3, A3, C4, D4, G4],          # F6/9
    [D3, F3, A3, C4, G4],          # Dm7(add11)
    [Bb2 + 12, D3 + 12, F3, G3, C4],  # Bb6/9 -- keep in comfortable register
    [C3 + 12, D3 + 12, G3, A3, C4],   # C6/9sus
]
# Normalize chord register (first two chords as written, Bb/C raised an octave)
CHORDS[3] = [C4, D4, G4, A4, C5]

def stereo_pan(mono, pan):
    pan = float(np.clip(pan, -1, 1))
    a = (pan + 1) * np.pi / 4
    return np.column_stack([mono * np.cos(a), mono * np.sin(a)])

def add(buf, t, mono, gain=1.0, pan=0.0):
    i = int(round(t * SR))
    if i >= N: return
    if i < 0:
        mono = mono[-i:]; i = 0
    n = min(len(mono), N - i)
    if n <= 0: return
    buf[i:i+n] += stereo_pan(mono[:n], pan) * gain

def add_st(buf, t, sig2, gain=1.0):
    i = int(round(t * SR))
    if i >= N: return
    n = min(len(sig2), N - i)
    if n > 0: buf[i:i+n] += sig2[:n] * gain

def fade(sig, a=0.004, r=0.025):
    sig = sig.copy(); na = int(a * SR); nr = int(r * SR)
    if na > 1 and len(sig) > na: sig[:na] *= np.linspace(0, 1, na) ** 0.7
    if nr > 1 and len(sig) > nr: sig[-nr:] *= np.linspace(1, 0, nr) ** 1.2
    return sig

def pluck(freq, dur=1.3, bright=0.55, vib=0.002, seed=None):
    n = int(dur * SR); t = np.arange(n) / SR
    r = np.random.default_rng(seed if seed is not None else int(freq * 100 + dur * 1000) % (2**32))
    # gentle pitch scoop at attack, then optional slow vibrato
    scoop = 1 + 0.004 * np.exp(-t * 32)
    vibr = 1 + vib * np.sin(2 * np.pi * 5.2 * t + r.random() * 1.5) * np.clip((t - 0.22) / 0.3, 0, 1)
    phase = 2 * np.pi * freq * np.cumsum(scoop * vibr) / SR
    sig = np.zeros(n)
    parts = [(1.0, 2.9, 1.00), (2.0, 4.6, 0.32 * bright + 0.08), (3.0, 6.4, 0.16 * bright + 0.03),
             (4.01, 8.0, 0.08 * bright + 0.015), (5.03, 10.5, 0.045 * bright), (6.08, 13.0, 0.022 * bright)]
    for mult, dec, amp in parts:
        sig += amp * np.sin(phase * mult + r.random() * 0.3) * np.exp(-t * dec)
    # tiny wooden pick transient
    pick = r.standard_normal(n) * np.exp(-t * 210) * 0.08
    pick[1:] -= 0.85 * pick[:-1]
    sig += pick * (0.5 + bright)
    sig *= (1 - np.exp(-t * 420))
    return fade(sig, 0.002, min(0.12, dur * 0.25))


def guzheng(freq, dur=2.8, bright=0.48, seed=None, glide=0.0, glide_time=0.16,
            vibrato_cents=4.5, vib_rate=5.4, vib_delay=0.22, damping=1.0,
            harmonic=False):
    """Solo guzheng-like plucked string: modal partials, pick noise, 按音滑音 and 吟揉 vibrato.

    glide is in semitones: glide=2 starts two semitones below the target (上滑音);
    glide=-1.5 starts above it (下滑音). harmonic=True gives the soft 泛音 touch used
    for phrase endings. Fully synthesised (numpy/scipy); no recordings or samples.
    """
    n = int(dur * SR); t = np.arange(n) / SR
    rng = np.random.default_rng(seed if seed is not None else int(freq * 100 + dur * 1000 + 7) % (2 ** 32))
    pitch = np.ones(n)
    if glide:
        g = np.clip(t / max(0.04, glide_time), 0, 1)
        g = g * g * (3 - 2 * g)
        pitch *= 2 ** (-float(glide) * (1 - g) / 12)
    if vibrato_cents and not harmonic:
        ramp = np.clip((t - vib_delay) / 0.35, 0, 1)
        ramp = ramp * ramp * (3 - 2 * ramp)
        pitch *= 1 + (vibrato_cents / 1200.0) * ramp * np.sin(2 * np.pi * vib_rate * t + rng.random() * 6.28)
    phase = 2 * np.pi * freq * np.cumsum(pitch) / SR
    sig = np.zeros(n)
    if harmonic:
        sig += np.exp(-t * 0.72 * damping) * np.sin(phase)
        sig += 0.12 * np.exp(-t * 1.7 * damping) * np.sin(2.002 * phase + 0.5)
        sig += 0.035 * np.sin(3.01 * phase + 0.2) * np.exp(-t * 3.1 * damping)
    else:
        p = 0.125 + 0.025 * rng.random()  # pluck point near the bridge: comb-like brightness
        max_k = min(20, int(0.44 * SR / max(freq, 1)))
        tilt = 0.56 + 0.58 * bright
        for k in range(1, max_k + 1):
            inh = k * np.sqrt(1 + 0.00016 * k * k)
            if freq * inh >= 0.45 * SR:
                break
            comb = max(0.14, abs(np.sin(np.pi * k * p)))
            amp = comb / (k ** tilt) * np.exp(-(k - 1) * (1 - bright) * 0.105)
            decay = damping * (1.05 + 0.36 * (k - 1) ** 1.15) * (0.85 + freq / 800.0)
            sig += amp * np.exp(-t * decay) * np.sin(phase * inh + rng.random() * 0.25)
        # short wooden/nail pick transient, softly band-limited to avoid digital fizz
        pick_sos = butter(2, [1400, 6200], btype="bandpass", fs=SR, output="sos")
        pick = sosfilt(pick_sos, rng.standard_normal(n) * np.exp(-t * 190) * (1 - np.exp(-t * 1400)))
        # v1.6.1 softness: quieter nail/pick transient so plucks don't sit in front of narration
        sig += pick * (0.040 + 0.050 * bright)
    sig *= (1 - np.exp(-t * 520))
    sig = fade(sig, 0.002, min(0.26, dur * 0.25))
    return sig * (0.8 / max(1e-9, float(np.max(np.abs(sig)))))


def bamboo_flute(freq, dur=2.6, kind="xiao", bright=0.26, vibrato_cents=7.0, seed=None, breath=0.24):
    """Breathy bamboo-flute colour for sparse counter-lines: xiao (箫, dark) or dizi (笛, clearer).

    No samples: a wrapped harmonic tone, delayed vibrato, soft breath noise and slow swell.
    Keep accents sparse and well below the guzheng lead.
    """
    n = int(dur * SR); t = np.arange(n) / SR
    rng = np.random.default_rng(seed if seed is not None else int(freq * 37 + dur * 10 + 3) % (2 ** 32))
    if kind == "dizi":
        amps = [1.0, 0.34 + 0.2 * bright, 0.16 + 0.12 * bright, 0.075 + 0.05 * bright, 0.03, 0.012]
        rate = 5.8
    else:
        amps = [1.0, 0.22 + 0.10 * bright, 0.085, 0.032, 0.011]
        rate = 4.9
    ramp = np.clip((t - min(0.30, dur * .25)) / min(0.6, dur * .4), 0, 1)
    ramp = ramp * ramp * (3 - 2 * ramp)
    drift = 0.0007 * np.sin(2 * np.pi * 0.37 * t + rng.random() * 6.28)
    pitch = 1 + drift + (vibrato_cents / 1200.0) * (0.25 + 0.75 * ramp) * np.sin(2 * np.pi * rate * t + rng.random() * 6.28)
    phase = 2 * np.pi * freq * np.cumsum(pitch) / SR
    sig = np.zeros(n)
    for k, amp in enumerate(amps, 1):
        if freq * k < 0.43 * SR:
            sig += amp * np.sin(k * phase + rng.random() * 0.2)
    attack = min(0.22, dur * 0.28); release = min(0.38, dur * 0.35)
    env = np.sin(np.clip(t / max(attack, 1e-3), 0, 1) * np.pi / 2) ** 1.25
    env *= 0.88 + 0.12 * np.sin(np.clip((t - attack) / max(dur - attack, .1), 0, 1) * np.pi)
    env[-max(1, int(release * SR)):] *= np.linspace(1, 0, max(1, int(release * SR))) ** 1.5
    noise = sosfilt(butter(2, [650, 4300], btype="bandpass", fs=SR, output="sos"), rng.standard_normal(n))
    sig = sig * env + noise * env * breath * (0.5 + 0.5 * (1 - np.exp(-t * 3.5)))
    sig = fade(sig, 0.004, min(0.2, dur * .2))
    return sig * (0.62 / max(1e-9, float(np.max(np.abs(sig)))))


def xiao(freq, dur=2.6, bright=0.26, vibrato_cents=7.0, seed=None, breath=0.24):
    return bamboo_flute(freq, dur, kind="xiao", bright=bright, vibrato_cents=vibrato_cents, seed=seed, breath=breath)


def dizi(freq, dur=2.0, bright=0.30, vibrato_cents=8.0, seed=None, breath=0.18):
    return bamboo_flute(freq, dur, kind="dizi", bright=bright, vibrato_cents=vibrato_cents, seed=seed, breath=breath)

def glock(freq, dur=1.2):
    n = int(dur * SR); t = np.arange(n) / SR
    sig = np.sin(2*np.pi*freq*t) * np.exp(-t*5.2)
    sig += 0.26*np.sin(2*np.pi*freq*2.76*t) * np.exp(-t*9)
    sig += 0.14*np.sin(2*np.pi*freq*5.4*t) * np.exp(-t*14)
    sig *= (1 - np.exp(-t*900))
    return fade(sig, 0.002, 0.08)

def bass(freq, dur=0.9, drive=0.12):
    n = int(dur * SR); t = np.arange(n) / SR
    sig = np.sin(2*np.pi*freq*t) + 0.28*np.sin(2*np.pi*freq*2*t) + 0.10*np.sin(2*np.pi*freq*3*t)
    sig += drive * np.tanh(2.2 * sig) * 0.4
    env = (1 - np.exp(-t * 90)) * np.exp(-t * 1.8)
    sig *= env
    return fade(sig, 0.004, 0.08)

def sub_boom(freq=38, dur=2.0, amp=1.0):
    n = int(dur * SR); t = np.arange(n) / SR
    f = mtof(freq)
    sig = np.sin(2*np.pi*f*t + 0.3*np.sin(2*np.pi*0.7*t)) * np.exp(-t*1.5)
    sig += 0.25*np.sin(2*np.pi*f*2*t) * np.exp(-t*3.0)
    sig *= (1 - np.exp(-t*45))
    return fade(sig * amp, 0.006, min(0.5, dur*0.3))

def kick(strength=1.0):
    dur=0.65; n=int(dur*SR); t=np.arange(n)/SR
    # pitch drop 125 -> 46 Hz
    phase = 2*np.pi*(46*t + (125-46)*(1-np.exp(-t*28))/28)
    env = (1-np.exp(-t*900))*np.exp(-t*11.5)
    sig = np.sin(phase)*env
    click = rng.standard_normal(n)*np.exp(-t*380)*0.2
    click[1:] -= 0.9*click[:-1]
    return fade((sig + click)*strength, 0.001, 0.06)

def shaker(accent=1.0, dur=0.13):
    n=int(dur*SR); t=np.arange(n)/SR
    x=rng.standard_normal(n)
    # brighten with first difference twice
    x[1:] -= 0.85*x[:-1]
    x[1:] -= 0.55*np.roll(x,1)[1:]
    env=(1-np.exp(-t*800))*np.exp(-t*46)
    return fade(x*env*accent*0.5, 0.001, 0.015)

def clap(soft=False):
    dur=.30; n=int(dur*SR); t=np.arange(n)/SR
    x=rng.standard_normal(n)
    # band-ish noise: mild smoothing
    for _ in range(1 if soft else 2):
        x = np.convolve(x, [0.25,0.5,0.25], mode='same')
    x[1:] -= 0.8*x[:-1]
    env=np.zeros(n)
    times = [0,.011,.023,.038] if not soft else [0,.018,.040]
    for k,tt in enumerate(times):
        j=int(tt*SR); e=np.exp(-t[:n-j]* (55 if k<len(times)-1 else 25))* (0.55 if k<len(times)-1 else 0.85)
        env[j:]+=e[:n-j]
    return fade(x*env*(.42 if soft else .55), 0.001, 0.03)

def woodblock(freq=620, gain=1.0):
    dur=.16; n=int(dur*SR); t=np.arange(n)/SR
    sig=np.sin(2*np.pi*freq*t+0.2)*np.exp(-t*68)
    sig+=.45*np.sin(2*np.pi*freq*1.56*t)*np.exp(-t*96)
    sig+=.16*np.sin(2*np.pi*freq*2.3*t)*np.exp(-t*140)
    sig*=1-np.exp(-t*1000)
    return fade(sig*gain,0.0008,.02)

def rim():
    dur=.09; n=int(dur*SR); t=np.arange(n)/SR
    sig=np.sin(2*np.pi*1480*t)*np.exp(-t*120)+.4*np.sin(2*np.pi*2180*t)*np.exp(-t*170)
    sig+=rng.standard_normal(n)*np.exp(-t*900)*.3
    return fade(sig,0.0005,.014)

def noise_whoosh(dur=1.2, rise=True, seed=1):
    n=int(dur*SR); t=np.arange(n)/SR
    r=np.random.default_rng(seed)
    x=r.standard_normal(n)
    # smooth for a softer airy noise
    for _ in range(2): x=np.convolve(x,[.25,.5,.25],mode='same')
    env = (t/dur)**2 if rise else (1-t/dur)**2
    return fade(x*env*0.5, .02, .08)

def pad_chord(notes, dur, detune=0.0035, bright=0.4, seed=3):
    n=int(dur*SR); t=np.arange(n)/SR
    r=np.random.default_rng(seed)
    L=np.zeros(n); R=np.zeros(n)
    for k,m in enumerate(notes):
        f=mtof(m)
        for side,arr in [(-1,L),(1,R)]:
            for j,d in enumerate([-detune, detune*0.31]):
                ff=f*(1 + (d+side*0.0009)*(1 if j==0 else 1.3))
                ph=2*np.pi*ff*t + r.random()*6.28
                arr += (np.sin(ph) + bright*0.32*np.sin(2*ph+0.5) + 0.12*np.sin(3*ph+1.1)) / (k*0.25+1)
                arr += 0.11*np.sin(2*np.pi*(ff*0.5)*t + r.random()*3.0)
    env = np.ones(n)
    a=int(min(0.9, dur*.32)*SR); rel=int(min(1.0, dur*.35)*SR)
    env[:a] = np.sin(np.linspace(0,np.pi/2,a))**2
    env[-rel:] *= np.linspace(1,0,rel)**1.6
    lfo=1+0.05*np.sin(2*np.pi*0.17*t+0.6)
    L*=env*lfo/len(notes); R*=env*lfo[::-1]/len(notes)
    fade_amt=0.004
    return np.column_stack([L,R])

def chord_at(bar, sec):
    if sec in ("hook", "clue3"):
        return 38, [D3 - 12, D3, A3, D4, F4, A4]
    idx = bar % 4
    return ROOTS[idx], CHORDS[idx]
