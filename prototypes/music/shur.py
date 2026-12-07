"""A one-minute original piece in dastgāh Shur for the film of the one-minute tour
(godot/tours/minute.json): a setār, then a santur, on the core's synthesized instruments
(core/music.py, persia/dastgah.py), each shot's music heard in that room's own reverb.

    uv run python prototypes/music/shur.py \\
        --acoustics web/public/assets/persia/acoustics \\
        --ambience web/public/assets/persia/ambience --out shur.wav

The shape follows the tour, phrases ending on its cuts:

- the court at dawn: the setār opens (darāmad), round the tonic, low and slow;
- the Glass Hall and its muqarnas niche: phrases climbing through the koron's colour;
- the hall in winter: quiet, down to the F below and home;
- the iwan and under it: the santur takes over, a rhythmic passage over the tonic
  (chahārmezrāb-like);
- the dome: the setār high and sustained, a few santur notes ringing over it;
- the hammam's oculi: sparse, high santur notes, like the stars of light;
- the court at evening: the descent home to the tonic (forud).

Each section is convolved with the impulse response the core computed for the room it's
seen in (the court's short open answer, the hall's, the dome's long tail, the hammam's), and
the court's fountain and birds sit quietly under the outdoor shots. The scale is Shur on G as
the core gives it (G, A-koron, B♭, C, D, E♭, F); ours, not sourced, to check in the expert
review (docs/references.md). The phrases are imitations of the forms named, not
transcriptions. Synthesized, so it's ours to share.
"""

from __future__ import annotations

import argparse
import wave
from functools import cache
from pathlib import Path

import numpy as np

from persian_light.core.music import SAMPLE_RATE as SR
from persian_light.core.music import pluck, strike
from persian_light.persia.dastgah import MODES, SANTUR, SETAR, TONICS_HZ

SHUR, TONIC = MODES["shur"]
G3 = TONICS_HZ[TONIC]
CUTS = [7, 15, 21, 27, 33, 39, 46, 52, 60]  # the tour's shot ends, seconds
# The room each shot is seen in, for its impulse response (acoustics/).
ROOMS = ["court", "hall", "hall", "hall", "iwan", "iwan", "dome", "hammam", "court"]
OUTDOORS = {0, 4, 5, 8}  # shots under the open sky: the fountain and birds beneath
SHOT_GAIN = {3: 0.55}  # the hall in winter, quietly (its sustained notes sum up loud)


def hz(degree: int) -> float:
    """Shur on G3: 0 = G3, 7 = G4, −1 the F below."""
    return SHUR.pitch(G3, degree)


@cache
def setar(degree: int, seed: int) -> np.ndarray:
    return pluck(hz(degree), 1.8, SETAR, seed)


@cache
def santur(degree: int, seed: int) -> np.ndarray:
    return strike(hz(degree), 2.2, SANTUR, seed)


def tremolo(
    note, degree: int, seconds: float, rate: float
) -> list[tuple[float, np.ndarray, float]]:
    """A sustained note as the instruments make one: struck or plucked again and again,
    alternating a little in strength, the last left to ring."""
    out, t, k = [], 0.0, 0
    while t < seconds:
        out.append((t, note(degree, k % 4), 0.75 if k % 2 else 0.9))
        t += 1 / rate
        k += 1
    return out


