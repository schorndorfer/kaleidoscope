"""Room acoustics from a layout: volume, surfaces by material, reverberation and an
impulse response that renderers can convolve sound with.

Reverberation time per octave band uses the classic diffuse-field formulas, with air
absorption ``4·m·V``:

- Sabine: ``T = 0.161·V / (Σ Sᵢ·αᵢ + 4·m·V)``
- Eyring: ``T = 0.161·V / (−S·ln(1 − ᾱ) + 4·m·V)``, better when absorption is high

The impulse response is the diffuse tail only: in each octave band, independent noise for
the left and right channels decaying at that band's rate (60 dB over T), after a pre-delay
of one mean free path (``4V/S``). Renderers play the direct sound themselves, positioned
in 3D, and send a copy through the impulse response for the room.

Absorption coefficients are typical published values (e.g. F. A. Everest and K. C.
Pohlmann, *Master Handbook of Acoustics*; M. Vorländer, *Auralization*). They're
approximate: good enough to hear the difference between a carpeted hall and a bare stone
dome, not to certify a concert hall.
"""

from __future__ import annotations

import math
import wave
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from shapely.geometry import Point, Polygon

from persian_light.core.layout import Layout

BANDS = (125, 250, 500, 1000, 2000, 4000)  # octave-band centre frequencies, Hz
SPEED_OF_SOUND = 343.0  # m/s, at 20 °C

# Absorption coefficient α per band (fraction of sound energy absorbed per reflection).
MATERIALS: dict[str, tuple[float, ...]] = {
    "stone": (0.01, 0.01, 0.01, 0.02, 0.02, 0.02),  # polished stone or glazed tile
    "marble": (0.01, 0.01, 0.01, 0.01, 0.02, 0.02),
    "plaster": (0.013, 0.015, 0.02, 0.03, 0.04, 0.05),  # lime plaster on masonry
    "glass": (0.35, 0.25, 0.18, 0.12, 0.07, 0.04),  # large panes: absorb low notes
    "carpet": (0.08, 0.24, 0.57, 0.69, 0.71, 0.73),  # heavy wool pile on stone
    "wood": (0.15, 0.11, 0.10, 0.07, 0.06, 0.07),
    "planting": (0.15, 0.25, 0.40, 0.55, 0.60, 0.60),  # soil and low plants
    "open": (1.0, 1.0, 1.0, 1.0, 1.0, 1.0),  # the open top of a courtyard: nothing returns
}

# Air absorption m (1/m, intensity) at 20 °C and 50 % relative humidity, from ISO 9613-1
# attenuation in dB/km divided by 10·log10(e)·1000.
AIR = tuple(db / 4343 for db in (0.4, 1.0, 1.9, 3.7, 9.7, 32.8))

# A niche is a recess; count its inner surface as its opening's area times this (a half
# cylinder's curved surface is π/2 times its flat cross-section).
NICHE_SURFACE_FACTOR = math.pi / 2


@dataclass(frozen=True)
class Acoustics:
    volume: float  # m³
    surfaces: dict[str, float]  # m² of each material
    sabine: tuple[float, ...]  # reverberation time per band, s
    eyring: tuple[float, ...]

    @property
    def area(self) -> float:
        return sum(self.surfaces.values())

    @property
    def mean_free_path(self) -> float:
        return 4 * self.volume / self.area

    def to_json(self) -> dict:
        return {
            "bands_hz": list(BANDS),
            "volume_m3": round(self.volume, 1),
            "surfaces_m2": {k: round(v, 1) for k, v in sorted(self.surfaces.items())},
            "rt60_sabine_s": [round(t, 2) for t in self.sabine],
            "rt60_eyring_s": [round(t, 2) for t in self.eyring],
            "mean_free_path_m": round(self.mean_free_path, 2),
        }


