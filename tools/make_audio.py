"""Generates every sound effect and music loop for Aqua Rivals 3D.

All audio is synthesised from scratch (sine/triangle oscillators, envelopes and
filtered noise), so the game contains no third-party audio and no licensing
issues.  Music loops are written with wrap-around note placement so they repeat
seamlessly.

Usage:  python tools/make_audio.py
Output: assets/sounds/*.wav
"""

import math
import os
import wave

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "sounds")
SR = 44100          # sound effects
MUSIC_SR = 22050    # music (smaller files, plenty for pads/plucks)


# ---------------------------------------------------------------- helpers
def write_wav(name, data, sr=SR):
    os.makedirs(OUT, exist_ok=True)
    data = np.clip(data, -1.0, 1.0)
    pcm = (data * 32767).astype(np.int16)
    path = os.path.join(OUT, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())
    print("wrote", os.path.relpath(path, ROOT), f"{len(pcm) / sr:.2f}s")


def t(n, sr):
    return np.arange(n, dtype=np.float32) / sr


def env(n, attack=0.01, decay=0.15, sustain=0.4, release=0.1, sr=SR):
    a = max(1, int(attack * sr))
    d = max(1, int(decay * sr))
    r = max(1, int(release * sr))
    s = max(0, n - a - d - r)
    return np.concatenate(
        [
            np.linspace(0, 1, a, dtype=np.float32),
            np.linspace(1, sustain, d, dtype=np.float32),
            np.full(s, sustain, dtype=np.float32),
            np.linspace(sustain, 0, r, dtype=np.float32),
        ]
    )[:n]


def tone(freq, n, sr=SR, kind="sine", detune=0.0):
    tt = t(n, sr)
    ph = 2 * math.pi * freq * tt
    if kind == "sine":
        return np.sin(ph)
    if kind == "tri":
        return 2 / math.pi * np.arcsin(np.sin(ph))
    if kind == "soft_saw":
        return (np.sin(ph) * 0.6 + np.sin(2 * ph) * 0.25 + np.sin(3 * ph) * 0.12).astype(np.float32)
    if kind == "detuned":
        return (np.sin(ph) + np.sin(ph * (1 + detune)) + np.sin(ph * (1 - detune))) / 3
    return np.sin(ph)


def sweep(f0, f1, n, sr=SR):
    f = np.linspace(f0, f1, n, dtype=np.float32)
    phase = np.cumsum(2 * math.pi * f / sr)
    return np.sin(phase)


def noise(n, seed=0, smooth=8):
    rng = np.random.default_rng(seed)
    x = rng.normal(0, 1, n).astype(np.float32)
    if smooth > 1:
        k = np.ones(smooth, dtype=np.float32) / smooth
        x = np.convolve(x, k, mode="same")
    return x


def echo(x, delay=0.16, decay=0.32, repeats=3):
    d = int(delay * SR)
    out = x.copy()
    for i in range(1, repeats + 1):
        g = decay ** i
        pad = np.zeros_like(x)
        if d * i < len(x):
            pad[d * i:] = x[: len(x) - d * i] * g
        out += pad
    return out


def place(track, sound, at, sr, gain=1.0, wrap=True):
    """Mix `sound` into `track` at time `at` seconds, optionally wrapping."""
    start = int(at * sr)
    n = len(track)
    idx = (np.arange(len(sound)) + start) % n if wrap else np.arange(len(sound)) + start
    if wrap:
        np.add.at(track, idx, sound * gain)
    else:
        m = idx < n
        track[idx[m]] += sound[m] * gain


# ---------------------------------------------------------------- effects
def sfx_click():
    n = int(0.09 * SR)
    x = tone(760, n) * np.exp(-np.linspace(0, 26, n)) * 0.5
    x += noise(n, 1, 6) * np.exp(-np.linspace(0, 60, n)) * 0.25
    return x


def sfx_hover():
    n = int(0.05 * SR)
    return tone(1180, n) * np.exp(-np.linspace(0, 40, n)) * 0.22


def sfx_coin():
    n = int(0.30 * SR)
    a = tone(1318, n) * np.exp(-np.linspace(0, 11, n))
    b = np.zeros(n, dtype=np.float32)
    s = int(0.055 * SR)
    b[s:] = (tone(1760, n - s) * np.exp(-np.linspace(0, 13, n - s)))[: n - s]
    return echo((a * 0.35 + b * 0.3).astype(np.float32), 0.09, 0.30, 2)


def sfx_catch():
    n = int(0.34 * SR)
    x = sweep(420, 1180, n) * np.exp(-np.linspace(0, 7, n))
    x += noise(n, 3, 30) * np.exp(-np.linspace(0, 30, n)) * 0.35
    return echo(x * 0.55, 0.10, 0.25, 2)


def sfx_feed():
    n = int(0.22 * SR)
    x = sweep(300, 120, n) * np.exp(-np.linspace(0, 12, n))
    x += noise(n, 5, 20) * np.exp(-np.linspace(0, 45, n)) * 0.3
    return x * 0.7