# A phrase: (degree, seconds, kind): "n" a note, "t" a sustained (tremolo) note, "g" a grace
# note before the next, "." a rest. Each section: (instrument, phrase).
SETAR_PHRASES = {
    # The court at dawn: round the tonic.
    0: [(0, 1.5, "t"), (1, 0.5, "n"), (2, 0.5, "n"), (1, 0.7, "n"), (0, 2.4, "t"), (0, 1.0, ".")],
    # The Glass Hall: climbing to the fourth and fifth, the koron's colour on the way.
    1: [
        (1, 0.5, "n"),
        (2, 0.5, "n"),
        (3, 1.6, "t"),
        (2, 0.5, "n"),
        (3, 0.3, "g"),
        (4, 1.5, "t"),
        (3, 0.6, "n"),
        (2, 0.6, "n"),
        (1, 1.4, "n"),
    ],  # fmt: skip
    # The muqarnas niche: down from the octave.
    2: [
        (7, 1.4, "t"),
        (6, 0.5, "n"),
        (5, 0.5, "n"),
        (4, 0.6, "n"),
        (5, 0.4, "n"),
        (4, 0.5, "n"),
        (3, 1.6, "n"),
    ],  # fmt: skip
    # The hall in winter: low and quiet, to the F below and home.
    3: [(2, 0.7, "n"), (1, 0.7, "n"), (0, 1.5, "t"), (-1, 0.9, "n"), (0, 2.0, "t")],
    # The dome: high and sustained.
    6: [(7, 2.0, "t"), (8, 0.6, "n"), (7, 0.6, "n"), (6, 1.0, "n"), (8, 0.3, "g"), (7, 2.2, "t")],
    # The court at evening: the descent home.
    8: [(4, 0.8, "n"), (3, 0.7, "n"), (2, 0.7, "n"), (1, 0.9, "n"), (0, 4.2, "t")],
}
# The hammam's oculi, and over the dome: single santur notes ringing high.
SANTUR_BELLS = {
    6: [(1.2, 14), (3.6, 11), (5.6, 14)],
    7: [(0.3, 14), (1.8, 12), (3.2, 16), (4.6, 14)],
}


