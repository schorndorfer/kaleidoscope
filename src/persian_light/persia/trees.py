"""The trees of a Persian garden: the cypress and the orange tree.

The cypress (*sarv*, Cupressus sempervirens) is the garden's upright: dark, narrow and
flame-shaped, planted along the axes, an emblem of the eternal in poetry. The bitter orange
(*nāranj*) is the shade tree of Shiraz's courtyards (the Narenjestan, "orangery", is named
for it): a short trunk and a round, dense crown, glossy dark green with fruit through winter.

Each is a mesh standing on the origin (plan coordinates, z up): a tapered trunk, leaning a
little; a dark, clumped heart well inside the crown, as the shadowed inside of a dense tree;
and thousands of leaves as small double-sided diamonds, lighter outside and toward the top.
The orange tree's leaves are in clumps round its crown's shell, on scaffold branches seen
between them, with oranges among the outer leaves; the cypress's are upright sprays all over
its flame. Each kind comes in a few seeded variants (``variants``) so no two neighbours are
alike. Renderers' light traces don't use the mesh: they block the sun with the crown's
ellipsoid (``core.layout.Tree``), whose size the meshes here are built to.

Sizes are those of mature garden trees kept by gardeners, not measurements of one court.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from persian_light.core.layout import GardenBed, Tree
from persian_light.core.mesh import Mesh, rgba

CYPRESS_ASSET = "tree-cypress"
ORANGE_ASSET = "tree-orange"
POMEGRANATE_ASSET = "tree-pomegranate"
PALM_ASSET = "tree-date-palm"

BARK = "#5a4632"
CYPRESS_GREEN = "#2e4429"  # dark, a little blue
ORANGE_GREEN = "#3c5a2a"  # glossy mid-green
FRUIT = "#e07a1f"
POMEGRANATE_GREEN = "#4a6a2c"  # narrow, bright leaves
POMEGRANATE_FRUIT = "#b3261e"
PALM_GREEN = "#5b7346"  # grey-green fronds
PALM_TRUNK = "#86684a"  # fibrous, warm brown
DATES = "#b5651d"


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
    seed: int = 7  # the crown's clumps (and the orange's fruit)
    lean: float = 0.0  # radians: the trunk rises at a slant to the crown, which stays upright


CYPRESS = TreeSpec("cypress", 0.12, 1.2, 3.4, 0.62, 3.0, 0.9, CYPRESS_ASSET)
ORANGE = TreeSpec("orange", 0.09, 1.6, 2.4, 1.45, 1.15, 0.8, ORANGE_ASSET)
# Pomegranate, planted with cypress in the earliest Persian garden known, Pasargadae: a
# small, open tree of narrow leaves and red fruit.
POMEGRANATE = TreeSpec("pomegranate", 0.07, 1.0, 2.0, 1.25, 1.05, 0.6, POMEGRANATE_ASSET)
# Date palm, with sour oranges before the pool at Shiraz's Narenjestan-e Qavam: a tall
# bare trunk and a head of arching fronds, its shade light.
DATE_PALM = TreeSpec("palm", 0.17, 8.0, 7.75, 3.2, 1.85, 0.45, PALM_ASSET)


VARIANTS = 3  # of each kind: no two neighbours alike, and few meshes for the renderers


def variants(spec: TreeSpec) -> tuple[TreeSpec, ...]:
    """A kind's variants: each a little taller or shorter (±12%), wider or narrower (±10%),
    its trunk leaning a few degrees and its crown clumped by its own seed. The crown stays
    upright on the tree's centre, so the light trace's ellipsoid still fits it."""
    rng = np.random.default_rng({"cypress": 11, "orange": 23, "pomegranate": 31}.get(spec.kind, 47))
    out = []
    for k in range(VARIANTS):
        h, w = rng.uniform(0.88, 1.12), rng.uniform(0.9, 1.1)
        out.append(
            replace(
                spec,
                trunk_height=round(spec.trunk_height * h, 4),
                crown_y=round(spec.crown_y * h, 4),
                crown_half_height=round(spec.crown_half_height * h, 4),
                crown_radius=round(spec.crown_radius * w, 4),
                seed=100 + k,
                lean=round(float(rng.uniform(0.03, 0.08)), 4),
                asset=f"{spec.asset}-{k + 1}",
            )
        )
    return tuple(out)


CYPRESSES = variants(CYPRESS)
ORANGES = variants(ORANGE)
POMEGRANATES = variants(POMEGRANATE)
PALMS = variants(DATE_PALM)
ALL_TREES = CYPRESSES + ORANGES + POMEGRANATES + PALMS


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
    """Two fruit trees down each bed's middle, at its thirds, and a cypress at each end:
    the cypresses mark the axes the paths make, the fruit trees give the shade: an orange
    toward the wall, a pomegranate toward the cross path."""
    out: list[Tree] = []
    for bed in beds:
        (x, z), ln = bed.center, bed.length
        along_z = ln >= bed.width
        span = ln if along_z else bed.width

        def at(t: float, x=x, z=z, along_z=along_z, span=span) -> tuple[float, float]:
            d = t * span
            return (x, round(z + d, 4)) if along_z else (round(x + d, 4), z)

        ground = bed.kerb_height - 0.03  # the planting, a little below the kerb
        for t in (-0.5 + 0.9 / span, 0.5 - 0.9 / span):
            out.append(tree_at(CYPRESSES[len(out) * 2 % VARIANTS], at(t), ground))
        for t in (-1 / 6, 1 / 6):
            toward_cross = abs(z + t * span) < abs(z) if along_z else abs(x + t * span) < abs(x)
            kinds = POMEGRANATES if toward_cross else ORANGES
            n = sum(tree.asset.startswith(kinds[0].asset[:-2]) for tree in out)
            out.append(tree_at(kinds[n % VARIANTS], at(t), ground))
    return tuple(out)


def tree_mesh(spec: TreeSpec) -> Mesh:
    """The tree's mesh, standing on the origin."""
    rng = np.random.default_rng(spec.seed)
    verts: list[np.ndarray] = []
    faces: list[np.ndarray] = []
    colors: list[np.ndarray] = []
    parts: list[str] = []

    def add(v: np.ndarray, f: np.ndarray, c: np.ndarray, part: str) -> None:
        faces.append(f + sum(len(x) for x in verts))
        verts.append(v)
        colors.append(c)
        parts.extend([part] * len(f))

    if spec.kind == "palm":
        # Its own stream, so the trunk's character leaves the fronds as they were.
        _palm_trunk(spec, np.random.default_rng(spec.seed + 101), add)
        green = np.array(rgba(GREENS[spec.kind]), float)[:3]
        rng.uniform(0, 2 * np.pi)  # the plain trunk's turn, drawn as before
        _palm(spec, rng, green, add)
        return _swaying(
            spec, Mesh(np.concatenate(verts), np.concatenate(faces), np.concatenate(colors), parts)
        )
    # The trunk: a tapered cylinder, open at both ends (the ground and the crown hide them).
    seg = 10
    a = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    rows = []
    for h, r in ((0.0, spec.trunk_radius * 1.25), (spec.trunk_height, spec.trunk_radius * 0.6)):
        rows.append(np.stack([r * np.cos(a), r * np.sin(a), np.full(seg, h)], axis=1))
    v = np.concatenate(rows)
    # Leaning: the foot set off to one side, the trunk rising at a slant to the crown's centre.
    foot = spec.trunk_height * np.tan(spec.lean)
    turn = rng.uniform(0, 2 * np.pi)
    v[:, :2] += np.outer(
        1 - v[:, 2] / spec.trunk_height, foot * np.array([np.cos(turn), np.sin(turn)])
    )
    i = np.arange(seg)
    j = (i + 1) % seg
    f = np.concatenate([np.stack([i, j, j + seg], 1), np.stack([i, j + seg, i + seg], 1)])
    add(v, f, np.tile(rgba(BARK), (len(v), 1)), "trunk")

    # The crown's dark heart: a clumped skin drawn in well inside the leaves, shaded as the
    # shadowed inside of a dense crown, so the gaps among the leaves read as depth, not sky.
    cypress = spec.kind == "cypress"
    green = np.array(rgba(GREENS[spec.kind]), float)[:3]
    nu, nw = 40, 28 if cypress else 22
    u = np.linspace(0, 2 * np.pi, nu, endpoint=False)
    t = np.linspace(0, 1, nw)  # bottom to top
    profile = _cypress_profile(t) if cypress else np.sin(np.pi * t) ** 0.75
    lumps = _clumps(nu, nw, rng, 5 if cypress else 4)
    core = CORE[spec.kind]
    r = spec.crown_radius * core * profile[None, :] * (1 + 0.15 * lumps)
    hh = spec.crown_half_height * (0.92 if cypress else 0.8)
    h = spec.crown_y - hh + 2 * hh * t
    U, H = np.meshgrid(u, h, indexing="ij")
    v = np.stack([r * np.cos(U), r * np.sin(U), H], axis=-1).reshape(-1, 3)
    shade = (0.6 + 0.15 * lumps).reshape(-1, 1)
    k = (np.arange(nu)[:, None] * nw + np.arange(nw - 1)[None, :]).reshape(-1)
    k2 = ((np.arange(nu)[:, None] + 1) % nu * nw + np.arange(nw - 1)[None, :]).reshape(-1)
    f = np.concatenate([np.stack([k, k2, k2 + 1], 1), np.stack([k, k2 + 1, k + 1], 1)])
    add(v, f, _rgba(green[None, :] * shade), "crown")

    if cypress:
        _cypress_foliage(spec, rng, green, add)
    else:
        _orange_foliage(spec, rng, green, add)
    return _swaying(
        spec, Mesh(np.concatenate(verts), np.concatenate(faces), np.concatenate(colors), parts)
    )