def reverb_times(volume: float, surfaces: dict[str, float]) -> tuple[tuple, tuple]:
    """(Sabine, Eyring) reverberation times per band for a volume and its surfaces."""
    total = sum(surfaces.values())
    sabine, eyring = [], []
    for b in range(len(BANDS)):
        absorption = sum(area * MATERIALS[m][b] for m, area in surfaces.items())
        air = 4 * AIR[b] * volume
        mean_alpha = absorption / total
        sabine.append(0.161 * volume / (absorption + air))
        eyring.append(0.161 * volume / (-total * math.log(1 - mean_alpha) + air))
    return tuple(sabine), tuple(eyring)


def room_acoustics(layout: Layout, samples: int = 16, rooms: set[str] | None = None) -> Acoustics:
    """Volume and surfaces of every room in a layout, by material, and their reverberation.

    Rooms are roofed by their vaults where they have a bay grid, by a flat ceiling at wall
    height otherwise; a courtyard's open top absorbs everything, as does a doorway to a room
    not counted with it (sound that leaves doesn't return); a shut door is wood. A courtyard
    isn't a closed room, so its reverberation is only a rough guide (sound escapes upward
    fastest).
    ``rooms`` limits it to those rooms: one reverb per space, in a layout of several.
    """
    surfaces: dict[str, float] = {}

    def add(material: str, area: float) -> None:
        surfaces[material] = surfaces.get(material, 0.0) + max(area, 0.0)

    volume = 0.0
    chosen = [r for r in layout.rooms if rooms is None or r.id in rooms]
    chosen_ids = {r.id for r in chosen}
    columns = [
        c for c in layout.all_columns() if any(r.polygon.contains(Point(c.center)) for r in chosen)
    ]
    for room in chosen:
        m = room.materials
        floor = room.polygon.area
        carpets = sum(
            c.width * c.length for c in layout.carpets if room.polygon.contains(Point(c.center))
        )
        beds = sum(
            b.width * b.length for b in layout.beds if room.polygon.contains(Point(b.center))
        )
        add(m["floor"], floor - carpets - beds)
        add("carpet", carpets)
        if beds:
            add("planting", beds)
        for i in range(len(room.walls())):
            wall = Polygon(room.wall_outline(i)).area
            for o in room.openings.get(i, ()):
                hole = o.polygon.area
                wall -= hole
                if o.kind in ("window", "opening"):  # an opening is another room's glass
                    add("glass", hole)
                elif o.kind == "door" and o.shut:
                    add("wood", hole)
                elif o.kind == "door" and o.to not in chosen_ids:
                    # Sound that leaves through it doesn't come back: a room taken alone loses
                    # it there, as through the open top of a court.
                    add("open", hole)
                elif o.kind == "niche":
                    add(m["walls"], hole * NICHE_SURFACE_FACTOR)
            add(m["walls"], wall)
        if room.bays is not None:
            ceiling, mean_height = _vault_area_and_mean_height(room.bays, samples)
        elif room.dome is not None:
            ceiling, mean_height = _dome_area_and_mean_height(room.dome, floor)
        else:
            ceiling, mean_height = floor, room.height
        add("open" if room.open_to_sky else m["ceiling"], ceiling)
        volume += floor * mean_height
    for c in columns:
        add(c.material, 2 * math.pi * c.radius * c.height)
        volume -= math.pi * c.radius**2 * c.height
    sabine, eyring = reverb_times(volume, surfaces)
    return Acoustics(volume, surfaces, sabine, eyring)


def _dome_area_and_mean_height(dome, floor: float) -> tuple[float, float]:
    """Roughly: the pendentives (taken as the floor outside the circle, steepened), the
    drum's wall, and the dome (an ellipsoidal cap); and the room's volume over its floor."""
    a, h, rise = dome.half, dome.drum_height, dome.dome_rise
    circle = math.pi * a * a
    area = (floor - circle) * 1.6 + 2 * math.pi * a * h + circle * (1 + (rise / a) ** 1.6)
    volume = floor * dome.spring + floor * a * 0.75 + circle * h + 2 / 3 * circle * rise
    return area, volume / floor


