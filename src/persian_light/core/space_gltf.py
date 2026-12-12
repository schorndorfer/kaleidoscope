"""A whole space as one glTF binary (.glb), for engines and tools beyond the web viewer.

The web viewer assembles a space from its layout and separate assets; Godot, Blender or a
glTF viewer want one file. This builds it from the same layout:

- floors (and niche floors) and walls with every opening cut out, triangulated with
  constrained Delaunay triangulation, in plain materials by surface (stone, plaster, ...);
- the layout's placed meshes (vaults, muqarnas, ...), each once, with textured parts (the
  vaults' tiles) as their own primitives;
- columns as nodes that share one mesh (instancing without extensions);
- carpets and glass panes (and skylights' glass) as textured quads, and a dome's drum
  windows as one textured ring, the glass with alpha cut-out (MASK);
- pools (water surface and stone rim) and garden beds (planting texture in a stone kerb);
- named nodes, metres, y up, in the frame of the layout given (an export's is the renderers':
  x east, z south, ``core.frame``), and the layout itself (views, walkable area,
  sounds, acoustics) in the scene's ``extras`` under ``persian_light``.

Light from the sun through the glass is the renderer's job: the file carries the glass
texture and where each pane is, which is what a renderer needs to trace it.
"""

from __future__ import annotations

import math
from collections.abc import Collection
from pathlib import Path
from typing import Any

import numpy as np
import shapely
import trimesh
from PIL import Image
from shapely.affinity import scale
from shapely.geometry import MultiPolygon, Point, Polygon
from shapely.ops import unary_union

from persian_light.core.gltf import (
    srgb_to_linear_u8,
    to_trimesh,
    to_trimeshes,
    with_vertex_color_material,
    with_webp_textures,
)
from persian_light.core.layout import Layout, Room, WallPlane, placed_node
from persian_light.core.materials import Tile, paving, plaster
from persian_light.core.mesh import Mesh

# Plain colours for each surface material (linear-ish sRGB, as the web viewer uses them).
MATERIAL_COLORS: dict[str, str] = {
    "stone": "#9a8266",
    "plaster": "#8a7560",
    "marble": "#c8b8a0",
    "wood": "#6b4a2e",
    "water": "#1f4a52",
}
# Surfaces with a generated texture (core/materials.py), repeating at true scale; the rest
# keep their plain colours.
SURFACE_TILES = {
    "plaster": lambda: plaster(MATERIAL_COLORS["plaster"]),
    "stone": lambda: paving(MATERIAL_COLORS["stone"]),
}
BED_SINK = 0.03  # the planting sits this far below the top of its kerb
KERB_WIDTH = 0.15
GLASS_OFFSET = 0.02  # m in front of the wall, as in the viewer
# Walls stand this far inside their room. Two rooms sharing a wall would otherwise put two
# surfaces in one plane, back to back, and a path tracer shading a point on one hits the
# other at no distance: every shadow ray blocked, the wall black (Cycles drew the Glass
# Hall's window wall black). Far below anything visible; far above a ray's offset.
WALL_INSET = 0.01  # m
VAULT_WALL_INSET = 0.001  # m
CARPET_LIFT = 0.012  # m above the floor


