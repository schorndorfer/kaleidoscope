"""The trees of a Persian garden: the cypress and the orange tree.

The cypress (*sarv*, Cupressus sempervirens) is the garden's upright: dark, narrow and
flame-shaped, planted along the axes, an emblem of the eternal in poetry. The bitter orange
(*nāranj*) is the shade tree of Shiraz's courtyards (the Narenjestan, "orangery", is named
for it): a short trunk and a round, dense crown, glossy dark green with fruit through winter.

Each is a mesh standing on the origin (plan coordinates, z up): a tapered trunk and a crown
whose surface is broken into clumps of foliage by seamless noise round and up it, darker in
the hollows. Renderers' light traces don't use the mesh: they block the sun with the crown's
ellipsoid (``core.layout.Tree``), whose size the meshes here are built to.

Sizes are those of mature garden trees kept by gardeners, not measurements of one court.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from persian_light.core.layout import GardenBed, Tree
from persian_light.core.mesh import Mesh, rgba

CYPRESS_ASSET = "tree-cypress"
ORANGE_ASSET = "tree-orange"

BARK = "#5a4632"
CYPRESS_GREEN = "#2e4429"  # dark, a little blue
ORANGE_GREEN = "#3c5a2a"  # glossy mid-green
FRUIT = "#e07a1f"


@dataclass(frozen=True)
class TreeSpec:
    """A tree's size (metres). The crown spans ``crown_y ± crown_half_height`` above the
    ground, ``crown_radius`` across at its widest."""

    kind: str
    trunk_radius: float
    trunk_height: float  # where the trunk ends inside the crown
    crown_y: float
    crown_radius: float
    crown_half_height: float
    density: float
    asset: str


CYPRESS = TreeSpec("cypress", 0.12, 1.2, 3.4, 0.62, 3.0, 0.9, CYPRESS_ASSET)
ORANGE = TreeSpec("orange", 0.09, 1.6, 2.4, 1.45, 1.15, 0.8, ORANGE_ASSET)


def tree_at(spec: TreeSpec, center: tuple[float, float], base: float = 0.0) -> Tree:
    return Tree(
        spec.kind,
        center,
        spec.trunk_radius,
        spec.trunk_height,
        spec.crown_y,
        spec.crown_radius,
        spec.crown_half_height,
        spec.asset,
        base,
        spec.density,
    )


def bed_trees(beds: tuple[GardenBed, ...]) -> tuple[Tree, ...]:
    """Two orange trees down each bed's middle, at its thirds, and a cypress at each end:
    the cypresses mark the axes the paths make, the oranges give the shade."""
    out = []
    for bed in beds:
        (x, z), ln = bed.center, bed.length
        along_z = ln >= bed.width
        span = ln if along_z else bed.width

        def at(t: float, x=x, z=z, along_z=along_z, span=span) -> tuple[float, float]:
            d = t * span
            return (x, round(z + d, 4)) if along_z else (round(x + d, 4), z)

        ground = bed.kerb_height - 0.03  # the planting, a little below the kerb
        for t in (-0.5 + 0.9 / span, 0.5 - 0.9 / span):
            out.append(tree_at(CYPRESS, at(t), ground))
        for t in (-1 / 6, 1 / 6):
            out.append(tree_at(ORANGE, at(t), ground))
    return tuple(out)


def tree_mesh(spec: TreeSpec, seed: int = 7) -> Mesh:
    """The tree's mesh, standing on the origin."""
    rng = np.random.default_rng(seed)
    verts: list[np.ndarray] = []
    faces: list[np.ndarray] = []
    colors: list[np.ndarray] = []
    parts: list[str] = []

    def add(v: np.ndarray, f: np.ndarray, c: np.ndarray, part: str) -> None:
        faces.append(f + sum(len(x) for x in verts))
        verts.append(v)
        colors.append(c)
        parts.extend([part] * len(f))

    # The trunk: a tapered cylinder, open at both ends (the ground and the crown hide them).
    seg = 10
    a = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    rows = []
    for h, r in ((0.0, spec.trunk_radius * 1.25), (spec.trunk_height, spec.trunk_radius * 0.6)):
        rows.append(np.stack([r * np.cos(a), r * np.sin(a), np.full(seg, h)], axis=1))
    v = np.concatenate(rows)
    i = np.arange(seg)
    j = (i + 1) % seg
    f = np.concatenate([np.stack([i, j, j + seg], 1), np.stack([i, j + seg, i + seg], 1)])
    add(v, f, np.tile(rgba(BARK), (len(v), 1)), "trunk")

    # The crown: a grid round (u) and up (w) a profile, its radius broken by clumps.
    nu, nw = 40, 28 if spec.kind == "cypress" else 22
    u = np.linspace(0, 2 * np.pi, nu, endpoint=False)
    t = np.linspace(0, 1, nw)  # bottom to top
    if spec.kind == "cypress":
        # Flame-shaped: widest a third of the way up, drawn to a point at the top.
        profile = np.sin(np.pi * np.minimum(t / 0.34, 1.0) / 2) ** 0.8 * (1 - t) ** 0.55 / 0.8
        profile = profile / profile.max()
    else:
        profile = np.sin(np.pi * t) ** 0.75  # round
    lumps = _clumps(nu, nw, rng, 5 if spec.kind == "cypress" else 4)
    depth = 0.12 if spec.kind == "cypress" else 0.18
    r = spec.crown_radius * profile[None, :] * (1 + depth * lumps)
    y0 = spec.crown_y - spec.crown_half_height
    h = y0 + 2 * spec.crown_half_height * t
    U, H = np.meshgrid(u, h, indexing="ij")
    v = np.stack([r * np.cos(U), r * np.sin(U), H], axis=-1).reshape(-1, 3)
    # Hollows darker, clumps' tops lighter; the orange tree's fruit among the leaves.
    green = np.array(rgba(CYPRESS_GREEN if spec.kind == "cypress" else ORANGE_GREEN), float)
    shade = (1 + 0.35 * lumps + 0.12 * (t[None, :] - 0.5)).reshape(-1, 1)
    c = np.clip(green[None, :3] * shade, 0, 255)
    if spec.kind == "orange":
        fruit = (rng.random(len(c)) < 0.035) & (lumps.reshape(-1) > 0.1)
        c[fruit] = rgba(FRUIT)[:3]
    c = np.concatenate([c, np.full((len(c), 1), 255)], axis=1).astype(np.uint8)
    k = (np.arange(nu)[:, None] * nw + np.arange(nw - 1)[None, :]).reshape(-1)
    k2 = ((np.arange(nu)[:, None] + 1) % nu * nw + np.arange(nw - 1)[None, :]).reshape(-1)
    f = np.concatenate([np.stack([k, k2, k2 + 1], 1), np.stack([k, k2 + 1, k + 1], 1)])
    add(v, f, c, "crown")

    return Mesh(np.concatenate(verts), np.concatenate(faces), np.concatenate(colors), parts)


def _clumps(nu: int, nw: int, rng: np.random.Generator, size: int) -> np.ndarray:
    """Noise about −1..1 on the crown's grid, seamless round it: a few clumps across."""
    spectrum = np.fft.fft(rng.normal(0, 1, (nu, nw)), axis=0)
    f = np.fft.fftfreq(nu)[:, None] * nu
    spectrum *= np.exp(-((f / size) ** 2))
    out = np.real(np.fft.ifft(spectrum, axis=0))
    # Smooth up the crown too (a short running mean), so clumps are round, not streaks.
    kernel = np.ones(3) / 3
    out = np.apply_along_axis(lambda x: np.convolve(x, kernel, mode="same"), 1, out)
    return out / max(1e-9, np.abs(out).max())
