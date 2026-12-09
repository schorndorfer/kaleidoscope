"""Birds in the court garden (pl-v2f.7): small low-poly birds that perch, peck and fly between
the trees, the hedges, the lawn, the pool's rim and the paving.

Three species, each recorded in Iranian gardens (sources in docs/decisions.md): the house
sparrow, the white-eared bulbul and the laughing dove. Each is two meshes: the body, standing
on its feet with its wings folded (painted on), and one spread wing, drawn mirrored for the
other side and shown only in flight, flapping about the body's long axis.

Where each bird is, at every moment, is decided here, not in the renderers: a looped
timetable of perches (``Bird.stops``: where, when it lands, when it leaves) that Godot
(godot/birds.gd) and the web (web/src/birds.ts) play back alike. Between two stops a bird
flies a low arc; on a stop it sits, glancing about, and a ground feeder pecks. Seeded, and
driven by the clock alone, so tours and films reproduce.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from shapely.geometry import Point

from persian_light.core.layout import Bird, BirdStop, GardenBed, Pool, Tree
from persian_light.core.mesh import Mesh, rgba
from persian_light.core.space_gltf import BED_SINK
from persian_light.persia.garden import Planting
from persian_light.persia.trees import _limb

PERIOD = 240.0  # seconds before the garden's birds repeat


@dataclass(frozen=True)
class Species:
    """A bird's look and habits. Sizes in metres; ``scale`` multiplies a sparrow's build."""

    name: str
    scale: float
    tail: float  # tail length, of the body's
    colours: dict[str, str]
    perches: tuple[str, ...]  # where it sits: "crown", "cypress", "hedge", "lawn", "rim", "paving"
    speed: float  # m/s in flight
    flap_hz: float
    pecks: bool  # a ground feeder: it pecks while it sits
    stay: tuple[float, float]  # seconds on a perch

    @property
    def body_asset(self) -> str:
        return f"bird-{self.name}"

    @property
    def wing_asset(self) -> str:
        return f"bird-{self.name}-wing"

    @property
    def stand(self) -> float:
        """From its feet to the wings' hinge (the meshes' origin)."""
        return 0.045 * self.scale


# House sparrow (male): grey crown, chestnut nape and back, black bib, pale grey cheeks.
SPARROW = Species(
    "sparrow",
    1.0,
    0.8,
    {
        "crown": "#7d7a76",
        "nape": "#8a5a32",
        "back": "#8b6440",
        "wing": "#6e4c2e",
        "belly": "#c4beb2",
        "cheek": "#cfcac0",
        "bib": "#1e1c1a",
        "vent": "#bdb6a8",
        "tail": "#5a4632",
        "beak": "#2a2622",
        "legs": "#a08570",
    },
    ("hedge", "lawn", "paving", "rim", "crown"),
    6.0,
    14.0,
    True,
    (3.0, 11.0),
)
# White-eared bulbul: black head, white cheek patch, grey-brown body, yellow under the tail.
BULBUL = Species(
    "bulbul",
    1.2,
    1.15,
    {
        "crown": "#1c1b1a",
        "nape": "#2a2826",
        "back": "#857c70",
        "wing": "#6f675c",
        "belly": "#c8c1b4",
        "cheek": "#eeeeea",
        "bib": "#1c1b1a",
        "vent": "#e6bd2c",
        "tail": "#4a4540",
        "beak": "#151412",
        "legs": "#2a2826",
    },
    ("crown", "cypress", "hedge"),
    7.0,
    11.0,
    False,
    (5.0, 18.0),
)
# Laughing dove: pinkish head and breast, brown back, blue-grey in the wing, pale belly.
DOVE = Species(
    "dove",
    1.7,
    1.05,
    {
        "crown": "#b08878",
        "nape": "#a88070",
        "back": "#9a6e55",
        "wing": "#8b95a6",
        "belly": "#ddd0c4",
        "cheek": "#c09888",
        "bib": "#b98a76",
        "vent": "#e2d8ce",
        "tail": "#6a5850",
        "beak": "#3a3230",
        "legs": "#b0605a",
    },
    ("paving", "lawn", "rim"),
    8.0,
    8.0,
    True,
    (4.0, 14.0),
)
SPECIES = (SPARROW, BULBUL, DOVE)
FLOCK = (SPARROW, SPARROW, SPARROW, SPARROW, BULBUL, BULBUL, DOVE, DOVE)  # the court's birds


# --------------------------------------------------------------------------- meshes


def _ellipsoid(
    centre: tuple[float, float, float],
    radii: tuple[float, float, float],
    colour: Callable[[np.ndarray], np.ndarray],
    nu: int = 14,
    nv: int = 9,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """A closed ellipsoid, faces outward; ``colour`` maps unit-sphere points to RGB."""
    u = np.linspace(0, 2 * np.pi, nu, endpoint=False)
    w = np.linspace(-np.pi / 2, np.pi / 2, nv)[1:-1]
    U, W = np.meshgrid(u, w, indexing="ij")
    unit = np.stack([np.cos(W) * np.cos(U), np.cos(W) * np.sin(U), np.sin(W)], -1).reshape(-1, 3)
    unit = np.concatenate([unit, [[0, 0, -1.0], [0, 0, 1.0]]])
    v = unit * radii + centre
    m = nv - 2
    bottom, top = len(unit) - 2, len(unit) - 1
    faces = []
    for i in range(nu):
        j = (i + 1) % nu
        for k in range(m - 1):
            a, b, c, d = i * m + k, j * m + k, j * m + k + 1, i * m + k + 1
            faces += [[a, b, c], [a, c, d]]
        faces += [[bottom, j * m, i * m], [top, i * m + m - 1, j * m + m - 1]]
    return v, np.array(faces), colour(unit)


def bird_mesh(sp: Species) -> Mesh:
    """The bird standing on its feet (z = −``stand``), facing +x, its origin on the wings'
    hinge; the folded wings are painted on its sides."""
    s = sp.scale
    c = {k: np.array(rgba(v)[:3], float) for k, v in sp.colours.items()}
    parts: list[tuple[np.ndarray, np.ndarray, np.ndarray, str]] = []

    def body_colour(p: np.ndarray) -> np.ndarray:
        x, y, z = p.T
        out = np.where((z > 0.25)[:, None], c["back"], c["belly"])
        wing = (np.abs(y) > 0.55) & (z > -0.35) & (x < 0.45)
        out = np.where(wing[:, None], c["wing"], out)
        out = np.where(((x < -0.55) & (z < 0.1))[:, None], c["vent"], out)
        out = np.where(((x > 0.6) & (z < 0.2))[:, None], c["bib"], out)
        return out

    def head_colour(p: np.ndarray) -> np.ndarray:
        x, y, z = p.T
        out = np.where((z > 0.3)[:, None], c["crown"], c["cheek"])
        out = np.where(((x < -0.3) & (z > -0.2))[:, None], c["nape"], out)
        out = np.where(((z < -0.35) & (x > -0.2))[:, None], c["bib"], out)
        eye = (np.abs(y) > 0.6) & (x > 0.2) & (z > 0.0) & (z < 0.5)
        return np.where(eye[:, None], np.array([20.0, 18.0, 16.0]), out)

    v, f, col = _ellipsoid(
        (-0.008 * s, 0, -0.004 * s), (0.055 * s, 0.03 * s, 0.031 * s), body_colour
    )
    parts.append((v, f, col, "body"))
    head_r = 0.021 * s * (0.85 if sp is DOVE else 1.0)
    v, f, col = _ellipsoid(
        (0.043 * s, 0, 0.025 * s), (head_r, head_r * 0.95, head_r), head_colour, 12, 8
    )
    parts.append((v, f, col, "head"))
    # Beak: a short cone from the face.
    tip = np.array([0.043 * s + head_r + 0.014 * s, 0, 0.022 * s])
    v, f = _limb(tip - [0.016 * s, 0, 0], tip, 0.0065 * s, 0.0005, 6)
    parts.append((v, f, np.tile(c["beak"], (len(v), 1)), "beak"))
    # Tail: a flat wedge, a little raised.
    L = 0.05 * s * sp.tail
    root, w = np.array([-0.05 * s, 0, 0.004 * s]), 0.012 * s
    v = np.array(
        [
            root + [0, -w, 0],
            root + [0, w, 0],
            root + [-L, 1.6 * w, 0.25 * L],
            root + [-L, -1.6 * w, 0.25 * L],
        ]
    )
    f = np.array([[0, 1, 2], [0, 2, 3]])
    parts.append((v, f, np.tile(c["tail"], (4, 1)), "tail"))
    # Legs.
    for side in (-1, 1):
        a = np.array([0.0, side * 0.01 * s, -0.022 * s])
        v, f = _limb(a, np.array([0.004 * s, side * 0.011 * s, -sp.stand]), 0.003 * s, 0.002 * s, 4)
        parts.append((v, f, np.tile(c["legs"], (len(v), 1)), "legs"))
    return _join(parts)


def wing_mesh(sp: Species) -> Mesh:
    """One wing spread flat along +y (the renderers mirror it for the other side), hinged on
    the x axis; darker toward its tip, where the flight feathers are."""
    s = sp.scale
    span = 0.12 * s * (1.1 if sp is DOVE else 1.0)
    outline = np.array(
        [
            [0.012, 0.012, 0.0],
            [0.006, 0.45, 0.004],
            [-0.006, 0.85, 0.0],
            [-0.03, 1.0, -0.004],
            [-0.05, 0.75, 0.0],
            [-0.048, 0.4, 0.0],
            [-0.034, 0.012, 0.0],
        ]
    ) * [s, span, s]
    centre = outline.mean(0)
    v = np.concatenate([[centre], outline])
    n = len(outline)
    f = np.array([[0, 1 + i, 1 + (i + 1) % n] for i in range(n - 1)])
    wing = np.array(rgba(sp.colours["wing"])[:3], float)
    shade = 1.0 - 0.45 * np.clip(v[:, 1] / span - 0.4, 0, 1)
    return _join([(v, f, wing[None, :] * shade[:, None], "wing")])


def _join(parts: list[tuple[np.ndarray, np.ndarray, np.ndarray, str]]) -> Mesh:
    verts, faces, colours, names = [], [], [], []
    off = 0
    for v, f, col, name in parts:
        verts.append(v)
        faces.append(f + off)
        colours.append(np.concatenate([np.clip(col, 0, 255), np.full((len(v), 1), 255.0)], 1))
        names += [name] * len(f)
        off += len(v)
    return Mesh(
        np.concatenate(verts),
        np.concatenate(faces),
        np.concatenate(colours).astype(np.uint8),
        names,
    )


# --------------------------------------------------------------------------- where and when


def perches(
    beds: tuple[GardenBed, ...],
    trees: tuple[Tree, ...],
    pool: Pool,
    planting: Planting,
    seed: int = 3,
) -> dict[str, list[tuple[float, float, float]]]:
    """Places a bird can sit, by kind, as (x, y, z) world points (y up) under its feet."""
    rng = np.random.default_rng(seed)
    out: dict[str, list[tuple[float, float, float]]] = {
        k: [] for k in ("crown", "cypress", "hedge", "lawn", "rim", "paving")
    }
    trunks = [Point(t.center) for t in trees]
    for t in trees:
        cx, cz = (float(c) for c in t.center)
        if t.kind in ("orange", "pomegranate"):
            for _ in range(3):  # on the crown's upper surface
                a, r = rng.uniform(0, 2 * np.pi), rng.uniform(0.0, 0.55)
                y = t.base + t.crown_y + t.crown_half_height * np.sqrt(1 - r**2) * 0.9
                out["crown"].append(
                    (cx + r * t.crown_radius * np.cos(a), y, cz + r * t.crown_radius * np.sin(a))
                )
        elif t.kind == "cypress":
            out["cypress"].append((cx, t.base + t.crown_y + 0.9 * t.crown_half_height, cz))
    for bed in beds:
        x0, z0, x1, z1 = bed.footprint.bounds
        ground = bed.kerb_height - BED_SINK
        inset = planting.kerb + 0.04 + planting.hedge_width / 2
        for _ in range(6):  # along the hedge's top, on one side or another
            side = rng.integers(4)
            u = rng.uniform(0.15, 0.85)
            x = x0 + inset if side == 0 else x1 - inset if side == 1 else x0 + u * (x1 - x0)
            z = z0 + inset if side == 2 else z1 - inset if side == 3 else z0 + u * (z1 - z0)
            out["hedge"].append((x, ground + planting.hedge_height + 0.02, z))
        for _ in range(6):  # on the lawn, clear of the hedge and the trunks
            m = planting.kerb + planting.hedge_width + 0.4
            p = (rng.uniform(x0 + m, x1 - m), rng.uniform(z0 + m, z1 - m))
            if min(Point(p).distance(q) for q in trunks) > 0.6:
                out["lawn"].append((p[0], ground, p[1]))
    rx0, rz0, rx1, rz1 = pool.footprint.bounds
    for _ in range(8):  # on the rim's stone, its long sides
        x = rx0 + pool.rim_width / 2 if rng.random() < 0.5 else rx1 - pool.rim_width / 2
        out["rim"].append((x, pool.rim_height, rng.uniform(rz0 + 1.0, rz1 - 1.0)))
    for _ in range(8):  # on the paving beside the pool
        x = rx0 - 0.9 if rng.random() < 0.5 else rx1 + 0.9
        out["paving"].append((x + rng.uniform(-0.4, 0.4), 0.0, rng.uniform(rz0 + 2.0, rz1 - 2.0)))
    return {k: [(round(x, 4), round(y, 4), round(z, 4)) for x, y, z in v] for k, v in out.items()}


def flight_time(sp: Species, a: tuple[float, ...], b: tuple[float, ...]) -> float:
    return float(np.linalg.norm(np.subtract(b, a))) / sp.speed + 0.4


def court_birds(
    beds: tuple[GardenBed, ...], trees: tuple[Tree, ...], pool: Pool, planting: Planting
) -> tuple[Bird, ...]:
    """The court's flock, each bird's day a loop of ``PERIOD`` seconds: it sits a while, then
    flies to another of its kind's perches (nearer ones likelier), and at the loop's end flies
    back to where it began."""
    spots = perches(beds, trees, pool, planting)
    birds = []
    for i, sp in enumerate(FLOCK):
        rng = np.random.default_rng(1000 + i)
        mine = [p for k in sp.perches for p in spots[k]]
        start = mine[rng.integers(len(mine))]
        stops = [BirdStop(start, 0.0, 0.0)]
        t = 0.0
        here = start
        while True:
            stay = rng.uniform(*sp.stay) * (1.0 + 0.5 * rng.random())
            d = np.array([np.linalg.norm(np.subtract(p, here)) for p in mine])
            w = np.where((d > 1.5) & (d < 16.0), np.exp(-d / 6.0), 0.0)
            nxt = mine[rng.choice(len(mine), p=w / w.sum())]
            leave = t + stay
            back = flight_time(sp, nxt, start)
            arrive = leave + flight_time(sp, here, nxt)
            if arrive + sp.stay[0] + back > PERIOD:
                break
            stops[-1] = BirdStop(stops[-1].at, stops[-1].arrive, round(leave, 3))
            stops.append(BirdStop(nxt, round(arrive, 3), round(arrive, 3)))
            t, here = arrive, nxt
        # The last perch: sit until it's time to fly home for the loop.
        last = stops[-1]
        stops[-1] = BirdStop(
            last.at, last.arrive, round(PERIOD - flight_time(sp, last.at, start), 3)
        )
        birds.append(
            Bird(
                sp.name,
                sp.body_asset,
                sp.wing_asset,
                tuple(stops),
                PERIOD,
                sp.stand,
                sp.flap_hz,
                sp.pecks,
            )
        )
    return tuple(birds)
