"""A two-minute piece in Homāyun for the glass film (pl-yd9, godot/tours/glass.json): solemn and
contemplative, setār, santur and daf on the core's synthesized instruments (core/music.py,
persia/dastgah.py), each shot's music heard in that room's own reverb, its phrases ending on
the film's cuts, where the kaleidoscope turns.

    uv run python prototypes/music/homayoun.py --tour godot/tours/glass.json \\
        --acoustics web/public/assets/persia/acoustics \\
        --ambience web/public/assets/persia/ambience --out homayoun.wav

The shape:

- darāmad (the court at dawn, first light in the hall): the setār alone, free, round the
  tonic, rising to the third;
- a measured section (the glass close and its light, the niche, the Darb-i Imam and Penrose
  windows, the drafting table): a slow 6/8, each shot a whole number of bars so every phrase
  ends on its cut; the daf's deep dum on each bar and a soft tak within it, the santur
  walking each shot's contour, the setār sustaining beneath;
- āvāz (the dome, the hammam's stars of light): the setār alone, unmetred, high then
  descending, single santur notes ringing like the eyes in the vaults;
- forud (winter light across the floor, the court at evening): the daf softly again, the
  descent home to the tonic, held to the end.

The scale is Homāyun on G as the core gives it (G, A-koron, B, C, D, E♭, F); ours, not
sourced, with the phrases imitations of these forms, not transcriptions: to check in the
expert review (docs/references.md). Synthesized, so it's ours to share.
"""

from __future__ import annotations

import argparse
import json
import sys
import wave
from functools import cache
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from shur import convolve, read_wav, tremolo  # noqa: E402

from persian_light.core.music import SAMPLE_RATE as SR  # noqa: E402
from persian_light.core.music import drum, pluck, strike  # noqa: E402
from persian_light.persia.dastgah import DAF, MODES, SANTUR, SETAR, TONICS_HZ  # noqa: E402

HOMAYUN, TONIC = MODES["homayoun"]
G3 = TONICS_HZ[TONIC]
# The room each shot is seen in, for its impulse response (acoustics/).
ROOMS = ["court", "hall", "hall", "hall", "hall", "hall", "hall", "hall", "dome", "hammam", "hammam", "hall", "court"]
OUTDOORS = {0, 12}  # under the open sky: the fountain and birds beneath, quietly
MEASURED = range(2, 8)  # shots in the slow 6/8
FORUD = range(11, 13)


def hz(degree: int) -> float:
    """Homāyun on G3: 0 = G3, 7 = G4, −1 the F below."""
    return HOMAYUN.pitch(G3, degree)


@cache
def setar(degree: int, seed: int) -> np.ndarray:
    return pluck(hz(degree), 2.4, SETAR, seed)


@cache
def santur(degree: int, seed: int) -> np.ndarray:
    return strike(hz(degree), 2.6, SANTUR, seed)


@cache
def daf(stroke: str, seed: int) -> np.ndarray:
    return drum(1.8 if stroke == "dum" else 0.8, DAF, stroke, seed)


# Free phrases: (degree, seconds, kind): "n" a note, "t" a sustained (tremolo) note, "g" a
# grace note, "." a rest. Fitted to their shots.
FREE = {
    # The court at dawn: round the tonic, low and slow.
    0: [(0, 2.2, "t"), (1, 0.9, "n"), (2, 0.9, "n"), (1, 0.7, "n"), (0, 2.6, "t"), (0, 0.7, ".")],
    # First light in the hall: rising to the third and fourth, back to the second.
    1: [
        (2, 0.8, "n"),
        (3, 0.8, "n"),
        (4, 2.0, "t"),
        (3, 0.7, "n"),
        (2, 0.7, "n"),
        (1, 0.3, "g"),
        (2, 1.8, "t"),
        (1, 0.9, "n"),
        (0, 1.8, "t"),
    ],  # fmt: skip
    # The dome: high and held, the octave and the koron above it.
    8: [(7, 2.6, "t"), (8, 0.9, "n"), (7, 0.9, "n"), (6, 1.1, "n"), (7, 3.0, "t")],
    # The stars of light: descending through the fifth.
    9: [(5, 2.2, "t"), (4, 1.0, "n"), (3, 1.0, "n"), (4, 3.2, "t"), (4, 1.2, ".")],
    # Stars on the floor: home to the tonic, quietly.
    10: [(2, 1.1, "n"), (1, 1.1, "n"), (0, 3.6, "t")],
}
# The hammam's eyes: single santur notes, high, from the shot's start (s, degree).
BELLS = {9: [(1.2, 14), (4.3, 12), (6.8, 14)], 10: [(0.6, 11), (3.4, 9)]}
# Measured shots: each bar's main note (one bar per entry).
CONTOURS = {
    2: [2, 3, 4],
    3: [4, 5, 4, 3],
    4: [3, 2, 1],
    5: [4, 5, 6, 7],
    6: [7, 6, 5, 4],
    7: [3, 2, 1, 0],
    11: [4, 3, 2, 1],
    12: [2, 1, 0, 0],
}


