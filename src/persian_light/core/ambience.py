"""Ambient sound for a space: where its sounds come from, and the sounds themselves,
synthesized (no recordings, so they're ours to share).

Where: ``ambient_sources(layout)`` places sources from the architecture. Water at every pool
(a fountain's splash in an open court, a still bath's lapping under a roof), birds over a
court's garden beds, and wind at each door to the open air. Renderers loop each one,
spatialised, through the room's reverb.

What: ``sounds()`` makes each kind as a seamless loop (its end crossfaded into its start), and
footsteps for each surface (stone, carpet, wet stone; ``Layout.footsteps`` says which a room's
floor is) as a few short variants, so steps don't repeat exactly. Deterministic: the same
every build.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np

from persian_light.core.layout import Layout, SoundSource

SR = 48000

# --------------------------------------------------------------------------- where


def ambient_sources(layout: Layout) -> tuple[SoundSource, ...]:
    """Sound sources the architecture implies (see the module docstring)."""
    out: list[SoundSource] = []
    sky = [r for r in layout.rooms if r.open_to_sky]
    for i, pool in enumerate(layout.pools):
        (x, z), base = pool.center, pool.base
        outdoors = any(r.polygon.contains(_point(x, z)) and r.level == base for r in sky)
        kind = "fountain" if outdoors else "lapping"
        out.append(SoundSource(f"pool-{i}-{kind}", (x, base + pool.rim_height + 0.1, z), kind))
    for i, bed in enumerate(layout.beds):
        x, z = bed.center
        out.append(SoundSource(f"bed-{i}-birds", (x, 2.5, z), "birds"))
    for room in sky:
        for wall, openings in room.openings.items():
            plane = room.wall_plane(wall)
            for door in openings:
                if door.kind != "door" or door.shut:
                    continue
                c = door.polygon.centroid
                x, y, z = plane.to_world(c.x, c.y)
                out.append(SoundSource(f"{door.id}-wind", (x, y, z), "wind"))
    return tuple(out)


def with_ambience(layout: Layout) -> Layout:
    """The layout with its ambient sources added to the ones it places itself."""
    return replace(layout, sounds=(*layout.sounds, *ambient_sources(layout)))


def _point(x: float, z: float):
    from shapely.geometry import Point

    return Point(x, z)


# --------------------------------------------------------------------------- what

LOOP_SECONDS = {"fountain": 9.0, "lapping": 11.0, "wind": 13.0, "birds": 17.0}
STEP_VARIANTS = 4
STEP_SECONDS = 0.45  # each variant's slot in its file
PLOP_VARIANTS = 3  # "plop-1" … : a pebble falling into the pool (pl-s92.4), one-shots


def sounds(seed: int = 7) -> dict[str, np.ndarray]:
    """Every sound, by name: the loops ("fountain", "lapping", "wind", "birds") and the
    footsteps ("steps-stone", "steps-carpet", "steps-wet": STEP_VARIANTS variants, one every
    STEP_SECONDS), and a pebble's plops ("plop-1" … "plop-PLOP_VARIANTS", one-shots). Mono
    float arrays at SR, peak 0.9."""
    rng = np.random.default_rng(seed)
    out = {
        "fountain": _loop(_fountain(LOOP_SECONDS["fountain"], rng)),
        "lapping": _loop(_lapping(LOOP_SECONDS["lapping"], rng)),
        "wind": _loop(_wind(LOOP_SECONDS["wind"], rng)),
        "birds": _loop(_birds(LOOP_SECONDS["birds"], rng)),
    }
    for surface in ("stone", "carpet", "wet"):
        slots = [_step(surface, rng) for _ in range(STEP_VARIANTS)]
        n = int(STEP_SECONDS * SR)
        out[f"steps-{surface}"] = np.concatenate([np.pad(s, (0, n - len(s))) for s in slots])
    for k in range(PLOP_VARIANTS):
        out[f"plop-{k + 1}"] = _plop(rng)
    return {k: v * (0.9 / max(1e-9, np.abs(v).max())) for k, v in out.items()}


def _noise(n: int, rng, lo: float, hi: float) -> np.ndarray:
    """White noise band-passed to lo..hi Hz (in the frequency domain, so it's exact)."""
    spec = np.fft.rfft(rng.normal(0, 1, n))
    f = np.fft.rfftfreq(n, 1 / SR)
    spec *= (f >= lo) & (f <= hi)
    return np.fft.irfft(spec, n)


def _slow(n: int, rng, seconds: float) -> np.ndarray:
    """A slowly wandering control signal, 0..1, changing over about ``seconds``."""
    k = max(2, int(n / SR / seconds) + 2)
    points = rng.uniform(0, 1, k)
    x = np.linspace(0, k - 1, n)
    i = np.minimum(x.astype(int), k - 2)
    t = x - i
    t = t * t * (3 - 2 * t)
    return points[i] * (1 - t) + points[i + 1] * t


def _bubble(f0: float, seconds: float, rng) -> np.ndarray:
    """A bubble's plink: a decaying sine whose pitch rises as the bubble closes (Minnaert)."""
    n = int(seconds * SR)
    t = np.arange(n) / SR
    f = f0 * (1 + rng.uniform(0.3, 1.2) * t / seconds)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / (seconds / 4))