def _swaying(spec: TreeSpec, mesh: Mesh) -> Mesh:
    cypress = spec.kind == "cypress"
    # How far each vertex sways in the wind: the leaves and fruit most toward the crown's top
    # and edge, its dark heart a little (so leaves don't slide over it), trunk and branches not.
    v = mesh.vertices
    e = np.sqrt(
        (np.hypot(v[:, 0], v[:, 1]) / spec.crown_radius) ** 2
        + ((v[:, 2] - spec.crown_y) / spec.crown_half_height) ** 2
    )
    up = np.clip(
        (v[:, 2] - (spec.crown_y - spec.crown_half_height)) / (2 * spec.crown_half_height), 0, 1
    )
    reach = 0.35 + 0.65 * up if cypress else 0.5 + 0.5 * np.clip(e, 0, 1)
    weights = {"leaves": reach, "fruit": reach, "fronds": reach, "crown": 0.4 * reach}
    return with_sway(mesh, weights)


def with_sway(mesh: Mesh, weights: dict[str, np.ndarray | float]) -> Mesh:
    """``mesh`` with each vertex's sway in the wind (0 still … 1 most) in its colour's alpha,
    as 1 − alpha: renderers' vertex shaders move it (Godot's space.gdshaderinc, the web's
    `swaying`); every other mesh keeps alpha 1 and stays still. Materials are opaque, so
    the alpha is never drawn. ``weights`` gives, per part, one weight or one per vertex."""
    colors = mesh.colors.copy()
    parts = np.array(mesh.face_parts)
    for part, w in weights.items():
        idx = np.unique(mesh.faces[parts == part])
        if not len(idx):
            continue
        w = np.broadcast_to(np.asarray(w, dtype=float), (len(mesh.vertices),))[idx]
        colors[idx, 3] = np.round(255 * (1 - np.clip(w, 0, 1))).astype(np.uint8)
    return Mesh(mesh.vertices, mesh.faces, colors, mesh.face_parts, mesh.uvs)