def render_sections(cuts: list[float], total: float) -> dict[str, np.ndarray]:
    n = int((total + 4) * SR)
    tracks = {room: np.zeros(n) for room in set(ROOMS)}
    starts = [0.0, *cuts[:-1]]

    def place(room: str, t: float, sound: np.ndarray, loud: float) -> None:
        i = int(t * SR)
        end = min(n, i + sound.size)
        if end > i:
            tracks[room][i:end] += loud * sound[: end - i]

    for shot, phrase in FREE.items():
        room, start, end = ROOMS[shot], starts[shot], cuts[shot]
        length = sum(d for _, d, _ in phrase)
        scale = (end - start - 0.4) / length  # fit the phrase to its shot
        t = start + 0.2
        for degree, dur, kind in phrase:
            dur *= scale
            if kind == "t":
                for dt, s, loud in tremolo(setar, degree, dur, 7.0):
                    place(room, t + dt, s, 0.45 * loud)
            elif kind != ".":
                place(room, t, setar(degree, int(t * 10) % 4), 0.28 if kind == "g" else 0.5)
            t += dur
    for shot, bells in BELLS.items():
        for dt, degree in bells:
            place(ROOMS[shot], starts[shot] + dt, santur(degree, degree % 4), 0.32)

    # The measured shots: a slow 6/8, each shot a whole number of bars.
    for shot in [*MEASURED, *FORUD]:
        room, start, end = ROOMS[shot], starts[shot], cuts[shot]
        bars = CONTOURS[shot]
        bar = (end - start) / len(bars)
        eighth = bar / 6
        soft = 0.6 if shot in FORUD else 1.0
        last_shot = shot == FORUD[-1]
        for b, main in enumerate(bars):
            t0 = start + b * bar
            nxt = bars[b + 1] if b + 1 < len(bars) else main
            # The daf: dum on the bar, a soft tak on its fourth eighth; the last bar of each
            # shot leans into the cut with a second dum.
            if not (last_shot and b >= 2):
                place(room, t0, daf("dum", b % 4), 0.55 * soft)
                place(room, t0 + 3 * eighth, daf("tak", (b + 1) % 4), 0.2 * soft)
                if b == len(bars) - 1 and not last_shot:
                    place(room, t0 + 4.5 * eighth, daf("dum", 3), 0.32 * soft)
            # The santur: the main note, a neighbour, the main again, a step toward the next.
            step = 1 if nxt > main else -1 if nxt < main else 1
            for e, degree, loud in ((0, main, 0.36), (2, main + 1, 0.22), (3, main, 0.3), (5, main + step, 0.2)):
                if last_shot and b == len(bars) - 1 and e > 0:
                    break
                place(room, t0 + e * eighth, santur(degree, (b + e) % 4), loud * (0.85 if shot in FORUD else 1.0))
            # The setār beneath: a sustained note an octave down every other bar.
            if b % 2 == 0:
                for dt, s, loud in tremolo(setar, main - 7, min(bar * 1.6, end - t0 - 0.2), 6.0):
                    place(room, t0 + dt, s, 0.26 * loud)
    # The end: the tonic held, setār and santur, over the court at evening.
    final = cuts[-1] - 6.5
    for dt, s, loud in tremolo(setar, 0, 5.0, 6.0):
        place("court", final + dt, s, 0.4 * loud)
    place("court", final + 0.5, santur(7, 1), 0.3)
    place("court", final + 0.5, daf("dum", 0), 0.35)
    return tracks


def render(tour: Path, acoustics: Path, ambience: Path) -> np.ndarray:
    shots = json.load(open(tour))["shots"]
    assert len(shots) == len(ROOMS), "the piece follows the tour's 13 shots"
    cuts = list(np.cumsum([float(s["seconds"]) for s in shots]))
    total = cuts[-1]
    tracks = render_sections(cuts, total)
    peak = max(np.abs(t).max() for t in tracks.values())
    mix = np.zeros((next(iter(tracks.values())).size, 2))
    for room, dry in tracks.items():
        name = "nasir-al-mulk-ir.wav" if room == "hall" else f"nasir-al-mulk-{room}-ir.wav"
        ir = read_wav(acoustics / name)
        ir /= np.sqrt((ir**2).sum() / 2)
        wet = convolve(dry / peak, ir)
        mix += 0.7 * np.stack([dry, dry], axis=1) / peak + 0.45 * wet  # more room than the Shur
    # A soft drone of the tonic and fifth, breathing slowly.
    tt = np.arange(mix.shape[0]) / SR
    drone = sum(
        a * np.sin(2 * np.pi * f * tt) * (0.7 + 0.3 * np.sin(2 * np.pi * tt / p))
        for f, a, p in ((G3 / 2, 0.04, 13.0), (hz(4) / 2, 0.022, 17.0))
    )
    mix += (drone * np.clip(tt / 5.0, 0, 1))[:, None]
    fountain = read_wav(ambience / "fountain.wav")[:, 0]
    birds = read_wav(ambience / "birds.wav")[:, 0]
    starts = [0.0, *cuts[:-1]]
    bed = np.zeros(mix.shape[0])
    for shot in OUTDOORS:
        a, b = int(starts[shot] * SR), int(cuts[shot] * SR)
        k = np.arange(b - a)
        env = np.clip(k / (0.8 * SR), 0, 1) * np.clip((b - a - k) / (0.8 * SR), 0, 1)
        bed[a:b] += env * (0.05 * np.resize(fountain, b - a) + 0.04 * np.resize(birds, b - a))
    mix += bed[:, None]
    mix = mix[: int(total * SR)]
    fade = np.ones(mix.shape[0])
    fade[: SR // 2] = np.linspace(0, 1, SR // 2)
    fade[-4 * SR :] = np.linspace(1, 0, 4 * SR)
    mix *= fade[:, None]
    return 0.89 * mix / np.abs(mix).max()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tour", type=Path, required=True)
    ap.add_argument("--acoustics", type=Path, required=True)
    ap.add_argument("--ambience", type=Path, required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    stereo = render(args.tour, args.acoustics, args.ambience)
    with wave.open(args.out, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((stereo * 32767).astype("<i2").tobytes())
    print("wrote", args.out, f"{stereo.shape[0] / SR:.1f} s")


if __name__ == "__main__":
    main()