def space_scene(
    layout: Layout,
    meshes: dict[str, Mesh],
    textures: dict[str, Image.Image],
    glass: dict[str, str] | None = None,
    extras: dict[str, Any] | None = None,
    part_textures: dict[str, dict[str, Image.Image]] | None = None,
    wall_textures: dict[str, tuple[Image.Image, tuple[float, float]]] | None = None,
    matte_parts: dict[str, Collection[str]] | None = None,
) -> trimesh.Scene:
    """Everything in ``layout`` as a trimesh scene. ``meshes`` and ``textures`` are the
    world's assets by id; ``glass`` picks a design per window opening (default: its first);
    ``part_textures`` gives a placed mesh's parts their textures, by mesh id then part;
    ``wall_textures`` gives the textures rooms' walls name (``Room.wall_texture``), each with
    the metres [along, up] it repeats every."""
    scene = trimesh.Scene()
    glass = glass or {}

    for room in layout.rooms:
        _add_room(scene, room, wall_textures or {})

    # A mesh placed more than once (the muqarnas hood, in the hall and the iwan) is stored
    # once; its later placements are further nodes, named "<asset>#2" and so on.
    placed: dict[str, int] = {}
    for obj in layout.objects:
        if obj.asset not in meshes:
            continue
        transform = _translate(obj.position) @ _rotate_y(obj.rotation_y)
        count = placed[obj.asset] = placed.get(obj.asset, 0) + 1
        pieces = to_trimeshes(
            meshes[obj.asset],
            (part_textures or {}).get(obj.asset),
            (matte_parts or {}).get(obj.asset, ()),
        )
        for part, geom in pieces:
            name = placed_node(obj.asset, 1, part)
            if count == 1:
                scene.add_geometry(geom, node_name=name, geom_name=name, transform=transform)
            else:
                scene.graph.update(
                    frame_to=placed_node(obj.asset, count, part),
                    frame_from=scene.graph.base_frame,
                    geometry=name,
                    matrix=transform,
                )

    # Trees, like columns, share one mesh per kind (a tree without its mesh is left out).
    for i, t in enumerate(layout.trees):
        if t.asset not in meshes:
            continue
        node = f"tree-{i}"
        transform = _translate((t.center[0], t.base, t.center[1]))
        if t.asset in scene.geometry:
            scene.graph.update(
                frame_to=node, frame_from=scene.graph.base_frame, geometry=t.asset, matrix=transform
            )
        else:
            scene.add_geometry(
                to_trimesh(meshes[t.asset]), geom_name=t.asset, node_name=node, transform=transform
            )

    # Birds: a body and two wings each (the left mirrored), at the start of their rounds;
    # renderers move them (godot/birds.gd), so the nodes are named for them to find.
    for i, b in enumerate(layout.birds):
        if b.body not in meshes or b.wing not in meshes:
            continue
        x, y, z = b.stops[0].at
        at = _translate((x, y + b.stand, z))
        mirror = at @ np.diag([1.0, 1.0, -1.0, 1.0])
        for node, asset, m in (
            (f"bird-{i}-body", b.body, at),
            (f"bird-{i}-wing-r", b.wing, at),
            (f"bird-{i}-wing-l", b.wing, mirror),
        ):
            if asset in scene.geometry:
                scene.graph.update(
                    frame_to=node, frame_from=scene.graph.base_frame, geometry=asset, matrix=m
                )
            else:
                scene.add_geometry(
                    to_trimesh(meshes[asset]), geom_name=asset, node_name=node, transform=m
                )

    # Columns share one mesh per kind: added once, then referenced by further nodes.
    for i, c in enumerate(layout.all_columns()):
        node = f"column-{i}"
        transform = _translate((c.center[0], c.base, c.center[1]))
        if c.asset and c.asset in meshes:
            name = c.asset
            make = lambda c=c: to_trimesh(meshes[c.asset])  # noqa: E731
        else:
            name = f"column-cylinder-{c.radius}-{c.height}"
            make = lambda c=c: _cylinder(c.radius, c.height, c.material)  # noqa: E731
        if name in scene.geometry:
            scene.graph.update(
                frame_to=node, frame_from=scene.graph.base_frame, geometry=name, matrix=transform
            )
        else:
            scene.add_geometry(make(), geom_name=name, node_name=node, transform=transform)

    # Carpets: one textured quad per design and size, centred on the origin, shared by nodes.
    for i, carpet in enumerate(layout.carpets):
        image = textures.get(carpet.asset)
        if image is None:
            continue
        name = f"carpet-{carpet.asset}-{carpet.width}x{carpet.length}"
        transform = _translate((carpet.center[0], CARPET_LIFT, carpet.center[1]))
        if name in scene.geometry:
            scene.graph.update(
                frame_to=f"carpet-{i}",
                frame_from=scene.graph.base_frame,
                geometry=name,
                matrix=transform,
            )
        else:
            # The quad covers the image at the carpet's scale: an image taller than the
            # carpet (its fringes, transparent between the threads) reaches past its ends.
            hw = carpet.width / 2
            hl = max(carpet.length, carpet.width * image.height / image.width) / 2
            corners = [(-hw, 0.0, hl), (hw, 0.0, hl), (hw, 0.0, -hl), (-hw, 0.0, -hl)]
            masked = image.mode == "RGBA"
            quad = _textured_quad(corners, image, carpet.asset, up=(0, 1, 0), alpha_mask=masked)
            scene.add_geometry(quad, node_name=f"carpet-{i}", geom_name=name, transform=transform)

    for i, pool in enumerate(layout.pools):
        (x, z), w, ln = pool.center, pool.width / 2, pool.length / 2
        water = _flat(Polygon([(x - w, z - ln), (x + w, z - ln), (x + w, z + ln), (x - w, z + ln)]),
                      y=pool.base + pool.water_level)  # fmt: skip
        water.visual = _plain("water")
        scene.add_geometry(water, node_name=f"pool-{i}/water", geom_name=f"pool-{i}/water")
        rim = _frame(pool.footprint, pool.rim_width, pool.rim_height, "stone", pool.base)
        scene.add_geometry(rim, node_name=f"pool-{i}/rim", geom_name=f"pool-{i}/rim")

    for i, bed in enumerate(layout.beds):
        x0, z0, x1, z1 = bed.footprint.bounds
        image = textures.get(bed.asset)
        y = bed.kerb_height - BED_SINK
        if image is not None:
            corners = [(x0, y, z1), (x1, y, z1), (x1, y, z0), (x0, y, z0)]
            quad = _textured_quad(corners, image, bed.asset, up=(0, 1, 0))
            scene.add_geometry(quad, node_name=f"bed-{i}", geom_name=f"bed-{i}")
        kerb = _frame(bed.footprint, KERB_WIDTH, bed.kerb_height, "stone")
        scene.add_geometry(kerb, node_name=f"bed-{i}/kerb", geom_name=f"bed-{i}/kerb")
        # What grows in it: one mesh, shared by every bed planted alike.
        if bed.planting in meshes:
            node = f"bed-{i}/planting"
            transform = _translate((bed.center[0], y, bed.center[1]))
            if bed.planting in scene.geometry:
                scene.graph.update(
                    frame_to=node,
                    frame_from=scene.graph.base_frame,
                    geometry=bed.planting,
                    matrix=transform,
                )
            else:
                scene.add_geometry(
                    to_trimesh(meshes[bed.planting]),
                    geom_name=bed.planting,
                    node_name=node,
                    transform=transform,
                )

    for room in layout.rooms:
        for index, openings in room.openings.items():
            plane = room.wall_plane(index)
            for o in openings:
                if o.kind != "window" or o.panel is None or not o.glass:
                    continue
                design = glass.get(o.id, o.glass[0])
                image = textures.get(design)
                if image is None:
                    continue
                p = o.panel
                corners = [
                    _on_wall(plane, x, y, GLASS_OFFSET)
                    for x, y in ((p.x0, p.y0), (p.x1, p.y0), (p.x1, p.y1), (p.x0, p.y1))
                ]
                quad = _textured_quad(
                    corners, image, f"glass-{design}", up=plane.normal, alpha_mask=True
                )
                scene.add_geometry(quad, node_name=o.id, geom_name=o.id)
        if room.skylight is not None and room.skylight.glass:
            design = glass.get(room.skylight.id, room.skylight.glass[0])
            image = textures.get(design)
            if image is not None:
                plane, (x0, x1, y0, y1) = room.skylight_plane()
                corners = [
                    _on_wall(plane, x, y, GLASS_OFFSET)
                    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))
                ]
                quad = _textured_quad(
                    corners, image, f"glass-{design}", up=plane.normal, alpha_mask=True
                )
                scene.add_geometry(quad, node_name=room.skylight.id, geom_name=room.skylight.id)
        if room.dome is not None and room.dome_glass:
            design = glass.get(f"{room.id}-drum", room.dome_glass[0])
            image = textures.get(design)
            if image is not None:
                ring = _glass_ring(room.dome, image, f"glass-{design}")
                name = f"{room.id}-drum-glass"
                scene.add_geometry(ring, node_name=name, geom_name=name)

    scene.metadata["persian_light"] = extras if extras is not None else layout.to_json()
    return scene