CORE = {"cypress": 0.74, "orange": 0.56, "pomegranate": 0.45}  # dark heart, of the crown
GREENS = {
    "cypress": CYPRESS_GREEN,
    "orange": ORANGE_GREEN,
    "pomegranate": POMEGRANATE_GREEN,
    "palm": PALM_GREEN,
}
# The broadleaves' foliage: leaf size (m), leaves per clump, fruit colour, radius and count,
# and the clumps' centres' span across the crown (of its radius).
BROADLEAF = {
    "orange": ((0.15, 0.065), 40, FRUIT, 0.045, 42, (0.55, 0.84)),
    "pomegranate": ((0.085, 0.028), 48, POMEGRANATE_FRUIT, 0.05, 18, (0.62, 0.9)),
}


def _cypress_profile(t: np.ndarray) -> np.ndarray:
    """Flame-shaped: widest a third of the way up, drawn to a point at the top (0..1)."""
    profile = np.sin(np.pi * np.minimum(t / 0.34, 1.0) / 2) ** 0.8 * (1 - t) ** 0.55
    return profile / (np.sin(np.pi / 2) ** 0.8 * 0.66**0.55)


def _rgba(rgb: np.ndarray) -> np.ndarray:
    rgb = np.clip(rgb, 0, 255)
    return np.concatenate([rgb, np.full((len(rgb), 1), 255.0)], axis=1).astype(np.uint8)


