"""Painted tile fields and patterned brick for the Glass Hall's vaults (pl-51j.2).

Nasir al-Mulk's winter hall is covered in *haft-rangi* tiles of mainly rose colour, with
floral motifs (Wikipedia, "Nasir-ol-Molk Mosque"; World History Encyclopedia, "Persian
Seven-Colored Tiles"; the owner's reference photo of the hall, 8 Dec 2026). Under its arches,
in the photo, is brickwork: cream brick laid in a geometric pattern picked out in blue-glazed
brick. The compositions here are ours, drawn from the motif vocabulary of the carpets
(``persia.motifs``: palmettes, rosettes, split-leaf arabesques, scrolling vines).

Both draw onto ``render_tile``'s canvas: ``nx`` × ``ny`` periods of ``period`` pixels, a
lattice point at the canvas's corner, so a crown (texture 0, 0) holds a field's chief
rosette and the texture wraps.
"""

from __future__ import annotations

import math

import numpy as np
from PIL import Image, ImageDraw

from persian_light.persia import motifs
from persian_light.persia.motifs import Shape
from persian_light.persia.palettes import hex_to_rgb, jitter_factor, shade
from persian_light.persia.windows import ArchWindow

# The floral field's colours, by the role each shape plays (pale ground, so the glass's
# coloured light still shows on the vaults, as with the stars before).
FLORAL = {
    "ground": "#f2e8d5",
    "petal": "#cf6f84",  # rose: the palmettes' outer fans, the big rosettes' petals
    "body": "#e9a7b4",  # pink
    "inner": "#e8b34a",  # yellow
    "crown": "#2f5d9e",  # cobalt
    "heart": "#e8b34a",
    "leaf": "#5b8a4a",  # the leaves along the vines, and the palmettes' calyx
    "arabesque": "#2f5d9e",
    "arabesque-rose": "#a8475e",
    "stem": "#a8475e",
    "bud": "#e8b34a",
    "blue-petal": "#3e7fb8",
    "line": "#5a2f36",
}

BRICK = {
    "brick": "#d8bf94",  # cream brick
    "glazed": "#2f5d9e",  # blue-glazed brick
    "turquoise": "#3e9bb0",
    "joint": "#8c7556",  # the recessed joints, in shadow
}


def _blue_petals(role: str) -> str:
    return "blue-petal" if role == "petal" else role


def _pink_petals(role: str) -> str:
    return "body" if role == "petal" else role


def _rose_arabesque(role: str) -> str:
    return "arabesque-rose"


