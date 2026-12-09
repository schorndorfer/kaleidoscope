"""The weather over the open courts (pl-2rl.1): one cloud field, the same in every renderer.

Clouds lie on a flat layer ``CLOUD_HEIGHT`` up. Their density at a point of that layer is a
seamless noise texture (``cloud_noise``, built into ``sky/clouds.png``) read at two scales,
each drifting with the wind at its own speed, mixed, and cut at a threshold set by the
cover (``cloud_density``: the renderers' shaders do exactly this; the threshold for a cover
is measured once from the field, ``cover_thresholds``, and carried in the manifest). A
surface is in a cloud's shadow where its ray toward the sun crosses the layer in cloud; the
sky shows the layer where the eye's ray crosses it.

Time is the sky's clock in seconds (``drift_seconds``: the day and hour, plus however long
the scene has run), so a moment always has the same clouds, and a film at a fixed frame
rate the same drift. The renderers get the drift as offsets already wrapped into one
texture repeat (``drift_offsets``), worked out in double precision on the CPU: at day 172
the clock is 1.5e7 s, too large for a shader's float32 to keep the clouds from jittering.

World axes: metres, y up, north = +z, east = +x, as authored; the manifest carries the wind
in the renderers' frame, z south (``engine_wind``, pl-5xc).
"""

from __future__ import annotations

import math

import numpy as np
from PIL import Image

from persian_light.core.materials import periodic_noise

CLOUD_HEIGHT = 2000.0  # m: fair-weather cumulus bases over a dry plateau, a design choice
SCALES = (4200.0, 1600.0)  # m per texture repeat: the broad clouds, and the detail on them
WEIGHTS = (0.65, 0.35)
SPEEDS = (1.0, 1.35)  # each scale's drift against the wind: the detail moves a little faster
WIND = (7.0, -4.0)  # m/s (x east, z north): from the west-north-west, about 8 m/s


def engine_wind() -> tuple[float, float]:
    """The wind in the renderers' axes (x east, z south: ``core.frame``, pl-5xc)."""
    return (WIND[0], -WIND[1])


SOFTNESS = 0.16  # half-width of the density ramp at a cloud's edge, in noise units
SHADOW = 0.75  # the share of the sun a dense cloud takes
DEFAULT_COVER = 0.3  # scattered fair-weather clouds; the Cycles reference views use 0
NOISE_SIZE = 512


def cloud_noise(size: int = NOISE_SIZE, seed: int = 7) -> np.ndarray:
    """Seamless noise, 0..1, evenly spread (histogram-equalised, so a threshold at 1 - c
    leaves about c of a single scale in cloud): billows of several sizes, a cumulus field's
    lumps on lumps."""
    rng = np.random.default_rng(seed)
    n = sum(
        w * periodic_noise(size, size * f, rng)
        for w, f in ((0.5, 0.10), (0.28, 0.045), (0.14, 0.02), (0.08, 0.008))
    )
    ranks = np.argsort(np.argsort(n.ravel()))
    return (ranks / (ranks.size - 1)).reshape(n.shape)


def cloud_image(noise: np.ndarray) -> Image.Image:
    """The noise at 16 bits in two 8-bit channels: red the high byte, green the low (blue 0).
    Filtering is linear, so a renderer rejoins them after sampling, ``(r * 65280 + g * 255)
    / 65535``: at 8 bits the steep edge of a cloud showed the steps as terraces."""
    v = np.round(noise * 65535).astype(np.uint32)
    rgb = np.stack([v >> 8, v & 255, np.zeros_like(v)], axis=-1).astype(np.uint8)
    return Image.fromarray(rgb, "RGB")


def from_image(rgb: np.ndarray) -> np.ndarray:
    """``cloud_image``'s noise back from its pixels (0..255 per channel)."""
    rgb = np.asarray(rgb, float)
    return (rgb[..., 0] * 256 + rgb[..., 1]) / 65535


def drift_seconds(day: float, hour: float, elapsed: float = 0.0) -> float:
    """The clouds' clock: the sky's day and hour in seconds, plus the scene's running time."""
    return (day * 24.0 + hour) * 3600.0 + elapsed