def _unit(v: np.ndarray) -> np.ndarray:
    return v / np.maximum(1e-12, np.linalg.norm(v, axis=-1, keepdims=True))


def _leaves(
    centres: np.ndarray,
    facing: np.ndarray,
    along: np.ndarray | None,
    size: tuple[float, float],
    rng: np.random.Generator,
) -> tuple[np.ndarray, np.ndarray]:
    """Leaves as small diamonds (two triangles each; the material is double-sided): each at its
    centre, facing roughly ``facing``, its length along ``along`` (or any way, if None)."""
    n = len(centres)
    normal = _unit(facing + rng.normal(0, 0.45, (n, 3)))
    a = rng.normal(0, 1, (n, 3)) if along is None else along + rng.normal(0, 0.3, (n, 3))
    a = _unit(a - np.einsum("ij,ij->i", a, normal)[:, None] * normal)
    b = np.cross(normal, a)
    length = size[0] * rng.uniform(0.75, 1.25, (n, 1))
    width = size[1] * rng.uniform(0.75, 1.25, (n, 1))
    v = np.stack(
        [
            centres - a * length / 2,
            centres + b * width / 2,
            centres + a * length / 2,
            centres - b * width / 2,
        ],
        1,
    ).reshape(-1, 3)
    k = np.arange(n) * 4
    f = np.concatenate([np.stack([k, k + 1, k + 2], 1), np.stack([k, k + 2, k + 3], 1)])
    return v, f


def _leaf_colours(
    green: np.ndarray, outward: np.ndarray, height: np.ndarray, rng: np.random.Generator
) -> np.ndarray:
    """Per leaf, its four corners alike: lighter outside and toward the top (where the sky
    lights it), each leaf a little different, the top ones a touch yellower (young growth)."""
    light = 0.72 + 0.42 * np.clip(outward, 0, 1) + 0.16 * height
    rgb = green[None, :] * (light * rng.uniform(0.85, 1.15, len(light)))[:, None]
    rgb += np.outer(np.clip(height - 0.6, 0, 1), [14.0, 12.0, -4.0])
    return _rgba(np.repeat(rgb, 4, axis=0))


