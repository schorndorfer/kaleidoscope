"""Instruments and modes for any world: pitches as cents above a tonic, and synthesized
plucked and struck strings that sound them exactly, microtones included.

A mode is its degrees' offsets in cents above the tonic within an octave (Western equal
temperament is 100 cents a semitone; a world's own intervals are whatever it says). A pitch
is the tonic times 2^(cents / 1200), so a mode plays at any tuning.

Two string models:

- ``pluck``: the Karplus–Strong algorithm, a burst of noise recirculating through a delay
  line one period long, a gentle low-pass in the loop so the highs die first, as on a real
  string. A delay of whole samples tunes only in steps (at 48 kHz near 400 Hz they are about
  14 cents apart, too coarse for a quarter tone), so the fraction of a sample left over is
  made up by a first-order all-pass filter in the loop, which delays without colouring.
  Where along the string it's plucked (a comb on the burst) and how soft the plectrum is
  (a low-pass on the burst) shape the timbre; two courses a hair apart in tuning beat
  gently, as paired strings do.
- ``strike``: a hammered metal string as a sum of slightly stretched partials (a stiff wire
  is inharmonic), the higher dying faster, paired strings a little apart, and a short
  bright strike. Every partial is set to its exact frequency, so it tunes perfectly.

And a drum:

- ``drum``: a frame drum's skin as an ideal circular membrane, its modes at the ratios of
  the Bessel zeros, struck in the middle (the round modes ring: a low *dum*) or near the rim
  (all of them, dying sooner: a bright *tak*); the tension falling back after the blow bends
  the pitch down a little; rings or jingles in the frame (as a daf has) shimmer over it as
  quickly dying inharmonic partials and a short rattle of noise.

Synthesized only: no samples of real instruments.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

SAMPLE_RATE = 48000


@dataclass(frozen=True)
class Mode:
    """A mode: its degrees' cents above the tonic, ascending, within the octave."""

    name: str
    cents: tuple[float, ...]

    def pitch(self, tonic_hz: float, degree: int) -> float:
        """The frequency of ``degree`` (0 the tonic; past the last degree, the next octave)."""
        octave, step = divmod(degree, len(self.cents))
        return tonic_hz * 2 ** (octave + self.cents[step] / 1200.0)


@dataclass(frozen=True)
class Pluck:
    """A plucked string's character."""

    decay: float = 0.996  # how much of the wave survives each trip round the loop
    brightness: float = 0.5  # 0 a soft fingertip, 1 a hard plectrum
    position: float = 0.15  # where along the string it's plucked (fraction from the bridge)
    detune: float = 3.0  # cents between the paired courses (0: a single string)
    body: tuple[tuple[float, float], ...] = ()  # (Hz, gain) resonances of the body


@dataclass(frozen=True)
class Strike:
    """A struck (hammered) string's character."""

    partials: int = 9
    stretch: float = 0.0004  # inharmonicity: partial k at k·(1 + stretch·k²) times the fundamental
    decay: float = 0.9  # per second, for the fundamental
    decay_per_partial: float = 1.4  # per second, added for each higher partial
    detune: float = 2.5  # cents each side for the paired strings
    strike: float = 0.6  # loudness of the hammer's noise


@dataclass(frozen=True)
class Membrane:
    """A frame drum's character."""

    fundamental: float = 62.0  # Hz, the skin's lowest mode
    decay: float = 4.0  # per second, for the lowest mode
    decay_per_mode: float = 2.5  # per second, added for each step up the modes
    jingles: float = 0.3  # loudness of the rings in the frame
    glide: float = 0.05  # fraction the pitch falls as the skin's tension settles


# An ideal circular membrane's modes: frequency over the lowest's (Bessel-function zeros
# j_mn / j_01), and whether the mode is round (m = 0: struck in the middle, these ring).
MEMBRANE_MODES = (
    (1.000, True), (1.594, False), (2.136, False), (2.296, True), (2.653, False),
    (2.918, False), (3.156, False), (3.501, False), (3.600, True),
)  # fmt: skip