def sfx_grow():
    n = int(0.55 * SR)
    out = np.zeros(n, dtype=np.float32)
    for i, f in enumerate([1046, 1318, 1568, 2093]):
        s = int(i * 0.06 * SR)
        m = n - s
        out[s:] += tone(f, m) * np.exp(-np.linspace(0, 8, m)) * 0.14
    out += tone(523, n, kind="tri") * env(n, 0.02, 0.2, 0.1, 0.3) * 0.1
    return echo(out, 0.15, 0.3, 2)


def sfx_complete():
    seq = [(523, 0.0, 0.22), (659, 0.14, 0.22), (784, 0.28, 0.22), (1046, 0.42, 0.55)]
    n = int(1.2 * SR)
    out = np.zeros(n, dtype=np.float32)
    for f, at, dur in seq:
        s = int(at * SR)
        m = int(dur * SR)
        seg = (tone(f, m, kind="soft_saw") * 0.5 + tone(f * 2, m) * 0.2) * env(m, 0.01, dur * 0.5, 0.35, dur * 0.4)
        out[s:s + m] += seg[: max(0, n - s)] * 0.35
    return echo(out, 0.18, 0.3, 3)


def sfx_victory():
    seq = [(392, 0.0, 0.3), (523, 0.16, 0.3), (659, 0.32, 0.3), (784, 0.48, 0.5), (1046, 0.80, 0.9)]
    n = int(2.2 * SR)
    out = np.zeros(n, dtype=np.float32)
    for f, at, dur in seq:
        s = int(at * SR)
        m = int(dur * SR)
        seg = (tone(f, m, kind="soft_saw") * 0.45 + tone(f * 1.5, m) * 0.15) * env(m, 0.01, dur, 0.3, dur)
        out[s:s + m] += seg[: max(0, n - s)] * 0.32
    # shimmering chord tail
    tail = int(0.8 * SR)
    chord = sum(tone(f, tail, kind="tri") for f in (523, 659, 784, 1046)) / 4
    out[-tail:] += chord * env(tail, 0.05, 0.1, 0.5, 0.6) * 0.25
    return echo(out, 0.2, 0.32, 3)


def sfx_error():
    n = int(0.24 * SR)
    x = tone(150, n, kind="soft_saw") * np.exp(-np.linspace(0, 8, n))
    x += tone(158, n) * 0.3 * np.exp(-np.linspace(0, 8, n))
    return x * 0.4


def sfx_bubble():
    n = int(0.16 * SR)
    x = sweep(380, 1000, n) * np.exp(-np.linspace(0, 12, n))
    x += noise(n, 7, 4) * np.exp(-np.linspace(0, 30, n)) * 0.15
    return x * 0.3


def sfx_countdown():
    n = int(0.18 * SR)
    return tone(880, n, kind="tri") * env(n, 0.005, 0.05, 0.2, 0.12) * 0.35


def sfx_unlock():
    n = int(1.1 * SR)
    out = np.zeros(n, dtype=np.float32)
    for i, f in enumerate([659, 880, 1046, 1318, 1568]):
        s = int(i * 0.08 * SR)
        m = n - s
        out[s:] += tone(f, m, kind="tri") * np.exp(-np.linspace(0, 6, m)) * 0.12
    return echo(out, 0.14, 0.35, 3)


def sfx_bubbles_loop():
    """Seamless 4 s bed of rising bubbles, played quietly under the action."""
    sr = SR
    loop = 4.0
    n = int(loop * sr)
    track = water_bed(n, sr, 0.22)
    rng = np.random.default_rng(11)
    for _ in range(26):
        at = rng.uniform(0.0, loop)
        m = int(rng.uniform(0.08, 0.20) * sr)
        f0 = rng.uniform(260, 520)
        bub = sweep(f0, f0 * rng.uniform(1.6, 2.8), m, sr) * np.exp(-np.linspace(0, 16, m))
        # wrap=True keeps the loop point click-free
        place(track, (bub * rng.uniform(0.10, 0.22)).astype(np.float32), at, sr, 1.0)
    # one whole-cycle swell so the start and end amplitudes match exactly
    track *= 0.75 + 0.25 * np.sin(2 * math.pi * t(n, sr) / loop)
    track /= max(1e-6, np.abs(track).max())
    return (track * 0.5).astype(np.float32)


# ---------------------------------------------------------------- music
def pad_chord(freqs, dur, sr, gain=1.0, detune=0.004):
    n = int(dur * sr)
    out = np.zeros(n, dtype=np.float32)
    for f in freqs:
        out += tone(f, n, sr=sr, kind="detuned", detune=detune)
        out += tone(f * 2, n, sr=sr) * 0.12
    out /= max(1, len(freqs))
    return out * env(n, 0.5, 0.4, 0.75, 0.9, sr=sr) * gain


def pluck(freq, dur, sr, gain=1.0):
    n = int(dur * sr)
    tt = t(n, sr)
    body = np.sin(2 * math.pi * freq * tt) + 0.4 * np.sin(4 * math.pi * freq * tt) + 0.18 * np.sin(6 * math.pi * freq * tt)
    return (body * np.exp(-tt * 6.5) * gain).astype(np.float32)