def _limb(
    a: np.ndarray, b: np.ndarray, r0: float, r1: float, seg: int = 6
) -> tuple[np.ndarray, np.ndarray]:
    """A tapered branch from a to b, open at both ends."""
    axis = _unit(b - a)
    side = _unit(np.cross(axis, [0.0, 0.0, 1.0] if abs(axis[2]) < 0.9 else [1.0, 0.0, 0.0]))
    up = np.cross(axis, side)
    ang = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    ring = np.cos(ang)[:, None] * side + np.sin(ang)[:, None] * up
    v = np.concatenate([a + r0 * ring, b + r1 * ring])
    i = np.arange(seg)
    j = (i + 1) % seg
    return v, np.concatenate([np.stack([i, j, j + seg], 1), np.stack([i, j + seg, i + seg], 1)])


def _orange_foliage(spec: TreeSpec, rng: np.random.Generator, green: np.ndarray, add) -> None:
    """The orange tree: scaffold branches out from the trunk's top, clumps of leaves round
    the crown's shell (thinner beneath), and oranges among the outer leaves."""
    R, hh, cy = spec.crown_radius, spec.crown_half_height, spec.crown_y
    scale = np.array([R, R, hh])
    leaf, per, fruit, fruit_r, n_fruit, shell = BROADLEAF[spec.kind]

    def point(d: np.ndarray, e: np.ndarray) -> np.ndarray:  # direction d at ellipsoid radius e
        return d * e[:, None] * scale + [0.0, 0.0, cy]

    def outward(p: np.ndarray) -> np.ndarray:
        return _unit((p - [0.0, 0.0, cy]) / scale**2)

    # Scaffold branches, and two smaller ones off each, out toward the leaves.
    bark = []
    base = np.array([0.0, 0.0, spec.trunk_height])
    n = 5
    for i in range(n):
        az = 2 * np.pi * (i + rng.uniform(-0.25, 0.25)) / n
        el = rng.uniform(0.45, 0.95)
        d = np.array([np.cos(az) * np.cos(el), np.sin(az) * np.cos(el), np.sin(el)])
        tip = point(d[None, :], np.array([0.72]))[0]
        bark.append(_limb(base, tip, spec.trunk_radius * 0.55, spec.trunk_radius * 0.18))
        mid = base + (tip - base) * rng.uniform(0.45, 0.65)
        for _ in range(2):
            d2 = _unit(d + rng.normal(0, 0.5, 3))
            bark.append(
                _limb(
                    mid,
                    point(d2[None, :], np.array([0.78]))[0],
                    spec.trunk_radius * 0.3,
                    spec.trunk_radius * 0.1,
                )
            )
    for v, f in bark:
        add(v, f, np.tile(rgba(BARK), (len(v), 1)), "branches")

    # Clumps of leaves in the crown's shell; fewer beneath, where a crown thins.
    d = _unit(rng.normal(0, 1, (900, 3)))
    d = d[rng.random(len(d)) < np.clip(0.75 + 0.5 * d[:, 2], 0.2, 1.0)][:170]
    centres = point(d, rng.uniform(*shell, len(d)))
    clump = 0.2 * R
    where = np.repeat(centres, per, axis=0)
    spread = _unit(np.repeat(outward(centres), per, axis=0) + rng.normal(0, 0.8, (len(where), 3)))
    leaf_at = where + spread * clump * rng.uniform(0.35, 1.0, (len(where), 1))
    v, f = _leaves(leaf_at, spread, None, leaf, rng)
    out = np.einsum("ij,ij->i", spread, outward(leaf_at))
    height = (leaf_at[:, 2] - (cy - hh)) / (2 * hh)
    add(v, f, _leaf_colours(green, out, height, rng), "leaves")

    # Oranges: on the outward-facing leaves near the crown's surface.
    e = np.linalg.norm((leaf_at - [0.0, 0.0, cy]) / scale, axis=1)
    candidates = np.flatnonzero((out > 0.4) & (e > 0.82))
    picks = rng.choice(candidates, size=min(n_fruit, len(candidates)), replace=False)
    ball_v, ball_f = _ball()
    for i in picks:
        p = leaf_at[i] + outward(leaf_at[i : i + 1])[0] * 0.03
        add(p + ball_v * fruit_r, ball_f, np.tile(rgba(fruit), (len(ball_v), 1)), "fruit")