def _plop(rng) -> np.ndarray:
    """A pebble into still water: the slap of the splash (a few milliseconds of bright noise),
    a low thunk as the cavity opens, then the ring of the bubble it leaves, its pitch rising as
    it closes (Minnaert, as the fountain's), and a smaller, higher one after it."""
    n = int(0.45 * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    slap = _noise(n, rng, 900, 7000) * np.exp(-t / 0.004)
    out += 0.5 * slap / max(1e-9, np.abs(slap).max())
    out += 0.35 * np.sin(2 * np.pi * rng.uniform(130, 180) * t) * np.exp(-t / 0.025)
    for delay, f0, seconds, gain in (
        (rng.uniform(0.008, 0.016), rng.uniform(450, 750), 0.16, 0.9),
        (rng.uniform(0.04, 0.07), rng.uniform(1000, 1500), 0.06, 0.35),
    ):
        b = _bubble(f0, seconds, rng)
        i = int(delay * SR)
        out[i : i + len(b)] += gain * b
    fade = np.minimum(1.0, (n - np.arange(n)) / (0.05 * SR))  # no click at the end
    return out * fade


def _fountain(seconds: float, rng) -> np.ndarray:
    """Falling water: a bright hiss, uneven, and many bubbles."""
    n = int(seconds * SR)
    out = _noise(n, rng, 400, 9000) * (0.6 + 0.4 * _slow(n, rng, 0.7))
    out /= np.abs(out).max()
    for _ in range(int(seconds * 45)):
        b = _bubble(rng.uniform(600, 2800), rng.uniform(0.01, 0.05), rng) * rng.uniform(0.1, 0.5)
        i = rng.integers(0, n - len(b))
        out[i : i + len(b)] += b
    return out


def _lapping(seconds: float, rng) -> np.ndarray:
    """Still water against stone: low, slow swells and the odd drip."""
    n = int(seconds * SR)
    out = _noise(n, rng, 80, 900) * _slow(n, rng, 1.6) ** 2
    out /= np.abs(out).max()
    for _ in range(int(seconds * 0.8)):
        b = _bubble(rng.uniform(700, 1400), 0.06, rng) * rng.uniform(0.3, 0.7)
        i = rng.integers(0, n - len(b))
        out[i : i + len(b)] += b
    return out


def _wind(seconds: float, rng) -> np.ndarray:
    """Air through a doorway: low noise in gusts, and a faint band that wanders in pitch."""
    n = int(seconds * SR)
    gust = 0.25 + 0.75 * _slow(n, rng, 2.5) ** 1.5
    low = _noise(n, rng, 40, 600)
    out = low / np.abs(low).max() * gust
    # The wandering whistle: noise through a narrow band whose centre drifts, in short
    # overlapping blocks (a moving filter), weighted by the gusts.
    block = SR // 4
    centre = 300 + 500 * _slow(n, rng, 3.0)
    whistle = np.zeros(n)
    window = np.hanning(2 * block)
    for start in range(0, n - 2 * block, block):
        seg = rng.normal(0, 1, 2 * block)
        spec = np.fft.rfft(seg)
        f = np.fft.rfftfreq(2 * block, 1 / SR)
        c = centre[start + block]
        spec *= np.exp(-(((f - c) / (c * 0.08)) ** 2))
        whistle[start : start + 2 * block] += np.fft.irfft(spec, 2 * block) * window
    whistle /= max(1e-9, np.abs(whistle).max())
    return out + 0.25 * whistle * gust


def _chirp(rng) -> np.ndarray:
    """One bird call: a few quick notes sweeping in pitch, with a little trill."""
    notes = []
    base = rng.uniform(2500, 4500)
    for _ in range(rng.integers(2, 6)):
        d = rng.uniform(0.04, 0.12)
        m = int(d * SR)
        t = np.arange(m) / SR
        sweep = base * (1 + rng.uniform(-0.35, 0.35) * t / d)
        trill = 1 + 0.03 * np.sin(2 * np.pi * rng.uniform(25, 45) * t)
        env = np.sin(np.pi * t / d) ** 2
        notes.append(np.sin(2 * np.pi * np.cumsum(sweep * trill) / SR) * env)
        notes.append(np.zeros(int(rng.uniform(0.02, 0.07) * SR)))
        base *= rng.uniform(0.85, 1.15)
    return np.concatenate(notes)


def _birds(seconds: float, rng) -> np.ndarray:
    """A few birds in the garden, calling now and then: sparse, never dense."""
    n = int(seconds * SR)
    out = np.zeros(n)
    t = rng.uniform(0.3, 1.5)
    while t < seconds - 1.0:
        c = _chirp(rng) * rng.uniform(0.3, 1.0)
        i = int(t * SR)
        out[i : i + len(c)] += c[: n - i]
        t += rng.exponential(0.9) + 0.25
    return out + 0.003 * rng.normal(0, 1, n)  # a breath of air, so silence isn't digital


def _step(surface: str, rng) -> np.ndarray:
    """One footstep: a heel strike and a softer toe a moment later, coloured by surface."""
    n = int(0.3 * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for at, level in ((0.0, 1.0), (rng.uniform(0.06, 0.09), 0.5)):
        i = int(at * SR)
        m = n - i
        if surface == "carpet":
            hit = _noise(m, rng, 60, 700) * np.exp(-t[:m] / 0.025)
            hit += 0.6 * np.sin(2 * np.pi * 90 * t[:m]) * np.exp(-t[:m] / 0.02)
        else:  # stone (and wet stone): a hard click and a short thud
            hit = _noise(m, rng, 1500, 8000) * np.exp(-t[:m] / 0.006)
            hit += 0.8 * _noise(m, rng, 80, 500) * np.exp(-t[:m] / 0.03)
            if surface == "wet":
                hit += 0.5 * _noise(m, rng, 2000, 10000) * np.exp(-t[:m] / 0.08) * (t[:m] > 0.01)
        out[i:] += level * hit * rng.uniform(0.8, 1.1)
    return out


def _loop(x: np.ndarray, fade: float = 1.0) -> np.ndarray:
    """A seamless loop: the last ``fade`` seconds crossfaded (equal power) into the start,
    and dropped from the end, so playing it round meets no click or jump."""
    m = int(fade * SR)
    head, body, tail = x[:m], x[m:-m] if m else x, x[-m:]
    w = np.linspace(0, np.pi / 2, m)
    joined = head * np.sin(w) + tail * np.cos(w)
    return np.concatenate([joined, body])