def write_space_glb(path: Path, scene: trimesh.Scene, webp: dict[str, bytes] | None = None) -> None:
    """Write ``scene``; ``webp`` gives WebP bytes to embed for textures (by material name)
    in place of trimesh's PNGs."""
    path.parent.mkdir(parents=True, exist_ok=True)
    glb = with_vertex_color_material(scene.export(file_type="glb"))
    path.write_bytes(with_webp_textures(glb, webp or {}))


# --------------------------------------------------------------------------- rooms


def _add_room(
    scene: trimesh.Scene,
    room: Room,
    wall_textures: dict[str, tuple[Image.Image, tuple[float, float]]] | None = None,
) -> None:
    floor_poly = Polygon([(x, z) for x, z in room.floor])
    for index, openings in room.openings.items():
        for o in openings:
            if o.kind == "niche":
                floor_poly = floor_poly.union(_niche_floor(room.wall_plane(index), o))
    floor = _flat(floor_poly, y=room.level)
    floor.visual = _surface(room.materials["floor"], floor.vertices[:, [0, 2]])
    scene.add_geometry(floor, node_name=f"{room.id}/floor", geom_name=f"{room.id}/floor")
    if room.ceiling == "flat":  # vaults come as a placed mesh; open rooms have none
        v2, f = _triangles(room.polygon)
        v = np.column_stack([v2[:, 0], np.full(len(v2), room.level + room.height), v2[:, 1]])
        ceiling = _facing(v, f, (0, -1, 0))
        ceiling.visual = _surface(room.materials["ceiling"], v2)
        name = f"{room.id}/ceiling"
        scene.add_geometry(ceiling, node_name=name, geom_name=name)

    for i in range(0 if room.shell else len(room.walls())):  # a shell's walls are its mesh
        plane = room.wall_plane(i)
        shape = Polygon(room.wall_outline(i))
        holes = []
        for opening in room.openings.get(i, ()):
            hole = opening.polygon
            if opening.kind == "niche":
                # Let the plaster lap the rim by a few millimetres. Separate
                # draw calls can round a shared pixel in opposite directions.
                left, bottom, right, _ = hole.bounds
                hole = scale(hole, 0.999, 0.999, origin=((left + right) / 2, bottom))
            holes.append(hole)
        if holes:
            shape = shape.difference(unary_union(holes))
        # At the steep springing, a centimetre inward can lift the vault
        # above the wall lap. Keep a millimetre of separation for paired walls.
        inset = VAULT_WALL_INSET if room.bays else WALL_INSET
        # A niche has no opposing wall. Its rim lies on the actual wall plane.
        if any(o.kind == "niche" for o in room.openings.get(i, ())):
            inset = 0.0
        wall = _on_plane(shape, plane, inset)
        coords = _triangles(shape)[0]
        look = (wall_textures or {}).get(room.wall_texture or "")
        if look and i not in room.plain_walls:
            # The room's own texture (the court's arcades), repeating every period along and
            # up the wall from its end and its foot, as the web viewer draws it.
            image, period = look
            from_end = np.asarray(coords, dtype=float) + (room.wall_length(i) / 2, 0.0)
            wall.visual = trimesh.visual.TextureVisuals(
                uv=from_end / np.asarray(period),
                material=trimesh.visual.material.PBRMaterial(
                    name=room.wall_texture,
                    baseColorTexture=image,
                    metallicFactor=0.0,
                    roughnessFactor=0.9,
                ),
            )
        else:
            wall.visual = _surface(room.materials["walls"], coords)
        scene.add_geometry(wall, node_name=f"{room.id}/wall-{i}", geom_name=f"{room.id}/wall-{i}")