def chaharmezrab(seconds: float) -> list[tuple[float, int, float]]:
    """A rhythmic passage: a melody climbing and turning over the tonic, the tonic struck
    between its notes, growing a little louder, easing at the end."""
    melody = [2, 3, 4, 3, 4, 5, 4, 5, 7, 5, 4, 3, 4, 5, 6, 7, 6, 5, 4, 3, 2, 3, 4, 3, 2, 1, 2, 1, 0]
    step = 0.17
    out, t, i = [], 0.0, 0
    while t < seconds - 0.6:
        swell = 0.75 + 0.25 * np.sin(np.pi * min(t / seconds, 1.0))
        if i % 2 == 0:
            out.append((t, melody[(i // 2) % len(melody)], 0.6 * swell))
        else:
            out.append((t, 0, 0.32 * swell))  # the tonic between
        t += step
        i += 1
    return out


def render_sections(total: float) -> dict[str, np.ndarray]:
    """Each room's dry music (its sections only), as mono tracks the length of the film."""
    n = int((total + 4) * SR)
    tracks = {room: np.zeros(n) for room in set(ROOMS)}
    starts = [0.0, *CUTS[:-1]]

    def place(room: str, t: float, sound: np.ndarray, loud: float) -> None:
        i = int(t * SR)
        end = min(n, i + sound.size)
        tracks[room][i:end] += loud * sound[: end - i]

    for shot, phrase in SETAR_PHRASES.items():
        room, start, end = ROOMS[shot], starts[shot], CUTS[shot]
        gain = SHOT_GAIN.get(shot, 1.0)
        length = sum(d for _, d, _ in phrase)
        scale = min(1.0, (end - start - 0.3) / length)  # fit the phrase to its shot
        t = start + 0.15
        for degree, dur, kind in phrase:
            dur *= scale
            if kind == "t":
                for dt, s, loud in tremolo(setar, degree, dur, 9.0):
                    place(room, t + dt, s, 0.5 * loud * gain)
            elif kind != ".":
                place(
                    room, t, setar(degree, int(t * 10) % 4), (0.3 if kind == "g" else 0.55) * gain
                )
            t += dur
    # The iwan and its hood: one passage across both shots.
    for dt, degree, loud in chaharmezrab(CUTS[5] - CUTS[3]):
        place("iwan", CUTS[3] + 0.1 + dt, santur(degree, int(dt * 10) % 4), loud)
    for shot, bells in SANTUR_BELLS.items():
        for dt, degree in bells:
            place(ROOMS[shot], starts[shot] + dt, santur(degree, degree % 4), 0.4)
    # The court's last note: the santur's octave joins the setār's tonic.
    place("court", CUTS[7] + 3.4, santur(7, 1), 0.35)
    return tracks


def read_wav(path: Path) -> np.ndarray:
    """Samples as floats, shape (n, channels)."""
    with wave.open(str(path)) as w:
        assert w.getframerate() == SR, (path, w.getframerate())
        raw = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
        return raw.reshape(-1, w.getnchannels()).astype(float) / 32768.0


def convolve(dry: np.ndarray, ir: np.ndarray) -> np.ndarray:
    """A mono track through a stereo impulse response (FFT convolution), cut to its length."""
    m = dry.size + ir.shape[0]
    spec = np.fft.rfft(dry, m)
    return np.stack(
        [np.fft.irfft(spec * np.fft.rfft(ir[:, c], m), m)[: dry.size] for c in range(2)], axis=1
    )


def render(acoustics: Path, ambience: Path, total: float = CUTS[-1]) -> np.ndarray:
    tracks = render_sections(total)
    peak = max(np.abs(t).max() for t in tracks.values())
    mix = np.zeros((next(iter(tracks.values())).size, 2))
    for room, dry in tracks.items():
        # The hall's is the space's own (the build shares it rather than writing a copy).
        name = "nasir-al-mulk-ir.wav" if room == "hall" else f"nasir-al-mulk-{room}-ir.wav"
        ir = read_wav(acoustics / name)
        ir /= np.sqrt((ir**2).sum() / 2)  # equal energy: each room as loud, its own colour
        wet = convolve(dry / peak, ir)
        mix += 0.8 * np.stack([dry, dry], axis=1) / peak + 0.35 * wet
    # A soft drone of the tonic and fifth, breathing slowly.
    tt = np.arange(mix.shape[0]) / SR
    drone = sum(
        a * np.sin(2 * np.pi * f * tt) * (0.7 + 0.3 * np.sin(2 * np.pi * tt / p))
        for f, a, p in ((G3 / 2, 0.045, 11.0), (hz(4) / 2, 0.025, 13.0))
    )
    mix += (drone * np.clip(tt / 4.0, 0, 1))[:, None]
    # The court's fountain and birds, quietly, under the outdoor shots (faded at the cuts).
    fountain = read_wav(ambience / "fountain.wav")[:, 0]
    birds = read_wav(ambience / "birds.wav")[:, 0]
    starts = [0.0, *CUTS[:-1]]
    bed = np.zeros(mix.shape[0])
    for shot in OUTDOORS:
        a, b = int(starts[shot] * SR), int(CUTS[shot] * SR)
        k = np.arange(b - a)
        env = np.clip(k / (0.8 * SR), 0, 1) * np.clip((b - a - k) / (0.8 * SR), 0, 1)
        bed[a:b] += env * (0.06 * np.resize(fountain, b - a) + 0.05 * np.resize(birds, b - a))
    mix += bed[:, None]
    mix = mix[: int(total * SR)]
    fade = np.ones(mix.shape[0])
    fade[: SR // 2] = np.linspace(0, 1, SR // 2)
    fade[-3 * SR :] = np.linspace(1, 0, 3 * SR)
    mix *= fade[:, None]
    return 0.89 * mix / np.abs(mix).max()  # about −1 dBFS at the peak


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--acoustics", type=Path, required=True)
    ap.add_argument("--ambience", type=Path, required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    stereo = render(args.acoustics, args.ambience)
    with wave.open(args.out, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((stereo * 32767).astype("<i2").tobytes())
    print("wrote", args.out, f"{stereo.shape[0] / SR:.1f} s")


if __name__ == "__main__":
    main()