def _vault_area_and_mean_height(grid, n: int) -> tuple[float, float]:
    """Surface area of all the vaults, and their mean height over the floor."""
    area = 0.0
    weighted = 0.0
    floor = 0.0
    for x0, x1, z0, z1 in grid.bays():
        xs, zs = np.linspace(x0, x1, n + 1), np.linspace(z0, z1, n + 1)
        h = np.array([[grid.height(x, z) for x in xs] for z in zs])
        dx, dz = (x1 - x0) / n, (z1 - z0) / n
        gx = np.diff(h, axis=1)[:-1, :] / dx  # slope along x, per grid cell
        gz = np.diff(h, axis=0)[:, :-1] / dz
        area += float(np.sum(np.sqrt(1 + gx**2 + gz**2)) * dx * dz)
        cells = (h[:-1, :-1] + h[1:, :-1] + h[:-1, 1:] + h[1:, 1:]) / 4
        weighted += float(cells.sum()) * dx * dz
        floor += (x1 - x0) * (z1 - z0)
    return area, weighted / floor


def impulse_response(
    acoustics: Acoustics, sample_rate: int = 48000, max_seconds: float = 6.0, seed: int = 7
) -> np.ndarray:
    """A stereo diffuse-tail impulse response, shape (samples, 2), peak 0.9.

    Each octave band gets its own decay (Eyring times); band edges are raised-cosine
    crossovers in the frequency domain, so the bands sum back to flat noise.
    """
    rt = acoustics.eyring
    seconds = min(max(rt) * 1.1, max_seconds)
    predelay = acoustics.mean_free_path / SPEED_OF_SOUND
    n = int(sample_rate * (seconds + predelay))
    rng = np.random.default_rng(seed)
    t = np.arange(n) / sample_rate
    freqs = np.fft.rfftfreq(n, 1 / sample_rate)
    weights = _band_weights(freqs)
    out = np.zeros((n, 2))
    for ch in range(2):
        spectrum = np.fft.rfft(rng.standard_normal(n))
        for b, w in enumerate(weights):
            band = np.fft.irfft(spectrum * w, n)
            decay = np.exp(-6.908 * np.clip(t - predelay, 0, None) / rt[b])  # −60 dB at T
            out[:, ch] += band * decay * (t >= predelay)
    return 0.9 * out / np.abs(out).max()


def _band_weights(freqs: np.ndarray) -> list[np.ndarray]:
    """Octave-band weights that sum to 1 at every frequency (lowest and highest bands
    extend to 0 Hz and Nyquist)."""
    logf = np.log2(np.maximum(freqs, 1.0))
    edges = [math.log2(f) for f in BANDS]
    weights = []
    for i, c in enumerate(edges):
        w = np.ones_like(logf)
        if i > 0:  # fade in across [previous centre, this centre]
            lo = edges[i - 1]
            w = np.where(
                logf < c, 0.5 - 0.5 * np.cos(np.pi * np.clip((logf - lo) / (c - lo), 0, 1)), w
            )
        if i < len(edges) - 1:  # fade out across [this centre, next centre]
            hi = edges[i + 1]
            w = np.where(
                logf > c, 0.5 + 0.5 * np.cos(np.pi * np.clip((logf - c) / (hi - c), 0, 1)), w
            )
        weights.append(w)
    return weights


def write_wav(path: Path, samples: np.ndarray, sample_rate: int = 48000) -> None:
    """16-bit PCM WAV, stereo if ``samples`` has two columns."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = np.clip(samples, -1, 1)
    pcm = (data * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1 if data.ndim == 1 else data.shape[1])
        w.setsampwidth(2)
        w.setframerate(sample_rate)
        w.writeframes(pcm.tobytes())