def bass(freq, dur, sr, gain=1.0):
    n = int(dur * sr)
    tt = t(n, sr)
    return (np.sin(2 * math.pi * freq * tt) + 0.25 * np.sin(4 * math.pi * freq * tt)) * env(n, 0.02, 0.15, 0.5, 0.2, sr=sr) * gain


def water_bed(n, sr, gain=1.0):
    x = noise(n, 21, 260) * 0.55 + noise(n, 22, 60) * 0.25
    mod = 0.6 + 0.4 * np.sin(2 * math.pi * 0.07 * t(n, sr))
    return (x * mod * gain).astype(np.float32)


def loopify(track, sr, fade=0.35):
    """Crossfade the tail into the head so the loop point does not click."""
    n = int(fade * sr)
    if n <= 0 or n * 2 >= len(track):
        return track
    head = track[:n].copy()
    tail = track[-n:].copy()
    ramp = np.linspace(0.0, 1.0, n, dtype=np.float32)
    track = track[:-n]
    track[:n] = head * ramp + tail * (1.0 - ramp)
    return track


def note(name):
    """Note name -> frequency, e.g. 'A3', 'C#4', 'Bb2'."""
    names = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5,
             "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11}
    pitch, octave = name[:-1], int(name[-1])
    midi = 12 * (octave + 1) + names[pitch]
    return 440.0 * 2 ** ((midi - 69) / 12)


def music_gameplay():
    """Tank groove: a warm arpeggio over a walking bass, no thumpy kick."""
    sr = MUSIC_SR
    bpm = 96
    spb = 60.0 / bpm
    bar = 4 * spb
    bars = 16
    n = int(bars * bar * sr)
    track = np.zeros(n, dtype=np.float32)
    track += water_bed(n, sr, 0.026)

    chords = [["A2", "C4", "E4"], ["F2", "A3", "C4"], ["C3", "E3", "G3"], ["G2", "B3", "D4"]]
    arps = [
        ["A4", "C5", "E5", "A5", "E5", "C5", "A4", "E4"],
        ["F4", "A4", "C5", "F5", "C5", "A4", "F4", "C4"],
        ["C5", "E5", "G5", "C6", "G5", "E5", "C5", "G4"],
        ["G4", "B4", "D5", "G5", "D5", "B4", "G4", "D4"],
    ]
    leads = [
        ["E5", "D5", "C5", "A4"],
        ["C5", "A4", "F4", "A4"],
        ["G4", "C5", "E5", "G5"],
        ["D5", "B4", "G4", "B4"],
    ]
    for b in range(bars):
        ci = b % 4
        at = b * bar
        place(track, pad_chord([note(x) for x in chords[ci]], bar * 1.05, sr, 0.40,
                               detune=0.0025), at, sr, 0.26)
        place(track, bass(note(chords[ci][0]) / 2, bar * 0.50, sr, 0.40), at, sr, 0.22)
        place(track, bass(note(chords[ci][0]) / 2 * 1.5, bar * 0.42, sr, 0.32),
              at + 2 * spb, sr, 0.15)
        # arpeggio on eighths, accenting the beat
        for k in range(8):
            place(track, pluck(note(arps[ci][k]), 0.50, sr, 0.34),
                  at + k * 0.5 * spb, sr, 0.19 if k % 2 == 0 else 0.15)
        # a short lead phrase every second bar
        if b % 2 == 0:
            for k, name in enumerate(leads[ci]):
                place(track, pluck(note(name), 1.30, sr, 0.30), at + k * 2 * spb, sr, 0.11)
        # airy shaker on the off-beats instead of a kick drum
        m = int(0.07 * sr)
        shaker = (noise(m, 500 + b, 40) * np.exp(-np.linspace(0, 40, m)) * 0.35).astype(np.float32)
        for k in range(4):
            place(track, shaker, at + (k + 0.5) * spb, sr, 0.30)

    # light room echo; rolled, not shifted, so the loop stays seamless
    track = track + np.roll(track, int(0.04 * sr)) * 0.14
    track = loopify(track, sr)
    track /= max(1e-6, np.abs(track).max())
    return (track * 0.68).astype(np.float32)


