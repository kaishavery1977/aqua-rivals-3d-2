"""Measure a WAV the way a sound designer judges an ident hit.

Reports the numbers that actually decide whether a logo sting reads as a hit:
how fast it attacks, where the transient sits (so it can be sync-checked
against the frame), how the energy is spread across the low / low-mid / mid /
high bands, where the spectral centre of gravity is, and how        long the tail
rings before it is 40 dB down.

Usage:
    python tools/analyze_audio.py assets/sounds/intro_title.wav
    python tools/analyze_audio.py --dir assets/sounds
"""

import argparse
import os
import sys
import wave

import numpy as np

BANDS = (("sub", 20, 80), ("low", 80, 250), ("low-mid", 250, 500),
         ("mid", 500, 2000), ("high", 2000, 8000), ("air", 8000, 16000))


def load(path):
    with wave.open(path) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    return x.astype(np.float32) / 32768.0, sr


def envelope(x, sr, window=0.005):
    """Peak envelope in ~5 ms blocks: robust and cheap."""
    n = max(1, int(window * sr))
    usable = (len(x) // n) * n
    if not usable:
        return np.abs(x), window
    blocks = np.abs(x[:usable]).reshape(-1, n).max(axis=1)
    return blocks, window


def db(value):
    return 20.0 * np.log10(max(1e-9, float(value)))


def analyse(path):
    x, sr = load(path)
    peak = float(np.abs(x).max())
    rms = float(np.sqrt(np.mean(x ** 2)))
    env, hop = envelope(x, sr)
    peak_env = float(env.max())

    onset = int(np.argmax(env >= peak_env * 0.05))
    # Attack of the *first* hit, measured in its own window: a two-beat hit
    # would otherwise report the distance to the second beat as its attack.
    window = env[onset:onset + max(1, int(0.060 / hop))]
    if len(window):
        loud = int(np.argmax(window >= window.max() * 0.90))
        attack_ms = loud * hop * 1000.0
    else:
        attack_ms = 0.0
    transient_ms = onset * hop * 1000.0
    peak_ms = int(np.argmax(env)) * hop * 1000.0

    # Beats: onsets, not local maxima - a steady tone has a local maximum
    # every other block.  A beat is a sharp RISE in the envelope, at least
    # 120 ms after the last one.  A two-beat ident shows two, ~0.4 s apart.
    # A beat is a JUMP, not a level: the envelope doubling inside 25 ms is a
    # knock, while a swell that reaches the same height over 400 ms is not.
    # The window must span at least one cycle of the lowest partial - a 5 ms
    # block on a 44 Hz sub wanders across its own zero crossings and invents
    # beats that are not there.
    slow, slow_hop = envelope(x, sr, 0.025)
    peak_slow = float(slow.max()) or 1e-9
    beats = []
    if slow[0] >= peak_slow * 0.25:
        beats.append(0)                 # already at full level on sample 0
    for i in range(1, len(slow)):
        if slow[i] < peak_slow * 0.20:
            continue
        before = float(slow[i - 1]) or 1e-9
        if slow[i] < before * 2.2:
            continue
        if beats and (i - beats[-1]) * slow_hop < 0.12:
            continue
        beats.append(i)

    below = np.nonzero(env < peak_env * 0.01)[0]          # -40 dB
    after = below[below > int(np.argmax(env))]
    tail_s = (after[0] * hop) if len(after) else (len(x) / sr)

    spectrum = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    freqs = np.fft.rfftfreq(len(x), 1.0 / sr)
    total = float(spectrum.sum()) or 1e-9
    centroid = float((spectrum * freqs).sum() / total)
    band_share = {}
    for name, lo, hi in BANDS:
        m = (freqs >= lo) & (freqs < hi)
        band_share[name] = 100.0 * float(spectrum[m].sum()) / total

    return {
        "seconds": len(x) / sr,
        "peak_db": db(peak),
        "rms_db": db(rms),
        "crest_db": db(peak) - db(rms),
        "attack_ms": attack_ms,
        "transient_ms": transient_ms,
        "peak_ms": peak_ms,
        "beats": [b * slow_hop for b in beats],
        "tail_s": tail_s,
        "centroid_hz": centroid,
        "bands": band_share,
    }


def report(path):
    r = analyse(path)
    name = os.path.basename(path)
    print("\n%s" % name)
    print("  length %.2f s   peak %.1f dBFS   rms %.1f dBFS   crest %.1f dB"
          % (r["seconds"], r["peak_db"], r["rms_db"], r["crest_db"]))
    print("  first onset %.0f ms   attack %.1f ms   loudest at %.0f ms   tail %.2f s"
          % (r["transient_ms"], r["attack_ms"], r["peak_ms"], r["tail_s"]))
    if r["beats"]:
        print("  beats " + "  ".join("%.0f ms" % (b * 1000.0) for b in r["beats"]))
    print("  centroid %.0f Hz" % r["centroid_hz"])
    print("  bands  " + "  ".join("%s %4.1f%%" % (k, v)
                                  for k, v in r["bands"].items() if v >= 0.5))
    return r


def main():
    ap = argparse.ArgumentParser(description="Describe a WAV like an ident hit.")
    ap.add_argument("paths", nargs="*", help="wav files")
    ap.add_argument("--dir", help="analyse every .wav in a folder")
    args = ap.parse_args()

    paths = list(args.paths)
    if args.dir:
        paths += [os.path.join(args.dir, n) for n in sorted(os.listdir(args.dir))
                  if n.endswith(".wav")]
    if not paths:
        ap.print_help()
        return 1
    for path in paths:
        if not os.path.exists(path):
            print("missing: %s" % path)
            continue
        report(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