def drum(
    seconds: float,
    voice: Membrane = Membrane(),
    stroke: str = "dum",
    seed: int = 0,
    sample_rate: int = SAMPLE_RATE,
) -> np.ndarray:
    """One stroke on a frame drum, ``seconds`` long, peak 1: ``dum`` (the middle of the
    skin) or ``tak`` (near the rim)."""
    rng = np.random.default_rng(seed)
    n = int(seconds * sample_rate)
    t = np.arange(n) / sample_rate
    rim = stroke == "tak"
    glide = 1 - voice.glide * (1 - np.exp(-t * 18.0))  # the pitch settles after the blow
    out = np.zeros(n)
    for k, (ratio, round_) in enumerate(MEMBRANE_MODES):
        weight = (1.0 if round_ else 0.12) if not rim else (0.5 if round_ else 0.7) / (1 + 0.25 * k)
        rate = (voice.decay + voice.decay_per_mode * k) * (2.2 if rim else 1.0)
        phase = 2 * np.pi * np.cumsum(voice.fundamental * ratio * glide) / sample_rate
        out += weight * np.exp(-rate * t) * np.sin(phase + rng.uniform(0, 2 * np.pi))
    # The blow itself: a short thud of low noise.
    thud = rng.standard_normal(n) * np.exp(-t * (90.0 if rim else 45.0))
    out += (0.35 if rim else 0.25) * np.convolve(thud, np.ones(24) / 24, mode="same")
    # The rings: high inharmonic partials, each starting a few milliseconds late, dying fast,
    # and a rattle of bright noise.
    rings = np.zeros(n)
    for _ in range(14):
        f = rng.uniform(2500.0, 8500.0)
        start = int(rng.uniform(0.0, 0.018) * sample_rate)
        tt = t[: n - start]
        rings[start:] += (
            rng.uniform(0.3, 1.0)
            * np.exp(-tt * rng.uniform(9.0, 22.0))
            * np.sin(2 * np.pi * f * tt)
        )
    rattle = rng.standard_normal(n) * np.exp(-t * 30.0)
    rattle -= np.convolve(rattle, np.ones(6) / 6, mode="same")  # keep the highs
    out += voice.jingles * (1.6 if rim else 1.0) * (rings / 14 + 0.6 * rattle)
    return out / max(1e-9, np.abs(out).max())


def pluck(
    freq: float,
    seconds: float,
    voice: Pluck = Pluck(),
    seed: int = 0,
    sample_rate: int = SAMPLE_RATE,
) -> np.ndarray:
    """A plucked note at exactly ``freq`` Hz, ``seconds`` long, peak 1."""
    rng = np.random.default_rng(seed)
    n = int(seconds * sample_rate)
    courses = (-voice.detune / 2, voice.detune / 2) if voice.detune else (0.0,)
    out = np.zeros(n)
    for c in courses:
        out += _karplus_strong(freq * 2 ** (c / 1200), n, voice, rng, sample_rate)
    for hz, gain in voice.body:
        out += gain * _resonate(out, hz, 8.0, sample_rate)
    return out / max(1e-9, np.abs(out).max())


def _karplus_strong(
    freq: float, n: int, voice: Pluck, rng: np.random.Generator, sample_rate: int
) -> np.ndarray:
    # The loop: the delay line, the averaging low-pass (half a sample of delay) and the
    # all-pass make up one period exactly.
    period = sample_rate / freq
    length = int(math.floor(period - 0.5 - 0.1))  # leave the all-pass a fraction in (0.1, 1.1)
    frac = period - 0.5 - length
    a = (1 - frac) / (1 + frac)  # first-order all-pass with that delay at low frequencies
    burst = rng.uniform(-1, 1, length)
    # A soft plectrum takes the edge off the burst; plucking near the bridge (a comb) keeps
    # the higher partials.
    soft = 1 - voice.brightness
    for _ in range(int(round(soft * 4))):
        burst = 0.5 * (burst + np.roll(burst, 1))
    p = max(1, int(round(voice.position * length)))
    burst = burst - np.roll(burst, p)
    burst -= burst.mean()
    line = burst.copy()
    out = np.empty(n)
    ap_x = ap_y = 0.0
    prev = 0.0
    i = 0
    for k in range(n):
        x = line[i]
        out[k] = x
        lp = voice.decay * 0.5 * (x + prev)  # the string's losses, highs most
        prev = x
        y = a * lp + ap_x - a * ap_y  # the all-pass: the fraction of a sample
        ap_x, ap_y = lp, y
        line[i] = y
        i = (i + 1) % length
    return out