def _palm_trunk(spec: TreeSpec, rng: np.random.Generator, add) -> None:
    """The date palm's trunk: a column, hardly tapering, bowed a
    little, flaring into a knot of roots at the ground; clad in the bases of old fronds cut
    away (the "boots"), set in the fronds' own spirals, each jutting at its top edge over a
    dark groove, worn smoother and greyer low down; and under the crown a ring of fresh-cut
    stubs. Its foot is set off by the lean and its top stays on the crown's centre."""
    H, r0 = spec.trunk_height, spec.trunk_radius
    # The boots lie on a diamond lattice: n spirals each way, a boot every `pitch` metres up
    # each. The mesh is that lattice, m steps to a boot's side, so its grooves are the mesh's
    # edges, not smeared between a horizontal grid's rows. Vertices sit at lattice steps
    # (i, j); around is u = i − j (n·m to a turn), up is w = i + j, and row w holds every
    # other u. The first two rows are the ground and the last two the crown's foot.
    n, pitch, m = 8, 0.16, 3
    per = n * m // 2  # vertices in a row
    dh = pitch / (2 * m)
    rows = int(np.ceil(H / dh)) + 3
    w = np.repeat(np.arange(rows), per)
    u = 2 * np.tile(np.arange(per), rows) + w % 2
    Hh = np.clip((w - 1) * dh, 0.0, H)
    A = 2 * np.pi * u / (n * m)
    t = Hh / H
    fp, fq = ((u + w) / 2 / m) % 1, ((w - u) / 2 / m) % 1  # where in its boot
    # The column: nearly even, and the root flare, lobed by the roots (their lobes average out
    # round each ring, so the foot stays where the lean puts it).
    lobes = rng.integers(5, 8)
    flare = np.exp(-Hh / 0.22) * (0.55 + 0.25 * np.cos(lobes * A + rng.uniform(0, 6.3)))
    radius = r0 * (1.08 - 0.12 * t) * (1 + flare)
    up = (fp + fq) / 2  # 0 at a boot's lower point … 1 at its top edge
    groove = np.minimum.reduce([fp, 1 - fp, fq, 1 - fq])  # 0 on the lattice's lines
    # Worn away low down; none at the very ends.
    boots = np.clip((t - 0.06) / 0.25, 0, 1) * np.clip((1 - t) / 0.02, 0, 1)
    relief = boots * (0.22 * up**1.5 - 0.06 * (groove < 1e-9))
    radius = radius * (1 + relief)
    v = np.stack([radius * np.cos(A), radius * np.sin(A), Hh], -1)
    # Leaning (its foot set off) and a gentle bow, both nothing at the top.
    foot = H * np.tan(spec.lean)
    turn = rng.uniform(0, 2 * np.pi)
    bend = rng.uniform(0, 2 * np.pi)
    z = v[:, 2]
    v[:, :2] += np.outer(1 - z / H, foot * np.array([np.cos(turn), np.sin(turn)]))
    v[:, :2] += np.outer(0.06 * np.sin(np.pi * z / H), [np.cos(bend), np.sin(bend)])

    def at(uu: np.ndarray, ww: np.ndarray) -> np.ndarray:
        return ww * per + (uu % (n * m)) // 2

    # Each lattice step's diamond: below (u, w), right (u+1, w+1), above (u, w+2), left.
    lo = np.arange((rows - 2) * per)
    lu, lw = u[lo], w[lo]
    b, r_, a_, l_ = at(lu, lw), at(lu + 1, lw + 1), at(lu, lw + 2), at(lu - 1, lw + 1)
    f = np.concatenate([np.stack([b, r_, a_], 1), np.stack([b, a_, l_], 1)])
    # Colour: fibrous brown, the boots' tops paler, the grooves dark, greyer where weathered
    # low down, darker and earthier in the roots; a little noise.
    base = np.array(rgba(PALM_TRUNK), float)[:3]
    grey = np.array([132.0, 122.0, 108.0])
    weather = np.clip(1 - (t - 0.04) / 0.3, 0, 1)[:, None] * 0.6
    col = base * (1 - weather) + grey * weather
    shade = 1 + boots * (0.3 * up - 0.5 * (groove < 1e-9))
    shade = shade * (1 - 0.35 * np.clip(flare / 0.6, 0, 1)) * rng.uniform(0.92, 1.08, shade.shape)
    col = np.clip(col * shade[:, None], 0, 255)
    add(v, f, np.concatenate([col, np.full((len(col), 1), 255.0)], 1).astype(np.uint8), "trunk")
    # The stubs of the last fronds cut, round the trunk just under the crown, pointing up and out.
    top = np.array([0.0, 0.0, H])
    stub = np.array(rgba("#9c8660"), float)
    for k in range(12):
        az = 2.39996 * k
        out = np.array([np.cos(az), np.sin(az), 0.0])
        at = top + out * r0 * 0.85 - [0.0, 0.0, 0.12 + 0.05 * (k % 3)]
        tip = at + 0.22 * _unit(out + [0.0, 0.0, 1.3])
        lv, lf = _limb(at, tip, 0.045, 0.03, 5)
        tint = np.append(np.clip(stub[:3] * rng.uniform(0.85, 1.1), 0, 255), 255)
        add(lv, lf, np.tile(tint, (len(lv), 1)).astype(np.uint8), "stubs")