def drift_offsets(seconds: float) -> tuple[tuple[float, float], tuple[float, float]]:
    """How far each scale has drifted, in texture repeats, wrapped to 0..1 (u along x, v
    along z)."""
    out = []
    for scale, speed in zip(SCALES, SPEEDS, strict=True):
        out.append(
            (
                math.fmod(WIND[0] * speed * seconds / scale, 1.0) % 1.0,
                math.fmod(WIND[1] * speed * seconds / scale, 1.0) % 1.0,
            )
        )
    return out[0], out[1]


def _bilinear(tex: np.ndarray, u: np.ndarray, v: np.ndarray) -> np.ndarray:
    """``tex`` at (u, v) in repeats, wrapping, texel centres at (i + 0.5) / n, as a GPU reads
    a repeating linear-filtered texture (row 0 at v = 0)."""
    n = tex.shape[0]
    x, y = u * n - 0.5, v * n - 0.5
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - x0, y - y0
    a = tex[y0 % n, x0 % n] * (1 - fx) + tex[y0 % n, (x0 + 1) % n] * fx
    b = tex[(y0 + 1) % n, x0 % n] * (1 - fx) + tex[(y0 + 1) % n, (x0 + 1) % n] * fx
    return a * (1 - fy) + b * fy


def mixed_noise(
    tex: np.ndarray,
    x: np.ndarray,
    z: np.ndarray,
    offsets: tuple[tuple[float, float], tuple[float, float]],
) -> np.ndarray:
    """The two scales read at layer points (x, z), each less its drift, mixed."""
    n = np.zeros(np.broadcast(x, z).shape)
    for scale, weight, (ou, ov) in zip(SCALES, WEIGHTS, offsets, strict=True):
        n = n + weight * _bilinear(tex, np.asarray(x) / scale - ou, np.asarray(z) / scale - ov)
    return n


def cover_thresholds(tex: np.ndarray, steps: int = 20, samples: int = 400_000) -> list[float]:
    """The threshold to cut the mixed noise at for each cover 0, 1/steps, ... 1, so that
    cover is the share of the sky in cloud (density over a half). Mixing two scales narrows
    the noise's spread, so the threshold isn't simply 1 - cover; measured over the field."""
    rng = np.random.default_rng(11)
    span = 20 * max(SCALES)
    x, z = rng.uniform(-span, span, samples), rng.uniform(-span, span, samples)
    n = mixed_noise(tex, x, z, ((0.0, 0.0), (0.37, 0.61)))
    covers = np.linspace(0.0, 1.0, steps + 1)
    q = np.quantile(n, 1.0 - covers)
    q[0], q[-1] = 2.0, -1.0  # no cloud at all; all cloud
    return [round(float(v), 5) for v in q]


def threshold_for(cover: float, thresholds: list[float]) -> float:
    """The threshold for ``cover`` (0..1), between the table's steps (renderers do this on
    the CPU)."""
    steps = len(thresholds) - 1
    f = min(max(cover, 0.0), 1.0) * steps
    i = min(int(f), steps - 1)
    return thresholds[i] + (thresholds[i + 1] - thresholds[i]) * (f - i)


def cloud_density(
    tex: np.ndarray,
    x: np.ndarray,
    z: np.ndarray,
    offsets: tuple[tuple[float, float], tuple[float, float]],
    threshold: float,
) -> np.ndarray:
    """Cloud density (0..1) at layer points (x, z): the mixed noise, then a smooth step up
    across ``threshold`` (from ``threshold_for``)."""
    n = mixed_noise(tex, x, z, offsets)
    s = np.clip((n - (threshold - SOFTNESS)) / (2 * SOFTNESS), 0.0, 1.0)
    return s * s * (3 - 2 * s)


def layer_point(p: np.ndarray, toward: np.ndarray) -> np.ndarray | None:
    """Where the ray from ``p`` along ``toward`` crosses the cloud layer (x, z), or None if
    it points down or level."""
    if toward[1] <= 1e-4:
        return None
    t = (CLOUD_HEIGHT - p[1]) / toward[1]
    return np.array([p[0] + t * toward[0], p[2] + t * toward[2]])


def sun_through_clouds(density: np.ndarray) -> np.ndarray:
    """The share of the sun that reaches the ground under clouds of this density."""
    return 1.0 - SHADOW * density