def draw_floral(img: Image.Image, period_m: float, period_px: float) -> None:
    """A repeating field of painted flowers: at each lattice point (each crown) a great
    rosette with four palmettes on the axes and split-leaves on the diagonals; at each
    period's middle a smaller rosette in a cross of rose arabesques; small rosettes where
    the palmettes of neighbouring points meet; and scrolling vines in leaf along the
    diagonals, joining them into one network."""
    W, H = img.size
    k = period_px / period_m  # canvas px per metre
    d = ImageDraw.Draw(img)
    P = period_m
    line = hex_to_rgb(FLORAL["line"])

    def put(shapes: list[Shape], colour_of=None) -> None:
        for s in shapes:
            role = colour_of(s.role) if colour_of else s.role
            pts = np.asarray(s.polygon.exterior.coords) * k
            c = pts.mean(0)
            fill = shade(FLORAL[role], jitter_factor(c / k * 13, amount=0.05))
            d.polygon([tuple(p) for p in pts], fill=fill)
            d.line(
                [tuple(p) for p in pts], fill=line, width=max(1, round(0.0025 * k)), joint="curve"
            )

    nx, ny = math.ceil(W / period_px), math.ceil(H / period_px)
    for i in range(-1, nx + 1):
        for j in range(-1, ny + 1):
            cx, cy = i * P, j * P
            mx, my = cx + P / 2, cy + P / 2
            # The vines first (underneath): from each corner toward the middle, an S of stem
            # in leaf, one scroll curling off it to a bud.
            for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
                a = np.array([cx, cy]) + 0.16 * P * np.array([sx, sy])
                b = np.array([cx, cy]) + 0.42 * P * np.array([sx, sy])
                n = np.array([-sy, sx]) * 0.06 * P
                path = motifs.bezier(
                    tuple(a),
                    tuple(a + (b - a) / 3 + n),
                    tuple(a + 2 * (b - a) / 3 - n),
                    tuple(b),
                    40,
                )
                put(motifs.vine(path, 0.016 * P, 0.045 * P, 0.07 * P, buds=False))
                mid = (a + b) / 2
                curl = motifs.spiral(
                    tuple(mid + n * 0.9),
                    0.06 * P,
                    0.015 * P,
                    math.atan2(-n[1], -n[0]),
                    0.8 * sx * sy,
                    40,
                )
                put(motifs.vine(curl, 0.011 * P, 0.04 * P, 0.05 * P))
                back = motifs.spiral(
                    tuple(mid - n * 0.9),
                    0.05 * P,
                    0.012 * P,
                    math.atan2(n[1], n[0]),
                    -0.7 * sx * sy,
                    40,
                )
                put(motifs.vine(back, 0.01 * P, 0.04 * P, 0.045 * P))
            # Where two corners' palmettes meet, mid-edge: a small yellow-hearted rosette.
            for ex, ey in ((cx + P / 2, cy), (cx, cy + P / 2)):
                for q in range(4):
                    t = q * math.pi / 2 + math.pi / 4
                    tip = (ex + 0.09 * P * math.cos(t), ey + 0.09 * P * math.sin(t))
                    put([motifs.leaf((ex, ey), tip, 0.035 * P)])
                put(motifs.rosette((ex, ey), 0.06 * P, 6, 0.35, turn=math.pi / 6), _blue_petals)
            # In the gaps between: small pink roses, each on a pair of leaves.
            for fx, fy in ((mx, my - P / 4), (mx, my + P / 4), (mx - P / 4, my), (mx + P / 4, my)):
                t = math.atan2(fy - my, fx - mx)
                for side in (-1, 1):
                    a = t + side * 0.9
                    put(
                        [
                            motifs.leaf(
                                (fx, fy),
                                (fx + 0.07 * P * math.cos(a), fy + 0.07 * P * math.sin(a)),
                                0.03 * P,
                            )
                        ]
                    )
                put(motifs.rosette((fx, fy), 0.045 * P, 5, 0.4, turn=t), _pink_petals)
            # The crown's great rosette, its palmettes and split-leaves.
            for q in range(4):
                t = q * math.pi / 2
                u = np.array([math.cos(t), math.sin(t)])
                put(
                    motifs.palmette(
                        tuple(np.array([cx, cy]) + u * 0.1 * P), 0.21 * P, 7, t - math.pi / 2
                    )
                )
                t2 = t + math.pi / 4
                u2 = np.array([math.cos(t2), math.sin(t2)])
                put(
                    motifs.split_leaf(
                        tuple(np.array([cx, cy]) + u2 * 0.1 * P), 0.11 * P, t2 - math.pi / 2
                    )
                )
            put(motifs.rosette((cx, cy), 0.11 * P, 16, 0.4))
            put(motifs.rosette((cx, cy), 0.05 * P, 8, 0.45, turn=math.pi / 8), _blue_petals)
            # The middle: a cross of rose arabesques round a cobalt rosette.
            for q in range(4):
                t = q * math.pi / 2 + math.pi / 4
                u = np.array([math.cos(t), math.sin(t)])
                put(
                    motifs.split_leaf(
                        tuple(np.array([mx, my]) + u * 0.06 * P), 0.1 * P, t - math.pi / 2
                    ),
                    _rose_arabesque,
                )
            put(motifs.rosette((mx, my), 0.07 * P, 8, 0.4), _blue_petals)


