"""A short original piece in dastgāh Navā for the tour video (pl-nut's shareable version):
a santur-like voice over a drone, in phrases shaped like an āvāz, reverberated with the
complex's own computed impulse response.

    uv run python prototypes/music/nava.py \\
        --ir web/public/assets/persia/acoustics/nasir-al-mulk-ir.wav \\
        --out nava.wav [--cuts 7,13,22,...]

The scale (to check in the expert review, docs/references.md): Navā taken as Shur's notes
with its tonic on Shur's fourth degree; on G: G, A, B♭, C, D, E-koron (a quarter tone low,
~850 cents), F. Phrases end near the video's cuts. Synthesized, so it's ours to share.
"""

from __future__ import annotations

import argparse
import wave

import numpy as np

SR = 48000
TONIC_HZ = 196.0  # G3
# Cents above the tonic for scale degrees 0..6 (G A B♭ C D E-koron F), then octaves.
CENTS = [0.0, 204.0, 294.0, 498.0, 702.0, 853.0, 996.0]


def hz(degree: int) -> float:
    octave, step = divmod(degree, 7)
    return TONIC_HZ * 2 ** (octave + CENTS[step] / 1200.0)


def santur(freq: float, seconds: float, loud: float, rng: np.random.Generator) -> np.ndarray:
    """A hammered, double-strung metal string, as a sum of partials: slightly stretched
    harmonics (a stiff wire), the higher ones quieter and dying faster, each pair of strings a
    hair apart in tuning so they beat gently, and a short bright strike."""
    n = int(seconds * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for k in range(1, 9):
        f = freq * k * (1 + 0.0004 * k * k)  # inharmonic stretch of a stiff string
        if f > SR / 2.2:
            break
        amp = 1.0 / k**1.1
        decay = 0.9 + 1.4 * k  # per second: high partials fade first
        for detune in (-2.5, 2.5):  # cents
            phase = rng.uniform(0, 2 * np.pi)
            out += (
                amp * np.exp(-decay * t) * np.sin(2 * np.pi * f * 2 ** (detune / 1200) * t + phase)
            )
    strike_n = min(n, int(0.005 * SR))
    out[:strike_n] += rng.uniform(-1, 1, strike_n) * np.linspace(0.6, 0, strike_n)
    attack = min(n, int(0.002 * SR))
    out[:attack] *= np.linspace(0, 1, attack)
    return out * loud / max(1e-9, np.abs(out).max())


def riz(freq: float, seconds: float, loud: float, rng: np.random.Generator) -> np.ndarray:
    """The santur's tremolo: the note struck again and again, about 11 times a second, the
    strokes alternating a little in strength."""
    n = int(seconds * SR)
    out = np.zeros(n + SR)
    t = 0.0
    k = 0
    while t < seconds:
        note = santur(
            freq, 0.6, loud * (0.75 if k % 2 else 0.9) * (0.8 + 0.2 * np.sin(t * 2.0)), rng
        )
        i = int(t * SR)
        out[i : i + note.size] += note
        t += 1 / 11.0
        k += 1
    tail = santur(freq, 2.5, loud * 0.8, rng)  # the last stroke rings on
    i = int(seconds * SR)
    out = np.concatenate([out, np.zeros(tail.size)])
    out[i : i + tail.size] += tail
    return out[: n + tail.size]


# Phrases: (degree, seconds, kind), kind "n" a note, "r" a riz, "g" a grace note before the
# next, "d" the tonic struck between the notes of a rhythmic passage, "." a rest.
# Degrees: 0 = G3, 7 = G4, 14 = G5; 6 = the F below G4.
PHRASES = [
    # The court at dawn: around the tonic, low and slow.
    [(7, 1.6, "r"), (8, 0.5, "n"), (9, 0.5, "n"), (8, 0.6, "n"), (7, 2.4, "r"), (7, 1.3, ".")],
    # The hall's glass from the court: rising toward the fifth.
    [(9, 0.5, "n"), (10, 0.5, "n"), (11, 2.2, "r"), (10, 0.6, "n"), (9, 0.6, "n"), (8, 1.6, "n")],
    # The Glass Hall: the phrase opens upward, the koron's colour.
    [
        (11, 0.6, "n"),
        (12, 0.4, "g"),
        (11, 1.2, "n"),
        (12, 0.7, "n"),
        (13, 0.5, "n"),
        (12, 0.5, "n"),
        (11, 2.4, "r"),
        (10, 0.6, "n"),
        (11, 1.6, "n"),
        (11, 0.5, "."),
    ],
    # The muqarnas niche: down from the octave.
    [
        (14, 1.4, "r"),
        (13, 0.5, "n"),
        (12, 0.6, "n"),
        (11, 0.6, "n"),
        (12, 0.5, "n"),
        (11, 0.5, "n"),
        (10, 0.6, "n"),
        (9, 1.3, "n"),
    ],
    # The hall in winter: low, quiet, to the F below and home.
    [(9, 0.7, "n"), (8, 0.7, "n"), (7, 1.6, "r"), (6, 0.9, "n"), (7, 2.6, "r"), (7, 0.5, ".")],
    # The vaults: lifting again.
    [
        (11, 0.6, "n"),
        (12, 0.6, "n"),
        (14, 2.0, "r"),
        (13, 0.6, "n"),
        (12, 0.6, "n"),
        (11, 1.6, "n"),
    ],
    # The iwan and its hood: a rhythmic passage, the tonic struck between the notes.
    "ostinato",
    # The dome chamber: high and sustained.
    [
        (14, 2.2, "r"),
        (13, 0.6, "n"),
        (12, 0.6, "n"),
        (11, 1.0, "n"),
        (12, 0.5, "n"),
        (14, 2.1, "r"),
    ],
    # The oculi: sparse, ringing high notes, like the stars of light.
    [(16, 1.4, "n"), (14, 1.4, "n"), (18, 1.6, "n"), (16, 1.6, "n")],
    # The hammam: low, in the dark.
    [(9, 0.9, "n"), (8, 0.9, "n"), (7, 1.8, "r"), (6, 0.9, "n"), (7, 2.5, "r")],
    # The court at evening: the descent home (forud).
    [(11, 0.8, "n"), (10, 0.7, "n"), (9, 0.7, "n"), (8, 0.8, "n"), (7, 4.0, "r")],
]


def ostinato(seconds: float) -> list[tuple[int, float, str]]:
    """A chahārmezrāb-like figure: a melody climbing over the tonic, struck between."""
    melody = [
        9,
        10,
        11,
        10,
        11,
        12,
        11,
        12,
        14,
        12,
        11,
        10,
        11,
        12,
        13,
        14,
        13,
        12,
        11,
        10,
        9,
        10,
        11,
    ]
    step = 0.16
    out, t, i = [], 0.0, 0
    while t < seconds - 0.5:
        out.append((melody[(i // 2) % len(melody)], step, "n") if i % 2 == 0 else (7, step, "d"))
        t += step
        i += 1
    return out


def render(cuts: list[float], seed: int = 7) -> np.ndarray:
    rng = np.random.default_rng(seed)
    total = cuts[-1]
    out = np.zeros(int((total + 6) * SR))
    starts = [0.0, *cuts[:-1]]
    # The iwan's passage spans two shots (the iwan and its hood).
    sections = []
    k = 0
    for phrase in PHRASES:
        if phrase == "ostinato":
            sections.append((starts[k], cuts[k + 1], ostinato(cuts[k + 1] - starts[k])))
            k += 2
        else:
            sections.append((starts[k], cuts[k], phrase))
            k += 1
    for start, end, phrase in sections:
        length = sum(d for _, d, _ in phrase)
        scale = min(1.0, (end - start - 0.3) / length)  # fit the phrase to its shot
        t = start + 0.15
        for degree, dur, kind in phrase:
            dur *= scale
            if kind == ".":
                t += dur
                continue
            loud = {"g": 0.3, "d": 0.32}.get(kind, 0.55)  # grace notes and struck drones softer
            sound = (
                riz(hz(degree), dur, loud, rng)
                if kind == "r"
                else santur(hz(degree), max(dur, 0.25) + 1.8, loud, rng)
            )
            i = int(t * SR)
            end_i = min(out.size, i + sound.size)
            out[i:end_i] += sound[: end_i - i]
            t += dur
    # The drone: G and D, soft, breathing slowly, faded in and out.
    tt = np.arange(out.size) / SR
    drone = sum(
        a * np.sin(2 * np.pi * f * tt) * (0.7 + 0.3 * np.sin(2 * np.pi * tt / p))
        for f, a, p in ((hz(0) / 2, 0.05, 11.0), (hz(4) / 2, 0.03, 13.0), (hz(0), 0.02, 7.0))
    )
    env = np.clip(tt / 4.0, 0, 1) * np.clip((total + 2 - tt) / 6.0, 0, 1)
    return out + drone * env


def reverb(dry: np.ndarray, ir_path: str, wet: float = 0.35) -> np.ndarray:
    with wave.open(ir_path) as w:
        assert w.getframerate() == SR, w.getframerate()
        raw = np.frombuffer(
            w.readframes(w.getnframes()), dtype=np.int16 if w.getsampwidth() == 2 else np.int32
        )
        ir = raw.reshape(-1, w.getnchannels()).astype(float)
    ir /= np.abs(ir).max()
    n = dry.size + ir.shape[0]
    spec = np.fft.rfft(dry, n)
    out = np.stack(
        [np.fft.irfft(spec * np.fft.rfft(ir[:, c], n), n)[: dry.size] for c in range(ir.shape[1])],
        axis=1,
    )
    out /= np.abs(out).max()
    return (1 - wet) * np.stack([dry, dry], axis=1) / max(1e-9, np.abs(dry).max()) + wet * out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--cuts", default="7,13,22,28,35,41,48,54,61,67,74,81")
    args = ap.parse_args()
    cuts = [float(c) for c in args.cuts.split(",")]
    stereo = reverb(render(cuts), args.ir)
    total = int(cuts[-1] * SR)
    stereo = stereo[:total]
    fade = np.ones(total)
    fade[-4 * SR :] = np.linspace(1, 0, 4 * SR)
    fade[: SR // 2] = np.linspace(0, 1, SR // 2)
    stereo = stereo * fade[:, None]
    stereo *= 0.85 / np.abs(stereo).max()
    with wave.open(args.out, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((stereo * 32767).astype(np.int16).tobytes())
    print("wrote", args.out, f"{total / SR:.1f} s")


if __name__ == "__main__":
    main()