def _niche_floor(plane: WallPlane, niche) -> Polygon:
    xs = [x for ring in niche.outlines for x, _ in ring]
    x0, x1 = min(xs), max(xs)
    r, c = (x1 - x0) / 2, (x0 + x1) / 2
    o, u, n = (np.asarray(a) for a in (plane.origin, plane.u, plane.normal))
    centre = o + c * u
    disc = Point(centre[0], centre[2]).buffer(r, quad_segs=24)
    behind = Polygon(
        [
            tuple((o + x * u + d * n)[[0, 2]])
            for x, d in ((x0, 0), (x1, 0), (x1, -r - 0.01), (x0, -r - 0.01))
        ]
    )
    return disc.intersection(behind)


def _triangles(shape: Polygon | MultiPolygon) -> tuple[np.ndarray, np.ndarray]:
    """Constrained Delaunay triangulation of a polygon (with holes): 2D vertices, faces."""
    tris = shapely.constrained_delaunay_triangles(shape)
    verts: dict[tuple[float, float], int] = {}
    faces = []
    for t in tris.geoms:
        ids = []
        for x, y in list(t.exterior.coords)[:3]:
            key = (round(x, 9), round(y, 9))
            ids.append(verts.setdefault(key, len(verts)))
        faces.append(ids)
    return np.array(list(verts)), np.array(faces)