def _palm(spec: TreeSpec, rng: np.random.Generator, green: np.ndarray, add) -> None:
    """The date palm's head: fronds arching out from the trunk's top, the young ones up,
    the old ones drooping, each a stiff midrib with narrow leaflets down both sides; and
    clusters of dates hanging beneath."""
    top = np.array([0.0, 0.0, spec.trunk_height])
    R = spec.crown_radius
    vs = spec.crown_half_height / DATE_PALM.crown_half_height  # a shorter variant droops less
    n = 26
    s = np.linspace(0, 1, 14)
    for i in range(n):
        az = 2.39996 * i + rng.uniform(-0.2, 0.2)  # golden-angle phyllotaxis
        el = rng.uniform(-0.25, 1.05)
        length = R * rng.uniform(0.85, 1.0) * (0.75 + 0.25 * np.cos(el))
        horiz = np.array([np.cos(az), np.sin(az), 0.0])
        reach = length * s * np.cos(el)
        rise = vs * length * (s * np.sin(el) - 0.32 * s**2)
        rib = top + np.outer(reach, horiz) + np.outer(rise, [0.0, 0.0, 1.0])
        for a, b, k in zip(rib[:-1], rib[1:], range(len(s) - 1), strict=True):
            r0 = 0.03 * (1 - s[k]) + 0.006
            v, f = _limb(a, b, r0, 0.03 * (1 - s[k + 1]) + 0.006, 4)
            add(v, f, _rgba(np.tile(green * 0.8, (len(v), 1))), "fronds")
        # Leaflets: in pairs along the outer four-fifths, both sides, angled forward.
        m = 60
        t = np.linspace(0.18, 0.98, m)
        at = (
            top
            + np.outer(length * t * np.cos(el), horiz)
            + np.outer(vs * length * (t * np.sin(el) - 0.32 * t**2), [0.0, 0.0, 1.0])
        )
        tangent = _unit(np.gradient(at, axis=0))
        side = _unit(np.cross(tangent, [0.0, 0.0, 1.0]))
        size = (0.55 * (1.1 - t)[:, None] + 0.12).ravel()
        for sign in (1, -1):
            along = _unit(sign * side + 0.6 * tangent - 0.25 * np.array([0.0, 0.0, 1.0]))
            centres = at + along * size[:, None] * 0.5
            v, f = _leaves(centres, np.cross(along, tangent), along, (0.4, 0.035), rng)
            # stretch each leaflet to its place's length: scale about its centre along `along`
            c4 = np.repeat(centres, 4, axis=0)
            a4 = np.repeat(along, 4, axis=0)
            d = np.einsum("ij,ij->i", v - c4, a4)
            v = v + a4 * (d * (np.repeat(size, 4) / 0.4 - 1))[:, None]
            add(v, f, _leaf_colours(green, np.full(m, 0.6), t, rng), "leaves")
    # Dates: a few hanging clusters under the head.
    ball_v, ball_f = _ball()
    for _ in range(4):
        az = rng.uniform(0, 2 * np.pi)
        c = top + [0.45 * np.cos(az), 0.45 * np.sin(az), -0.6]
        for p in c + rng.normal(0, [0.1, 0.1, 0.16], (16, 3)):
            add(p + ball_v * 0.025, ball_f, np.tile(rgba(DATES), (len(ball_v), 1)), "fruit")