def music_menu():
    """Calm menu pad with a sparse bell melody, built to loop seamlessly."""
    sr = MUSIC_SR
    bpm = 62
    spb = 60.0 / bpm
    bar = 4 * spb
    pairs = 8                       # 8 x 2 bars, about 62 seconds
    n = int(pairs * 2 * bar * sr)
    track = np.zeros(n, dtype=np.float32)
    track += water_bed(n, sr, 0.022)

    chords = [["C3", "E3", "G3", "D4"],      # Cmaj9 colour
              ["A2", "C3", "E3", "G3"],      # Am7
              ["F2", "A2", "C3", "E3"],      # Fmaj7
              ["G2", "B2", "D3", "E3"]]      # G6
    bells = [["E5", "G5", "D5", "B4"],
             ["C5", "E5", "A4", "E5"],
             ["A4", "C5", "G4", "E5"],
             ["B4", "D5", "G5", "A5"]]
    for i in range(pairs):
        ci = i % 4
        at = i * 2 * bar
        place(track, pad_chord([note(x) for x in chords[ci]], 2 * bar * 1.15, sr, 0.52,
                               detune=0.0022), at, sr, 0.40)
        place(track, bass(note(chords[ci][0]) / 2, 2 * bar * 0.92, sr, 0.30), at, sr, 0.20)
        # one bell every two beats: slow enough to sit under the menus
        for k, name in enumerate(bells[ci]):
            place(track, pluck(note(name), 2.40, sr, 0.28), at + (k * 2 + 0.5) * spb, sr, 0.14)
        if i % 2 == 1:
            place(track, pluck(note("E6"), 3.20, sr, 0.16), at + 1.5 * bar, sr, 0.08)

    track = track + np.roll(track, int(0.06 * sr)) * 0.16
    track = loopify(track, sr)
    track /= max(1e-6, np.abs(track).max())
    return (track * 0.62).astype(np.float32)


def music_ambient():
    """Slow, wordless tank ambience for menus and quiet moments."""
    sr = MUSIC_SR
    bpm = 60
    spb = 60.0 / bpm
    bars = 6
    total = bars * 4 * spb
    n = int(total * sr)
    track = water_bed(n, sr, 0.05)

    chords = [["D3", "A3", "E4"], ["Bb2", "F3", "D4"], ["F2", "C3", "A3"], ["C3", "G3", "E4"]]
    for bar in range(bars):
        ci = bar % 4
        at = bar * 4 * spb
        place(track, pad_chord([note(x) for x in chords[ci]], 4 * spb * 1.1, sr, 0.45),
              at, sr, 0.45)
        place(track, bass(note(chords[ci][0]) / 2, 4 * spb, sr, 0.30), at, sr, 0.25)

    rng = np.random.default_rng(5)
    for _ in range(14):
        at = rng.uniform(0.0, total)
        m = int(0.20 * sr)
        bub = sweep(rng.uniform(240, 420), rng.uniform(700, 1100), m, sr) * np.exp(-np.linspace(0, 12, m))
        place(track, (bub * 0.16).astype(np.float32), at, sr, 1.0)

    track /= max(1e-6, np.abs(track).max())
    return (track * 0.60).astype(np.float32)


