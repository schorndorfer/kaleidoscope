"""The sky's assets, shared by every world (pl-8xw.3): the stars, the cloud field and the moon's
face. They hold nothing of a place: renderers turn them for the world's own (``core.world``).
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import numpy as np

from persian_light.core import moon, weather
from persian_light.core.stars import BSC5_URL, galactic_matrix, star_table


def build_sky(out_dir: Path) -> list[dict[str, Any]]:
    """Write the sky into ``out_dir/sky/`` and return its manifest entries."""
    (out_dir / "sky").mkdir(parents=True, exist_ok=True)
    return [_stars(out_dir), _clouds(out_dir), _moon(out_dir)]


def _stars(out_dir: Path) -> dict[str, Any]:
    """The real night sky (pl-gdo.3): the Bright Star Catalogue as a float32 table, a row per
    star (``core.stars.star_table``: equatorial unit vector, V magnitude, linear colour)."""
    table = star_table()
    rel = "sky/stars.bin"
    (out_dir / rel).write_bytes(table.tobytes())
    params = {
        "count": len(table),
        "columns": ["x", "y", "z", "vmag", "r", "g", "b"],
        "source": f"Bright Star Catalogue, 5th Revised Ed. (Hoffleit & Warren 1991), {BSC5_URL}",
        "galactic": np.round(galactic_matrix(), 9).tolist(),  # equatorial -> galactic, rows
    }
    return {"id": "stars", "kind": "stars", "path": rel, "params": params}


def _clouds(out_dir: Path) -> dict[str, Any]:
    """The clouds (pl-2rl.1): the seamless noise both renderers read, and how they read it
    (``core.weather``), so the field is the same in each."""
    noise = weather.cloud_noise()
    rel = "sky/clouds.png"
    weather.cloud_image(noise).save(out_dir / rel, optimize=True)
    params = {
        "height": weather.CLOUD_HEIGHT,
        "scales": list(weather.SCALES),
        "weights": list(weather.WEIGHTS),
        "speeds": list(weather.SPEEDS),
        "wind": list(weather.engine_wind()),  # in the renderers' axes, z south (pl-5xc)
        "softness": weather.SOFTNESS,
        "shadow": weather.SHADOW,
        "thresholds": weather.cover_thresholds(noise),  # cover 0, 0.05, ... 1
        "cover": weather.DEFAULT_COVER,
    }
    return {"id": "clouds", "kind": "clouds", "path": rel, "params": params}


def _moon(out_dir: Path) -> dict[str, Any]:
    """The moon's face (pl-2rl.3): the grey map the sky shaders light by the phase, and its
    mean, so the markings ride on the light the core computes (``core.moon``)."""
    rel = "sky/moon.png"
    shutil.copyfile(moon.ALBEDO_PATH, out_dir / rel)
    params = {"mean": moon.albedo_mean(), "source": moon.ALBEDO_SOURCE}
    return {"id": "moon", "kind": "moon", "path": rel, "params": params}