def _resonate(x: np.ndarray, hz: float, q: float, sample_rate: int) -> np.ndarray:
    """A two-pole resonator (a body mode) at ``hz`` with quality ``q``."""
    w = 2 * math.pi * hz / sample_rate
    r = math.exp(-w / (2 * q))
    b1, b2 = 2 * r * math.cos(w), -r * r
    y = np.zeros_like(x)
    y1 = y2 = 0.0
    for k, v in enumerate(x):
        y0 = (1 - r) * v + b1 * y1 + b2 * y2
        y[k] = y0
        y2, y1 = y1, y0
    return y


def strike(
    freq: float,
    seconds: float,
    voice: Strike = Strike(),
    seed: int = 0,
    sample_rate: int = SAMPLE_RATE,
) -> np.ndarray:
    """A struck note at ``freq`` Hz (its fundamental exactly), ``seconds`` long, peak 1."""
    rng = np.random.default_rng(seed)
    n = int(seconds * sample_rate)
    t = np.arange(n) / sample_rate
    out = np.zeros(n)
    for k in range(1, voice.partials + 1):
        f = freq * k * (1 + voice.stretch * (k * k - 1))  # the fundamental stays exact
        if f > sample_rate / 2.2:
            break
        amp = 1.0 / k**1.1
        decay = voice.decay + voice.decay_per_partial * (k - 1)
        for d in (-voice.detune, voice.detune) if voice.detune else (0.0,):
            phase = rng.uniform(0, 2 * math.pi)
            out += amp * np.exp(-decay * t) * np.sin(2 * math.pi * f * 2 ** (d / 1200) * t + phase)
    hit = min(n, int(0.005 * sample_rate))
    out[:hit] += rng.uniform(-1, 1, hit) * np.linspace(voice.strike, 0, hit)
    attack = min(n, int(0.002 * sample_rate))
    out[:attack] *= np.linspace(0, 1, attack)
    return out / max(1e-9, np.abs(out).max())


def phrase(
    mode: Mode,
    tonic_hz: float,
    notes: list[tuple[int, float]],
    play,
    ring: float = 1.5,
    sample_rate: int = SAMPLE_RATE,
) -> np.ndarray:
    """Notes (degree, start in seconds) of ``mode`` on ``tonic_hz``, each played by
    ``play(freq, seconds, seed)`` and left to ring ``ring`` seconds; peak 0.9."""
    end = max(s for _, s in notes) + ring
    out = np.zeros(int(end * sample_rate) + 1)
    for i, (degree, start) in enumerate(notes):
        note = play(mode.pitch(tonic_hz, degree), ring, i)
        k = int(start * sample_rate)
        out[k : k + note.size] += note[: out.size - k]
    return 0.9 * out / max(1e-9, np.abs(out).max())


def measured_pitch(samples: np.ndarray, sample_rate: int = SAMPLE_RATE, near: float = 0.0) -> float:
    """The strongest spectral peak's frequency (Hz), refined between bins; within ±25 % of
    ``near`` when given (to pick the fundamental). For checking that notes are in tune."""
    windowed = samples * np.hanning(samples.size)
    spectrum = np.abs(np.fft.rfft(windowed, n=samples.size * 4))
    freqs = np.fft.rfftfreq(samples.size * 4, 1 / sample_rate)
    if near:
        spectrum = np.where(np.abs(freqs - near) < 0.25 * near, spectrum, 0)
    k = int(np.argmax(spectrum))
    a, b, c = np.log(spectrum[k - 1 : k + 2] + 1e-12)
    shift = 0.5 * (a - c) / (a - 2 * b + c)  # parabolic interpolation of the log peak
    return float(freqs[k] + shift * (freqs[1] - freqs[0]))