def _flat(shape: Polygon | MultiPolygon, y: float) -> trimesh.Trimesh:
    """A horizontal surface facing up."""
    v2, f = _triangles(shape)
    v = np.column_stack([v2[:, 0], np.full(len(v2), y), v2[:, 1]])
    return _facing(v, f, (0, 1, 0))


def _on_plane(
    shape: Polygon | MultiPolygon, plane: WallPlane, inset: float = 0.0
) -> trimesh.Trimesh:
    """A wall's 2D shape placed on its plane, facing into the room, ``inset`` into it."""
    v2, f = _triangles(shape)
    o, u, vv = (np.asarray(a) for a in (plane.origin, plane.u, plane.v))
    o = o + inset * np.asarray(plane.normal)
    v = o + np.outer(v2[:, 0], u) + np.outer(v2[:, 1], vv)
    return _facing(v, f, plane.normal)


def _on_wall(plane: WallPlane, x: float, y: float, d: float) -> tuple[float, float, float]:
    p = np.asarray(plane.origin) + x * np.asarray(plane.u) + y * np.asarray(plane.v)
    p = p + d * np.asarray(plane.normal)
    return (float(p[0]), float(p[1]), float(p[2]))


def _facing(v: np.ndarray, f: np.ndarray, normal) -> trimesh.Trimesh:
    """A mesh whose faces all point along ``normal``."""
    tri = v[f]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    flip = n @ np.asarray(normal, dtype=float) < 0
    f = f.copy()
    f[flip] = f[flip][:, [0, 2, 1]]
    normals = np.tile(np.asarray(normal, dtype=float), (len(v), 1))
    return trimesh.Trimesh(vertices=v, faces=f, vertex_normals=normals, process=False)


def _textured_quad(
    corners,
    image: Image.Image,
    material_name: str,
    up,
    alpha_mask: bool = False,
) -> trimesh.Trimesh:
    """Corners in order (u, v) = (0,0), (1,0), (1,1), (0,1); faces point along ``up``."""
    v = np.array(corners, dtype=float)
    f = np.array([[0, 1, 2], [0, 2, 3]])
    mesh = _facing(v, f, up)
    uv = np.array([[0, 0], [1, 0], [1, 1], [0, 1]], dtype=float)
    material = trimesh.visual.material.PBRMaterial(
        name=material_name,
        baseColorTexture=image,
        metallicFactor=0.0,
        roughnessFactor=0.9,
        alphaMode="MASK" if alpha_mask else "OPAQUE",
        alphaCutoff=0.5 if alpha_mask else None,
        doubleSided=alpha_mask,
    )
    mesh.visual = trimesh.visual.TextureVisuals(uv=uv, material=material)
    return mesh


def _glass_ring(
    dome, image: Image.Image, material_name: str, segments: int = 128
) -> trimesh.Trimesh:
    """The drum's windows as one textured ring just inside its wall, the texture wrapped
    round it as the viewer wraps it: x round from +x toward +z, y up from the drum's foot."""
    (cx, cz), r = dome.center, dome.half - GLASS_OFFSET - 0.01
    verts, uv, faces = [], [], []
    for i in range(segments + 1):
        t = 2 * math.pi * i / segments
        x, z = cx + r * math.cos(t), cz + r * math.sin(t)
        verts += [(x, dome.drum_foot, z), (x, dome.drum_top, z)]
        uv += [(i / segments, 0.0), (i / segments, 1.0)]
        if i < segments:
            a = 2 * i
            faces += [(a, a + 2, a + 1), (a + 1, a + 2, a + 3)]  # facing into the dome
    mesh = trimesh.Trimesh(np.array(verts), np.array(faces), process=False)
    material = trimesh.visual.material.PBRMaterial(
        name=material_name,
        baseColorTexture=image,
        metallicFactor=0.0,
        roughnessFactor=0.9,
        alphaMode="MASK",
        alphaCutoff=0.5,
        doubleSided=True,
    )
    mesh.visual = trimesh.visual.TextureVisuals(uv=np.array(uv), material=material)
    return mesh