HALL_WALL = {
    "skirting": "#cbbfa8",  # cream stone at the foot
    "brick": "#b48d60",  # buff brick, as in the owner's photo
    "joint": "#c4b394",  # lime pointing
    "frieze": "#c98a7e",  # rose tile at the springing, as the arch faces
    "frieze-flower": "#f0e5d3",
    "frieze-heart": "#2f5d9e",
    "frieze-line": "#4a2328",
    "plaster": "#d69a8e",  # pink plaster in the arched recesses above
}


def render_hall_wall(
    spring: float, along: float = 2.32, up: float = 8.0, px_per_m: int = 256
) -> Image.Image:
    """The Glass Hall's walls, as they look standing before one (its foot at the bottom),
    ``along`` metres wide and ``up`` tall, repeating along the wall: a cream stone skirting;
    buff brick in running bond (22 by 5 cm, pale joints) up to the arches' springing; there
    a frieze of rose tile with ivory rosettes; and above, in the arched recesses the vaults
    leave on the walls, pink plaster. ``along`` holds a whole number of bricks and
    rosettes, so it wraps; the plaster's mottling wraps too."""
    from persian_light.core.materials import periodic_noise

    W, H = round(along * px_per_m), round(up * px_per_m)
    k = px_per_m

    def y(metres: float) -> float:  # height on the wall → image row
        return H - metres * k

    rng = np.random.default_rng(23)
    noise = periodic_noise(W, 0.25 * k, rng)
    mottle = np.tile(noise, (math.ceil(H / W), 1))[:H]
    img = np.zeros((H, W, 3))
    img[:] = np.array(hex_to_rgb(HALL_WALL["plaster"]), float)
    img *= (1 + 0.05 * mottle)[..., None]
    out = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(out)
    frieze = 0.14
    brick_top = spring - frieze
    skirting = 0.18
    d.rectangle([0, y(brick_top), W, y(0)], fill=hex_to_rgb(HALL_WALL["joint"]))
    bw, bh, gap = 0.22, 0.05, 0.012
    pitch_x, pitch_y = bw + gap, bh + gap
    per = round(along / pitch_x)
    pitch_x = along / per  # exactly whole bricks to a repeat
    course = 0
    z = skirting
    while z < brick_top:
        shift = 0.5 * pitch_x * (course % 2)
        top = min(z + bh, brick_top)
        for i in range(-1, per + 1):
            x0 = i * pitch_x + shift
            f = jitter_factor(((i % per) * 1.3 + 0.2, course * 0.7 + 0.5), amount=0.09)
            d.rectangle([x0 * k, y(top), (x0 + pitch_x - gap) * k, y(z)],
                        fill=shade(HALL_WALL["brick"], f))  # fmt: skip
        z += pitch_y
        course += 1
    d.rectangle([0, y(skirting), W, y(0)], fill=hex_to_rgb(HALL_WALL["skirting"]))
    d.line([(0, y(skirting)), (W, y(skirting))], fill=shade(HALL_WALL["skirting"], 0.75), width=2)
    # The frieze: rose tile, dark rules top and bottom, a rosette every brick and a half.
    d.rectangle([0, y(spring), W, y(brick_top)], fill=hex_to_rgb(HALL_WALL["frieze"]))
    line = hex_to_rgb(HALL_WALL["frieze-line"])
    for edge in (spring, brick_top):
        d.line([(0, y(edge)), (W, y(edge))], fill=line, width=max(2, round(0.012 * k)))
    n = per * 2 // 3 or 1
    for i in range(-1, n + 1):
        cx, cy = (i + 0.5) * along / n, brick_top + frieze / 2
        for s in motifs.rosette((cx, cy), 0.05, 8, 0.35):
            colour = HALL_WALL["frieze-flower" if s.role == "petal" else "frieze-heart"]
            pts = [(px * k, y(py)) for px, py in np.asarray(s.polygon.exterior.coords)]
            d.polygon(pts, fill=hex_to_rgb(colour), outline=line)
    return out