def sfx_intro_sting():
    """Startup sting: water rising, a soft impact, a shimmer, then a dive.

    Written to sit under the ~7 s intro: the swell builds while the letters
    land (1.3 s in), the bells ring over the lockup, a quiet underwater pad
    carries the loading screen, and the downward whoosh covers the water
    wipe.  Nothing here needs frame-exact sync, so a skipped intro can cut
    it at any point.
    """
    sr = SR
    n = int(6.3 * sr)
    out = np.zeros(n, dtype=np.float32)

    # 1. Rising water while the wordmark letters arrive: smoothed noise plus
    #    a low swell sliding up a fifth, ebbing just before the impact so the
    #    drop reads.
    swell_n = int(1.25 * sr)
    ramp = np.linspace(0.0, 1.0, swell_n, dtype=np.float32)
    swell = noise(swell_n, 21, 26) * ramp ** 2.0
    swell += sweep(60, 170, swell_n, sr) * 0.35 * ramp
    ebb = np.linspace(1.0, 0.0, swell_n, dtype=np.float32) ** 2
    swell_s = swell * ebb
    swell_s[-swell_n // 3:] += swell[-swell_n // 3:] * 0.5
    place(out, (swell_s * 0.30).astype(np.float32), 0.0, sr, wrap=False)

    # 2. Impact where the wordmark lands: a short sub boom with a soft knock.
    boom_n = int(0.9 * sr)
    boom = tone(58, boom_n, sr) * np.exp(-np.linspace(0, 9, boom_n))
    boom += tone(116, boom_n, sr) * np.exp(-np.linspace(0, 16, boom_n)) * 0.35
    boom += noise(boom_n, 7, 20) * np.exp(-np.linspace(0, 40, boom_n)) * 0.12
    place(out, (boom * 0.55).astype(np.float32), 1.28, sr, wrap=False)

    # 3. Shimmer over the lockup: three high bells a fifth apart.
    for i, freq in enumerate((880, 1320, 1760)):
        m = int(1.6 * sr)
        bell = tone(freq, m, sr) * np.exp(-np.linspace(0, 7, m)) * 0.12
        bell += tone(freq * 2.01, m, sr) * np.exp(-np.linspace(0, 12, m)) * 0.05
        place(out, bell.astype(np.float32), 2.35 + i * 0.16, sr, wrap=False)

    # 4. A quiet underwater pad carrying the loading screen: low filtered
    #    noise and a slow two-note drone, nothing attention-grabbing.
    pad_n = int(2.6 * sr)
    pad = noise(pad_n, 9, 14) * 0.12
    gate = np.linspace(1.0, 0.0, pad_n, dtype=np.float32) ** 1.5
    pad += sweep(74, 74, pad_n, sr) * 0.10 * gate
    pad += sweep(148, 111, pad_n, sr) * 0.07 * gate
    place(out, (pad * 0.55).astype(np.float32), 3.10, sr, wrap=False)

    # 5. The dive: a downward whoosh for the water wipe.
    dive_n = int(1.15 * sr)
    fall = np.linspace(1.0, 0.0, dive_n, dtype=np.float32)
    dive = sweep(520, 90, dive_n, sr) * fall ** 1.6
    dive += noise(dive_n, 33, 12) * fall ** 3 * 0.35
    place(out, (dive * 0.22).astype(np.float32), 5.10, sr, wrap=False)

    out = echo(out, 0.11, 0.18, 2)
    out /= max(1e-6, np.abs(out).max())
    return (out * 0.72).astype(np.float32)


def sfx_intro_pump():
    """Mechanical filter whirr: the plant switching on during the black frame.

    Low hum with its two harmonics and a slow impeller wobble, plus air being
    pulled through the filter.  It fades out under the wordmark so the mix has
    room for the bubbles.
    """
    sr = SR
    n = int(2.4 * sr)
    tt = t(n, sr)
    out = np.zeros(n, dtype=np.float32)

    hum = tone(48, n, sr) * 0.50 + tone(96, n, sr) * 0.22 + tone(144, n, sr) * 0.08
    wobble = 0.82 + 0.18 * np.sin(2 * math.pi * 3.1 * tt)
    out += (hum * wobble * 0.55).astype(np.float32)

    air = noise(n, 41, 120) * 0.50 + noise(n, 42, 18) * 0.10
    pulse = 0.72 + 0.28 * np.sin(2 * math.pi * 6.2 * tt + 1.1)
    out += (air * pulse * 0.30).astype(np.float32)

    fade_in = np.clip(tt / 0.35, 0, 1) ** 1.5
    fade_out = np.clip((n / sr - tt) / 0.90, 0, 1) ** 1.2
    out *= fade_in * fade_out
    out /= max(1e-6, np.abs(out).max())
    return (out * 0.45).astype(np.float32)


def sfx_intro_bubbles():
    """Soft bubbling water / aerator, seamless, for the wordmark and loading.

    Sparser and rounder than the gameplay bed: this one sits under a title
    card, so it has to read as calm water rather than an active tank.
    """
    sr = SR
    loop = 4.0
    n = int(loop * sr)
    track = water_bed(n, sr, 0.30)
    rng = np.random.default_rng(77)
    for _ in range(34):
        at = rng.uniform(0.0, loop)
        m = int(rng.uniform(0.06, 0.18) * sr)
        f0 = rng.uniform(340, 760)
        bub = sweep(f0, f0 * rng.uniform(1.5, 2.4), m, sr)
        bub *= np.exp(-np.linspace(0, 14, m))
        place(track, (bub * rng.uniform(0.08, 0.18)).astype(np.float32), at, sr)
    # One whole-cycle swell keeps the loop point at the same amplitude.
    track *= 0.80 + 0.20 * np.sin(2 * math.pi * t(n, sr) / loop)
    track /= max(1e-6, np.abs(track).max())
    return loopify((track * 0.42).astype(np.float32), sr, 0.40)


# ---- the title hit ------------------------------------------------------
# An ident hit is built in layers that each own one job, because no single
# sound can be punchy, deep and long at once without turning to mud.  The
# reference is the Netflix ident: a knock, a pitch-dropped low body for
# weight, a deadened mid for oomph, and a reversed swell that breathes in
# before the impact - all landing as one gesture, then ringing out.


def _knock(dur, base, seed, bright=1.0):
    """A knuckle on the tank glass: fast transient over inharmonic modes."""
    n = int(dur * SR)
    tt = t(n, SR)
    click = np.diff(noise(n, seed, 2), prepend=np.float32(0.0))
    click = (click * np.exp(-tt * 150.0)).astype(np.float32) * bright
    body = np.zeros(n, dtype=np.float32)
    for mult, amp, dec in ((1.00, 0.62, 6.8), (2.31, 0.32, 11.0),
                           (4.06, 0.15, 16.0), (6.90, 0.06, 24.0)):
        body += (amp * np.sin(2 * math.pi * base * mult * tt)
                 * np.exp(-tt * dec)).astype(np.float32)
    out = body * 0.95 + click * 0.38
    a = max(1, int(0.0015 * SR))
    out[:a] *= np.linspace(0.0, 1.0, a, dtype=np.float32)   # never a DC step
    return out.astype(np.float32)


def _anchor(dur, f0=150.0, f1=44.0):
    """The weight under the hit: a falling sub plus its own harmonics.

    A 52 Hz tone on its own is inaudible on a laptop, so the 2nd and 3rd
    harmonics carry the same pitch: it still reads as low without needing a
    subwoofer, which is the difference between a laptop hit and a dead one.
    """
    n = int(dur * SR)
    tt = t(n, SR)
    out = np.zeros(n, dtype=np.float32)
    drop_n = int(0.42 * SR)
    drop = sweep(f0, f1, drop_n, SR) * np.exp(-np.linspace(0, 2.4, drop_n))
    out[:drop_n] += (drop * 0.55).astype(np.float32)
    for f, amp, dec in ((f1, 0.54, 1.30), (f1 * 2, 0.28, 1.85), (f1 * 3, 0.14, 2.50)):
        out += (amp * np.sin(2 * math.pi * f * tt) * np.exp(-tt * dec)).astype(np.float32)
    a = max(1, int(0.006 * SR))
    out[:a] *= np.linspace(0.0, 1.0, a, dtype=np.float32)
    return out


def _thud(dur=0.90, seed=23):
    """The deadened mid knock: what an impact sounds like underwater."""
    n = int(dur * SR)
    tt = t(n, SR)
    out = noise(n, seed, 140) * np.exp(-tt * 8.5).astype(np.float32)
    out += (np.sin(2 * math.pi * 96.0 * tt) * 0.35 * np.exp(-tt * 6.0)).astype(np.float32)
    a = max(1, int(0.004 * SR))
    out[:a] *= np.linspace(0.0, 1.0, a, dtype=np.float32)
    return out


def _blossom(dur, freqs):
    """A reversed swell: silence, a rising breath, then the impact cuts it.

    This is the trick behind the "blossom" in film idents - a tail played
    backwards, so the ear hears the room filling *before* the knock.  Reversed
    it lands exactly on the impact and stops dead, which is what gives a hit
    its suction; forwards it would just be another pad.
    """
    n = int(dur * SR)
    tt = t(n, SR)
    out = np.zeros(n, dtype=np.float32)
    for i, f in enumerate(freqs):
        for det in (-0.0035, 0.0035):
            out += ((0.20 / (i + 1))
                    * np.sin(2 * math.pi * f * (1 + det) * tt + i * 0.6)).astype(np.float32)
    out *= np.exp(-tt * 2.6).astype(np.float32)
    out = out[::-1].copy()          # now it swells INTO the seam
    a = max(1, int(0.012 * SR))
    out[:a] *= np.linspace(0.0, 1.0, a, dtype=np.float32)
    return out.astype(np.float32)


def sfx_intro_title():
    """AQUA RIVALS 3D: one gesture, two beats, 2.8 s.

        "ta"  the wordmark's last letter lands          (0.00 s)
        "dum" the weight arrives as the sub-title rises (0.58 s)
        tail  2.6 s of room, so the mark can hold while it rings

    Two syllables, not a tune - a sting that plays a melody competes with the
    picture, while a hit that says one thing twice reads as a brand.  The
    four layers are the glass knock (definition), the falling sub (weight),
    the deadened mid (oomph) and the reversed swell (the breath before it).
    """
    sr = SR
    n = int(3.25 * sr)
    out = np.zeros(n, dtype=np.float32)
    beat = 0.58

    # Beat one - the mark.  Bright and bare: no weight yet, it only sets up
    # the second hit.
    place(out, _knock(0.62, 340.0, 11, 0.62), 0.0, sr, 0.88, wrap=False)
    place(out, _thud(0.65, 31), 0.0, sr, 0.28, wrap=False)

    # The breath: a reversed swell from the first knock to the second, so the
    # gap between the two beats is never dead air.
    place(out, _blossom(beat, (110.0, 164.81, 220.0, 329.63)), 0.0, sr, 0.45,
          wrap=False)

    # Beat two - the weight.  Everything arrives on the same sample and stops.
    place(out, _knock(0.85, 255.0, 17, 0.55), beat, sr, 0.80, wrap=False)
    place(out, _anchor(2.70), beat, sr, 1.15, wrap=False)
    place(out, _thud(1.35, 37), beat, sr, 0.98, wrap=False)

    # The room: a low wash under the tail so the hit has somewhere to ring.
    m = int(2.55 * sr)
    wash = noise(m, 47, 200) * np.exp(-np.linspace(0, 1.35, m)).astype(np.float32)
    place(out, wash, beat, sr, 0.22, wrap=False)

    # Two very close reflections instead of a slapback: a 220 ms echo on a
    # 580 ms beat pattern lands between the beats and reads as a third,
    # weaker hit.  Close reflections only thicken the knock.
    out = echo(out, 0.045, 0.13, 2)
    out /= max(1e-6, float(np.abs(out).max()))
    # A 120 ms fade on the tail: a longer ring would otherwise stop on a
    # step, which reads as a click once the bed is ducked.
    tail_n = max(1, int(0.12 * sr))
    out[-tail_n:] *= np.linspace(0.0, 1.0, tail_n, dtype=np.float32)[::-1]
    return (out * 0.80).astype(np.float32)


def sfx_intro_title_glass():
    """Alternate A: the previous hit - bright glass bells and a rising fifth.

    Kept for audition: airier and prettier, but with no low end it depends on
    the music bed for weight and reads as a chime rather than an impact.
    """
    sr = SR
    n = int(2.1 * sr)
    out = np.zeros(n, dtype=np.float32)

    for freq, amp, dec in ((1180, 0.30, 26), (1760, 0.22, 30), (2640, 0.14, 40)):
        m = int(0.55 * sr)
        tap = tone(freq, m, sr) * np.exp(-np.linspace(0, dec, m)) * amp
        place(out, tap.astype(np.float32), 0.0, sr, wrap=False)

    for i, freq in enumerate((196.0, 294.0, 588.0)):
        m = int(1.9 * sr)
        k = np.linspace(0, 1, m, dtype=np.float32)
        swell = np.minimum(1.0, k * 14.0) * np.exp(-np.linspace(0, 2.6, m))
        body = tone(freq, m, sr, "soft_saw") * swell * (0.22 / (i + 1))
        place(out, body.astype(np.float32), 0.02 + i * 0.05, sr, wrap=False)

    m = int(1.5 * sr)
    shimmer = noise(m, 63, 26) * np.exp(-np.linspace(0, 5, m)) * 0.10
    shimmer += sweep(900, 1500, m, sr) * np.exp(-np.linspace(0, 6, m)) * 0.05
    place(out, shimmer.astype(np.float32), 0.12, sr, wrap=False)

    out = echo(out, 0.13, 0.25, 2)
    out /= max(1e-6, float(np.abs(out).max()))
    return (out * 0.70).astype(np.float32)


def sfx_intro_title_braam():
    """Alternate B: a deep stacked swell that resolves into the knock.

    The trailer-braam recipe - detuned low stack, filter sweeping down, long
    reverb - with the tank knock over the top.  Heavier than the game wants,
    but it is the honest alternative if the hit should feel epic.
    """
    sr = SR
    n = int(3.2 * sr)
    out = np.zeros(n, dtype=np.float32)
    tt = t(n, sr)

    stack = np.zeros(n, dtype=np.float32)
    for f in (36.0, 38.5, 73.0, 110.0):
        stack += (np.sin(2 * math.pi * f * tt)
                  + 0.45 * np.sin(4 * math.pi * f * tt)).astype(np.float32)
    # Filter closing down over the swell: the classic open-then-settle.
    stack *= np.exp(-np.linspace(0, 1.4, n)).astype(np.float32)
    stack *= np.minimum(1.0, np.linspace(0, 1, n, dtype=np.float32) * 9.0)
    place(out, stack.astype(np.float32), 0.0, sr, 0.34, wrap=False)

    place(out, _knock(0.80, 260.0, 29, 0.55), 0.62, sr, 0.90, wrap=False)
    place(out, _thud(1.40, 53), 0.62, sr, 0.70, wrap=False)
    m = int(2.2 * sr)
    wash = noise(m, 59, 240) * np.exp(-np.linspace(0, 1.5, m)).astype(np.float32)
    place(out, wash, 0.62, sr, 0.22, wrap=False)

    out = echo(out, 0.23, 0.22, 2)
    out /= max(1e-6, float(np.abs(out).max()))
    return (out * 0.80).astype(np.float32)


def sfx_intro_ripple():
    """Gentle glass tap and ripple as the sub-title and tagline settle."""
    sr = SR
    n = int(1.0 * sr)
    out = np.zeros(n, dtype=np.float32)
    for i, freq in enumerate((1560, 2340, 3120)):
        m = int(0.60 * sr)
        p = tone(freq, m, sr) * np.exp(-np.linspace(0, 18 + i * 6, m)) * (0.20 / (i + 1))
        place(out, p.astype(np.float32), i * 0.055, sr, wrap=False)
    out = echo(out, 0.09, 0.30, 3)
    out /= max(1e-6, np.abs(out).max())
    return (out * 0.45).astype(np.float32)


def sfx_intro_dart():
    """A fish darting past the camera, ending in a small splash plop."""
    sr = SR
    n = int(0.70 * sr)
    out = np.zeros(n, dtype=np.float32)

    m = int(0.22 * sr)
    swish = noise(m, 91, 40) * np.sin(np.linspace(0, math.pi, m)) ** 2
    place(out, (swish * 0.30).astype(np.float32), 0.0, sr, wrap=False)

    m = int(0.45 * sr)
    plop = sweep(420, 110, m, sr) * np.exp(-np.linspace(0, 22, m))
    plop += tone(150, m, sr) * np.exp(-np.linspace(0, 30, m)) * 0.40
    place(out, (plop * 0.55).astype(np.float32), 0.24, sr, wrap=False)

    m = int(0.30 * sr)
    tail = sweep(760, 1180, m, sr) * np.exp(-np.linspace(0, 16, m)) * 0.18
    place(out, tail.astype(np.float32), 0.30, sr, wrap=False)

    out /= max(1e-6, np.abs(out).max())
    return (out * 0.55).astype(np.float32)


def sfx_intro_whoosh():
    """Underwater swoosh for the wipe: the frame being dragged up through water."""
    sr = SR
    n = int(1.1 * sr)
    fall = np.linspace(1.0, 0.0, n, dtype=np.float32)
    out = sweep(680, 160, n, sr) * fall ** 1.4
    out += noise(n, 33, 10) * fall ** 2.2 * 0.45
    out += sweep(120, 60, n, sr) * fall ** 1.2 * 0.30
    out = echo(out, 0.08, 0.22, 2)
    out /= max(1e-6, np.abs(out).max())
    return (out * 0.55).astype(np.float32)


def sfx_intro_arrive():
    """Soft chime as the wipe clears and the menu appears.

    Two bells a fifth apart with a slow attack, a low body for laptop
    speakers and a watery shimmer, so it reads as the room settling rather
    than a button click.  The long tail is deliberate: it is still ringing
    while the menu finishes fading in.
    """
    sr = SR
    n = int(1.6 * sr)
    out = np.zeros(n, dtype=np.float32)

    for freq, amp, at in ((523.25, 0.34, 0.00), (783.99, 0.22, 0.06)):
        m = int(1.5 * sr)
        k = np.linspace(0, 1, m, dtype=np.float32)
        attack = np.minimum(1.0, k / 0.06)                  # ~90 ms fade in
        decay = np.exp(-np.maximum(0.0, k - 0.06) * 5.2)
        bell = (tone(freq, m, sr) + tone(freq * 2.004, m, sr) * 0.28
                + tone(freq * 3.01, m, sr) * 0.10) * attack * decay * amp
        place(out, bell.astype(np.float32), at, sr, wrap=False)

    m = int(1.2 * sr)
    k = np.linspace(0, 1, m, dtype=np.float32)
    body = (tone(130.81, m, sr) * np.minimum(1.0, k / 0.12)
            * np.exp(-k * 3.4) * 0.16)
    place(out, body.astype(np.float32), 0.0, sr, wrap=False)

    m = int(1.3 * sr)
    shimmer = noise(m, 71, 30) * np.exp(-np.linspace(0, 4.2, m)) * 0.07
    place(out, shimmer.astype(np.float32), 0.10, sr, wrap=False)

    out = echo(out, 0.15, 0.28, 2)
    out /= max(1e-6, np.abs(out).max())
    return (out * 0.55).astype(np.float32)


CLIPS = (
    ("ui_click.wav", lambda: sfx_click(), SR),
    ("ui_hover.wav", lambda: sfx_hover(), SR),
    ("coin.wav", lambda: sfx_coin(), SR),
    ("catch.wav", lambda: sfx_catch(), SR),
    ("feed.wav", lambda: sfx_feed(), SR),
    ("grow.wav", lambda: sfx_grow(), SR),
    ("mission.wav", lambda: sfx_complete(), SR),
    ("victory.wav", lambda: sfx_victory(), SR),
    ("error.wav", lambda: sfx_error(), SR),
    ("bubble.wav", lambda: sfx_bubble(), SR),
    ("countdown.wav", lambda: sfx_countdown(), SR),
    ("unlock.wav", lambda: sfx_unlock(), SR),
    ("bubbles_loop.wav", lambda: sfx_bubbles_loop(), SR),
    ("intro_sting.wav", lambda: sfx_intro_sting(), SR),
    ("intro_pump.wav", lambda: sfx_intro_pump(), SR),
    ("intro_bubbles.wav", lambda: sfx_intro_bubbles(), SR),
    ("intro_title.wav", lambda: sfx_intro_title(), SR),
    ("intro_ripple.wav", lambda: sfx_intro_ripple(), SR),
    ("intro_dart.wav", lambda: sfx_intro_dart(), SR),
    ("intro_whoosh.wav", lambda: sfx_intro_whoosh(), SR),
    ("intro_arrive.wav", lambda: sfx_intro_arrive(), SR),
    ("music_menu.wav", lambda: music_menu(), MUSIC_SR),
    ("music_game.wav", lambda: music_gameplay(), MUSIC_SR),
    ("music_ambient.wav", lambda: music_ambient(), MUSIC_SR),
)

# The three candidate title hits, written side by side so they can be
# auditioned before one is picked.  Only intro_title.wav ships in the game.
ALT_DIR = os.path.join(OUT, "alternates")
ALTERNATES = (
    ("title_a_water_knock.wav", lambda: sfx_intro_title(),
     "two-beat water knock: knock + falling sub + reversed blossom"),
    ("title_b_glass.wav", lambda: sfx_intro_title_glass(),
     "bright glass bells and a rising fifth (the previous hit)"),
    ("title_c_braam.wav", lambda: sfx_intro_title_braam(),
     "shared low braam swell with the knock over the top"),
)


def main(argv=None):
    import argparse

    ap = argparse.ArgumentParser(description="Regenerate Aqua Rivals 3D audio.")
    ap.add_argument("--only", nargs="*", help="only these clip names")
    ap.add_argument("--variants", action="store_true",
                    help="also write the title-hit candidates to "
                         "assets/sounds/alternates")
    args = ap.parse_args(argv)

    wanted = set(args.only or ())
    for name, make, sr in CLIPS:
        if wanted and name not in wanted and name[:-4] not in wanted:
            continue
        write_wav(name, make(), sr)

    if args.variants:
        for name, make, _note in ALTERNATES:
            write_wav(os.path.join("alternates", name), make())
        print("wrote %d candidates to %s" % (len(ALTERNATES),
                                            os.path.relpath(ALT_DIR, ROOT)))


if __name__ == "__main__":
    main()