_TILES: dict[str, Tile] = {}


def _surface(material: str, coords_m: np.ndarray) -> trimesh.visual.TextureVisuals:
    """A surface's material: its generated texture if it has one (SURFACE_TILES), repeating
    at true scale (``coords_m`` are each vertex's plan or wall coordinates in metres), else
    its plain colour."""
    if material not in SURFACE_TILES:
        return _plain(material)
    if material not in _TILES:
        _TILES[material] = SURFACE_TILES[material]()
    tile = _TILES[material]
    return trimesh.visual.TextureVisuals(
        uv=np.asarray(coords_m, dtype=float) / tile.metres,
        material=trimesh.visual.material.PBRMaterial(
            name=material,
            baseColorTexture=tile.image,
            metallicFactor=0.0,
            roughnessFactor=0.9,
        ),
    )


def _plain(material: str) -> trimesh.visual.TextureVisuals:
    # glTF's baseColorFactor is linear; our colours are sRGB, as textures and vertex colours
    # are (both converted on the way in), so convert this one too (pl-0md).
    h = MATERIAL_COLORS.get(material, "#808080").lstrip("#")
    srgb = np.array([[int(h[i : i + 2], 16) for i in (0, 2, 4)] + [255]], dtype=np.uint8)
    rgba = [int(v) for v in srgb_to_linear_u8(srgb)[0]]
    return trimesh.visual.TextureVisuals(
        material=trimesh.visual.material.PBRMaterial(
            name=material, baseColorFactor=rgba, metallicFactor=0.0, roughnessFactor=0.9
        )
    )


def _frame(
    outer: Polygon, width: float, height: float, material: str, base: float = 0.0
) -> trimesh.Trimesh:
    """A rectangular ring of stone ``width`` wide inside ``outer``, standing on the floor
    at ``base`` (a pool's rim, a bed's kerb), as four boxes."""
    x0, z0, x1, z1 = outer.bounds
    sides = [
        (x0, z0, x1, z0 + width),
        (x0, z1 - width, x1, z1),
        (x0, z0 + width, x0 + width, z1 - width),
        (x1 - width, z0 + width, x1, z1 - width),
    ]
    boxes = []
    for a, b, c, d in sides:
        box = trimesh.creation.box(extents=(c - a, height, d - b))
        box.apply_translation(((a + c) / 2, base + height / 2, (b + d) / 2))
        boxes.append(box)
    ring = trimesh.util.concatenate(boxes)
    ring.visual = _plain(material)
    return ring


def _translate(p) -> np.ndarray:
    m = np.eye(4)
    m[:3, 3] = p
    return m


def _translate_z(z: float) -> np.ndarray:
    return _translate((0.0, 0.0, z))


def _rotate_y(degrees: float) -> np.ndarray:
    # Matches three.js: positive angles turn counter-clockwise seen from above.
    return trimesh.transformations.rotation_matrix(math.radians(degrees), [0, 1, 0])


def _rotate_x_to_y() -> np.ndarray:
    """trimesh builds cylinders along z; stand them up along y."""
    return trimesh.transformations.rotation_matrix(-math.pi / 2, [1, 0, 0])


def _cylinder(radius: float, height: float, material: str) -> trimesh.Trimesh:
    """A plain column standing on the origin (trimesh builds cylinders centred, along z)."""
    cyl = trimesh.creation.cylinder(radius=radius, height=height, sections=32)
    cyl.apply_transform(_rotate_x_to_y() @ _translate_z(height / 2))
    cyl.visual = _plain(material)
    return cyl