def draw_brick(img: Image.Image, period_px: float, units: int = 8) -> None:
    """Patterned brick: square brick faces, ``units`` across a period, set in recessed
    joints, cream with a little variation; blue-glazed bricks picking out two interlaced
    lattices of diamonds (rings about the period's corners and about its middle), a
    turquoise brick at each diamond's heart."""
    W, H = img.size
    d = ImageDraw.Draw(img)
    u = period_px / units
    d.rectangle([0, 0, W, H], fill=hex_to_rgb(BRICK["joint"]))
    gap = max(1.0, 0.12 * u)
    half = units // 2
    for i in range(math.ceil(W / u) + 1):
        for j in range(math.ceil(H / u) + 1):
            a, b = i % units, j % units
            x, y = a + 0.5 - half, b + 0.5 - half  # from the period's middle, in units
            ring_mid = abs(x) + abs(y)
            xc, yc = (a + 0.5) % units, (b + 0.5) % units
            ring_corner = min(xc, units - xc) + min(yc, units - yc)
            if ring_mid < 1.01 or ring_corner < 1.01:
                colour = BRICK["turquoise"]
            elif abs(ring_mid - 2) < 0.01 or abs(ring_corner - 2) < 0.01:
                colour = BRICK["glazed"]
            else:
                colour = BRICK["brick"]
            fill = shade(colour, jitter_factor((a * 1.7 + 0.3, b * 2.3 + 0.9), amount=0.07))
            x0, y0, x1, y1 = (
                i * u + gap / 2,
                j * u + gap / 2,
                (i + 1) * u - gap / 2,
                (j + 1) * u - gap / 2,
            )
            d.rectangle([x0, y0, x1, y1], fill=fill)
            # A little relief: each brick's arrises catch the light on one side, not the other.
            e = max(1.0, 0.1 * u)
            d.rectangle([x0, y0, x1, y0 + e], fill=tuple(min(255, round(c * 1.12)) for c in fill))
            d.rectangle([x0, y1 - e, x1, y1], fill=tuple(round(c * 0.8) for c in fill))


def render_spandrels(window: ArchWindow, span: float, height: float, ppm: int = 256) -> Image.Image:
    """One bay of the east wall. The arch cuts through the patterned brick field."""
    wall = render_hall_wall(height, span, height, ppm)
    width = wall.width
    spring = round((height - window.spring) * ppm)
    field = Image.new("RGB", (width, spring))
    draw_brick(field, width / 4)
    draw = ImageDraw.Draw(field)
    # The diagonal joints step down towards the crown. Keep a narrow band of
    # patterned brick between the paired floral fields and the vault ribs.
    half = width // 2
    unit = round(0.22 * ppm)
    side = round(0.57 * window.width * ppm)
    for col in range(-6, 7):
        x = half + col * unit
        for row in range(1 + abs(col) % 2, 15, 2):
            y = spring - row * unit
            if abs(x - half) > side - unit or row > 9 + abs(col) // 2:
                continue
            for scale, colour in (
                (1, "#374f59"),
                (0.96, "#efd29a"),
                (0.84, "#8d632e"),
                (0.79, "#193354"),
            ):
                r = unit * scale
                draw.polygon([(x - r, y), (x, y - r), (x + r, y), (x, y + r)], fill=colour)
            for i, shape in enumerate(motifs.rosette((x, y), unit * 0.54, 12)):
                ink = "#e7ae45" if shape.role == "heart" else ("#54b9ae" if i % 2 else "#ffdf99")
                draw.polygon(list(shape.polygon.exterior.coords), fill=ink)
    # Plain voussoirs fan out from the springing line around each half arch.
    arc = window.outline(segments=33)[1:-1]
    points = [(half + (x - window.center_x) * ppm, (height - h) * ppm) for x, h in arc]
    for thickness, colour in ((0.31, "#374f59"), (0.285, "#f4d99e"), (0.254, "#ac8057")):
        draw.line(points, fill=colour, width=round(thickness * ppm), joint="curve")
    for i, (a, b) in enumerate(zip(points[:-1], points[1:], strict=True)):
        draw.line(
            [a, b],
            fill=shade("#ecd3a6", jitter_factor((i, 1), amount=0.06)),
            width=round(0.24 * ppm),
        )
    wall.paste(field)
    return wall