def _cypress_foliage(spec: TreeSpec, rng: np.random.Generator, green: np.ndarray, add) -> None:
    """The cypress: dense upright sprays all over its flame, each a few scale-leaves fanning
    up, as the tree's foliage grows."""
    R, hh, cy = spec.crown_radius, spec.crown_half_height, spec.crown_y
    n = 1100
    # Up the flame, as much foliage as there is surface (the profile weights it).
    grid = np.linspace(0.01, 0.99, 400)
    weight = _cypress_profile(grid)
    t = rng.choice(grid, size=n, p=weight / weight.sum()) + rng.uniform(-0.0012, 0.0012, n)
    u = rng.uniform(0, 2 * np.pi, n)
    radial = np.stack([np.cos(u), np.sin(u), np.zeros(n)], 1)
    r = R * _cypress_profile(t) * rng.uniform(0.84, 1.0, n)
    base = radial * r[:, None] + np.stack([np.zeros(n), np.zeros(n), cy - hh + 2 * hh * t], 1)
    per = 5
    up = np.array([0.0, 0.0, 1.0])
    spray = np.repeat(base, per, axis=0)
    rad = np.repeat(radial, per, axis=0)
    k = np.tile(np.arange(per), n)
    spray = spray + up * (k[:, None] * 0.035) + rad * rng.uniform(-0.03, 0.03, (len(spray), 1))
    along = _unit(up + rad * rng.uniform(0.3, 0.7, (len(spray), 1)))
    v, f = _leaves(spray, rad, along, (0.13, 0.045), rng)
    height = np.repeat(t, per)
    add(v, f, _leaf_colours(green, np.full(len(spray), 0.7), height, rng), "leaves")


def _ball() -> tuple[np.ndarray, np.ndarray]:
    """A unit sphere, coarse (an octahedron split once: 32 faces)."""
    v = [[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]]
    f = [[0, 2, 4], [2, 1, 4], [1, 3, 4], [3, 0, 4], [2, 0, 5], [1, 2, 5], [3, 1, 5], [0, 3, 5]]
    verts = [np.array(p, float) for p in v]
    out = []
    mid: dict[tuple[int, int], int] = {}

    def m(a: int, b: int) -> int:
        key = (min(a, b), max(a, b))
        if key not in mid:
            verts.append(_unit(verts[a] + verts[b]))
            mid[key] = len(verts) - 1
        return mid[key]

    for a, b, c in f:
        ab, bc, ca = m(a, b), m(b, c), m(c, a)
        out += [[a, ab, ca], [ab, b, bc], [ca, bc, c], [ab, bc, ca]]
    return np.array(verts), np.array(out)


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
