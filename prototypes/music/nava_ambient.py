"""An ambient piece in dastgāh Navā for the tour video: slow drones, a breathy ney-like voice
gliding between long notes, and sparse santur strokes ringing into a long haze. The same mode
and the same complex's acoustics as nava.py, with space instead of melody.

    uv run python prototypes/music/nava_ambient.py \\
        --ir web/public/assets/persia/acoustics/nasir-al-mulk-ir.wav --out nava-ambient.wav \\
        [--shots 2,4,6,8,9 --cuts 9,16,23,30,36]  # just some of the tour's shots

The scale (to check in the expert review, docs/references.md) is nava.py's: on G, G, A, B♭,
C, D, E-koron (~850 cents), F. Each shot of the tour gets a pair of drone notes, a few ney
notes and a level; they change at the video's cuts. Synthesized, so it's ours to share.
"""

from __future__ import annotations

import argparse
import os
import sys
import wave

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nava import SR, hz, reverb, santur  # noqa: E402

# Per shot: drone degrees (0 = G3; negative = below), ney notes (degree, start in the shot as
# a fraction, length in seconds), santur strokes (degree, start fraction), and a level.
SHOTS = [
    # The court at dawn: the tonic and its fifth, a single rising ney note.
    {"drone": (0, 4), "ney": [(7, 0.15, 4.5)], "santur": [(14, 0.7)], "level": 0.5},
    # The hall's glass from the court: the koron enters, colouring the drone.
    {"drone": (0, 5), "ney": [(9, 0.1, 2.5), (11, 0.5, 2.8)], "santur": [(16, 0.3)], "level": 0.6},
    # The Glass Hall: a swell, the ney climbing through the koron.
    {
        "drone": (0, 4),
        "ney": [(11, 0.05, 2.6), (12, 0.35, 2.4), (11, 0.65, 3.0)],
        "santur": [(14, 0.2), (18, 0.55), (16, 0.85)],
        "level": 0.85,
    },
    # The muqarnas niche: suspended, the fourth over the tonic.
    {"drone": (0, 3), "ney": [(10, 0.2, 3.5)], "santur": [(17, 0.5)], "level": 0.6},
    # The hall in winter: low and cold, the F below.
    {"drone": (-1, 3), "ney": [(8, 0.2, 3.2), (7, 0.6, 2.6)], "santur": [], "level": 0.5},
    # The vaults: lifting again.
    {
        "drone": (0, 4),
        "ney": [(11, 0.15, 2.4), (14, 0.5, 3.0)],
        "santur": [(18, 0.4)],
        "level": 0.7,
    },
    # The iwan: warm afternoon, the fifth and the koron sixth.
    {
        "drone": (4, 5),
        "ney": [(11, 0.1, 3.0), (12, 0.55, 2.6)],
        "santur": [(16, 0.3), (19, 0.75)],
        "level": 0.75,
    },
    # Under the iwan: the muqarnas overhead, shimmering.
    {
        "drone": (4, 7),
        "ney": [(14, 0.2, 3.4)],
        "santur": [(18, 0.15), (21, 0.45), (19, 0.75)],
        "level": 0.7,
    },
    # The dome chamber: high and wide.
    {"drone": (0, 7), "ney": [(14, 0.1, 2.6), (13, 0.5, 2.6)], "santur": [(21, 0.6)], "level": 0.8},
    # The hammam's oculi: the peak, stars of light.
    {
        "drone": (0, 4),
        "ney": [(16, 0.15, 3.2)],
        "santur": [(21, 0.1), (23, 0.35), (25, 0.6), (21, 0.85)],
        "level": 0.9,
    },
    # The hammam: dark and low, almost nothing.
    {"drone": (-3, 0), "ney": [(7, 0.3, 3.5)], "santur": [], "level": 0.45},
    # The court at evening: home to the tonic.
    {
        "drone": (0, 4),
        "ney": [(9, 0.05, 2.0), (8, 0.35, 2.0), (7, 0.6, 3.0)],
        "santur": [(14, 0.75)],
        "level": 0.55,
    },
]


def pad(degrees, start: float, end: float, total: int, level: float, rng) -> np.ndarray:
    """A drone on two notes, each a pair of slightly detuned sines with a soft octave, faded
    in and out over 3 s either side of the shot so neighbouring shots crossfade."""
    out = np.zeros(total)
    a = max(0, int((start - 3) * SR))
    b = min(total, int((end + 3) * SR))
    t = np.arange(b - a) / SR
    env = np.clip(t / 3.0, 0, 1) * np.clip((b - a) / SR - t, 0, 3.0) / 3.0
    for d in degrees:
        f = hz(d) / 2  # an octave down: the floor of the sound
        for detune in (-3.0, 3.0):
            g = f * 2 ** (detune / 1200)
            out[a:b] += np.sin(2 * np.pi * g * t + rng.uniform(0, 6.28)) * env
            out[a:b] += 0.25 * np.sin(4 * np.pi * g * t + rng.uniform(0, 6.28)) * env
    swell = 0.8 + 0.2 * np.sin(2 * np.pi * np.arange(total) / SR / 9.0)  # slow breathing
    return out * swell * level * 0.12


def ney(degree: int, seconds: float, level: float, from_degree: int | None, rng) -> np.ndarray:
    """A breathy reed-flute note: a few soft partials gliding in from the last note, slow
    vibrato fading in, and band-limited breath noise around the pitch."""
    n = int((seconds + 1.5) * SR)
    t = np.arange(n) / SR
    f1 = hz(degree)
    f0 = hz(from_degree) if from_degree is not None else f1
    glide = np.clip(t / 0.35, 0, 1)
    glide = glide * glide * (3 - 2 * glide)  # smoothstep
    vib = 1 + (2 ** (7 / 1200) - 1) * np.sin(2 * np.pi * 5.2 * t) * np.clip((t - 0.6) / 1.0, 0, 1)
    f = (f0 + (f1 - f0) * glide) * vib
    phase = 2 * np.pi * np.cumsum(f) / SR
    tone = np.sin(phase) + 0.32 * np.sin(2 * phase) + 0.1 * np.sin(3 * phase)
    noise = rng.normal(0, 1, n)
    spec = np.fft.rfft(noise)
    freqs = np.fft.rfftfreq(n, 1 / SR)
    spec *= np.exp(-(((freqs - f1 * 1.5) / (f1 * 0.9)) ** 2))  # breath around the note
    breath = np.fft.irfft(spec, n)
    breath /= max(1e-9, np.abs(breath).max())
    env = np.clip(t / 0.7, 0, 1) * np.clip((seconds + 1.5 - t) / 1.4, 0, 1)
    return (tone * 0.8 + breath * 0.35) * env * level * 0.22


def render(cuts: list[float], shots: list[dict] = SHOTS, seed: int = 11) -> np.ndarray:
    rng = np.random.default_rng(seed)
    total = int((cuts[-1] + 6) * SR)
    out = np.zeros(total)
    starts = [0.0, *cuts[:-1]]
    last = None
    for shot, start, end in zip(shots, starts, cuts, strict=True):
        length = end - start
        out += pad(shot["drone"], start, end, total, shot["level"], rng)
        for degree, at, seconds in shot["ney"]:
            note = ney(degree, seconds, shot["level"], last, rng)
            i = int((start + at * length) * SR)
            j = min(total, i + note.size)
            out[i:j] += note[: j - i]
            last = degree
        for degree, at in shot["santur"]:
            note = santur(hz(degree), 5.0, 0.16 * shot["level"], rng)
            i = int((start + at * length) * SR)
            j = min(total, i + note.size)
            out[i:j] += note[: j - i]
    return out


def haze(stereo: np.ndarray, seconds: float = 7.0, wet: float = 0.45, seed: int = 3) -> np.ndarray:
    """A long, soft tail: exponentially decaying noise, darker as it fades, convolved."""
    rng = np.random.default_rng(seed)
    n = int(seconds * SR)
    t = np.arange(n) / SR
    tail = rng.normal(0, 1, (n, 2)) * np.exp(-t / (seconds / 6.9))[:, None]
    spec = np.fft.rfft(tail, axis=0)
    freqs = np.fft.rfftfreq(n, 1 / SR)
    spec *= (1 / (1 + (freqs / 2500.0) ** 2))[:, None]  # soften the highs
    tail = np.fft.irfft(spec, n, axis=0)
    m = stereo.shape[0] + n
    out = np.stack(
        [
            np.fft.irfft(np.fft.rfft(stereo[:, c], m) * np.fft.rfft(tail[:, c], m), m)[
                : stereo.shape[0]
            ]
            for c in range(2)
        ],
        axis=1,
    )
    out /= max(1e-9, np.abs(out).max())
    dry = stereo / max(1e-9, np.abs(stereo).max())
    return (1 - wet) * dry + wet * out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--cuts", default="7,13,22,28,35,41,48,54,61,67,74,81")
    ap.add_argument("--shots", help="score only these tour shots (indices), e.g. 2,4,6,8,9")
    args = ap.parse_args()
    cuts = [float(c) for c in args.cuts.split(",")]
    shots = [SHOTS[int(i)] for i in args.shots.split(",")] if args.shots else SHOTS
    stereo = haze(reverb(render(cuts, shots), args.ir, wet=0.5))
    total = int(cuts[-1] * SR)
    stereo = stereo[:total]
    fade = np.ones(total)
    fade[: 2 * SR] = np.linspace(0, 1, 2 * SR)
    fade[-6 * SR :] = np.linspace(1, 0, 6 * SR)
    stereo = stereo * fade[:, None]
    stereo *= 0.8 / np.abs(stereo).max()
    with wave.open(args.out, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((stereo * 32767).astype(np.int16).tobytes())
    print("wrote", args.out, f"{total / SR:.1f} s")


if __name__ == "__main__":
    main()
