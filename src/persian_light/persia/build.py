"""Build every Persian asset: glass, pattern SVGs, muqarnas, vaults, columns, carpets and
the Glass Hall layout. Paths in the returned entries are relative to this world's folder."""

from __future__ import annotations

import json
from dataclasses import asdict
from functools import cache
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageOps
from shapely.geometry import box

from persian_light.core import music
from persian_light.core.acoustics import write_wav
from persian_light.core.ambience import with_ambience
from persian_light.core.build import write_ambience, write_layout, write_space, write_surfaces
from persian_light.core.frame import as_placed, engine_panel, to_engine
from persian_light.core.gltf import write_glb
from persian_light.core.layout import COLUMN_RADIUS, Layout
from persian_light.core.mesh import Mesh
from persian_light.core.stairs import stair_mesh
from persian_light.core.tilings import TILINGS
from persian_light.persia import (
    dastgah,
    dome_wall,
    drafting,
    hammam_wall,
    lamps,
    lantern,
    resonance,
    vestibule_wall,
)
from persian_light.persia import first_playable as fp
from persian_light.persia.birds import SPECIES as BIRDS
from persian_light.persia.birds import bird_mesh, wing_mesh
from persian_light.persia.carpets import (
    CARPET_PALETTES,
    CarpetDesign,
    finish_carpet,
    render_carpet,
)
from persian_light.persia.columns import ColumnSpec, build_column
from persian_light.persia.courtyard import (
    COURT_BED_ASSET,
    COURT_FACADE_ASSET,
    POOL_TILES_ASSET,
    FacadeDesign,
    courtyard,
    render_facade,
    render_facade_recess,
    render_pool_tiles,
)
from persian_light.persia.divan import check as check_divan
from persian_light.persia.divan import load as load_divan
from persian_light.persia.dome import build_dome, dome_tiles
from persian_light.persia.garden import (
    PLANTING_ASSET,
    BedDesign,
    Planting,
    planting_mesh,
    render_bed,
)
from persian_light.persia.girih import DEFAULT_ORDER, grow_patch
from persian_light.persia.glass import (
    REFERENCE_PX_PER_M,
    GlassDesign,
    pattern_origin,
    render_glass,
    render_pattern,
    window_mask_and_frame,
)
from persian_light.persia.glass_hall import (
    BAY_SPAN,
    FACE_HEIGHT,
    HALL_BAYS,
    HALL_COLUMN_ASSET,
    HALL_NICHE,
    HALL_VAULTS_ASSET,
    HALL_WALL_ASSET,
    hall_carpet_size,
    hall_masonry,
)
from persian_light.persia.haft_rangi import render_hall_wall, render_spandrels
from persian_light.persia.hammam import (
    COLD_APART,
    COLD_DOME_ASSET,
    COLD_GLASS,
    COLUMN_COLORS,
    HAMMAM_COLUMN_ASSET,
    HAMMAM_VAULTS_ASSET,
    OCULI_GLASS,
    STAIR_ASSET,
    VAULT_COLORS,
    chain_to_arch,
    oculus,
    render_oculi,
)
from persian_light.persia.hammam import (
    PASSAGE_ASSET as HAMMAM_PASSAGE_ASSET,
)
from persian_light.persia.hammam import (
    WALL as HAMMAM_WALL,
)
from persian_light.persia.hammam import (
    door as hammam_door,
)
from persian_light.persia.iwan import build_iwan, dims, iwan_tiles
from persian_light.persia.manuscript import PageDesign, render_page
from persian_light.persia.muqarnas import build_mesh
from persian_light.persia.nasir_al_mulk import (
    COURT_WALL,
    DOME,
    DOME_ASSET,
    IWAN,
    IWAN_ASSET,
    VESTIBULE_DOOR,
    VESTIBULE_HEIGHT,
    nasir_al_mulk,
)
from persian_light.persia.pattern import DEFAULT_ANGLE, star_pattern
from persian_light.persia.svg import girih_svg, muqarnas_plan_svg, pattern_svg
from persian_light.persia.tiles import render_tile
from persian_light.persia.trees import ALL_TREES, tree_mesh
from persian_light.persia.vaults import build_vaults, matte_parts, vault_tiles
from persian_light.persia.windows import GLASS_HALL_PANEL

# Glass designs for the Glass Hall windows. The first one is the default in the web app.
GLASS_PRESETS: dict[str, GlassDesign] = {
    "hall-8fold-shiraz": GlassDesign("4.8.8", 62, "Shiraz"),
    "hall-12fold-isfahan": GlassDesign("3.12.12", 62, "Isfahan"),
    "hall-6fold-kashan": GlassDesign("6.6.6", 70, "Kashan"),
    "hall-4612-shiraz": GlassDesign("4.6.12", 66, "Shiraz", star_radius_px=30),
    "hall-girih-isfahan": GlassDesign("girih", 54, "Isfahan", star_radius_px=36),
    "hall-girih-kashan": GlassDesign("girih", 54, "Kashan", star_radius_px=30),
    # Penrose rhombs (pl-rgs): never repeating, tenfold rosettes at 36°.
    "hall-penrose-isfahan": GlassDesign(
        "penrose", 36, "Isfahan", star_radius_px=19
    ),  # edge: as the table draws it
    # Girih within girih (pl-1gd): the Darb-i Imam's subdivision, large decagons about a metre
    # round.
    "hall-darb-i-imam-isfahan": GlassDesign("darb-i-imam", 54, "Isfahan", star_radius_px=12),
}

# Glass for the dome's drum: sixteen windows round it, one texture wrapped round the ring.
DOME_GLASS_PRESETS: dict[str, GlassDesign] = {
    "drum-12fold-isfahan": GlassDesign("3.12.12", 62, "Isfahan", star_radius_px=26),
    "drum-8fold-kashan": GlassDesign("4.8.8", 62, "Kashan", star_radius_px=24),
}
DRUM_PX_PER_M = 150

SVG_BOUNDS = (0.0, 0.0, 12.0, 8.0)


# The hub's shadow lamp (pl-tv7.8.1): its shade's pattern, unmasked, to wrap round it.
SHADE_PRESETS: dict[str, GlassDesign] = {
    "shade-8fold-isfahan": GlassDesign("4.8.8", 62, "Isfahan", star_radius_px=46),
}
SHADE_SIZE_PX = (1024, 256)  # round the shade by its height: a cylinder 4 radii round


def _build_shades(out_dir: Path) -> list[dict[str, Any]]:
    (out_dir / "glass").mkdir(parents=True, exist_ok=True)
    assets = []
    for name, design in SHADE_PRESETS.items():
        rel = f"glass/{name}.png"
        render_pattern(design, SHADE_SIZE_PX).save(out_dir / rel, optimize=True)
        assets.append({"id": name, "kind": "shade", "path": rel, "params": asdict(design)})
    return assets


def _build_glass(out_dir: Path) -> list[dict[str, Any]]:
    panel = GLASS_HALL_PANEL
    (out_dir / "glass").mkdir(parents=True, exist_ok=True)
    assets = []
    for name, design in GLASS_PRESETS.items():
        rel = f"glass/{name}.png"
        render_glass(panel, design, floral_sashes=name == "hall-8fold-shiraz").save(
            out_dir / rel, optimize=True
        )
        assets.append(
            {
                "id": name,
                "kind": "glass",
                "path": rel,
                "params": asdict(design),
                "panel": {"x0": panel.x0, "x1": panel.x1, "y0": panel.y0, "y1": panel.y1},
                "windows": [asdict(w) for w in panel.windows],
            }
        )
    # The hall's windows without glass, for patterns drawn at the drafting table (pl-aul.3).
    mask, frame, head = window_mask_and_frame(panel)
    mask.save(out_dir / "glass/hall-window-mask.png", optimize=True)
    frame.save(out_dir / "glass/hall-window-frame.png", optimize=True)
    head.save(out_dir / "glass/hall-window-head.png", optimize=True)
    assets.append(
        {
            "id": "hall-window",
            "kind": "glass-frame",
            "path": "glass/hall-window-frame.png",
            "mask": "glass/hall-window-mask.png",
            "head": "glass/hall-window-head.png",
            "params": {
                "origin": pattern_origin(panel).tolist(),
                "px_per_m": panel.px_per_m,
                "reference_px_per_m": REFERENCE_PX_PER_M,
                "star_radius_px": GlassDesign("", 0, "").star_radius_px,
                "windows": drafting.window_strips(_layout()),
                "niche": resonance.port_params(),  # the first resonance's (pl-0z9.4)
            },
            "note": "the hall's east windows without glass: draw a pattern centred at origin, "
            "its largest polygons star_radius_px × px_per_m / reference_px_per_m round, keep "
            "it where the mask is opaque, and lay the frame over it (or, for a window set at "
            "the table, head: the frame with its arch's head open, pl-0z9.4); windows: each "
            "one's strip of the picture (u0 to u1, left to right), north to south, to set one "
            "at a time; niche: where the first resonance's light is traced to, in plan "
            "(persia/resonance.py, z north: negate z in the renderers' frame)",
        }
    )
    drum = DOME.panel(px_per_m=DRUM_PX_PER_M)
    for name, design in DOME_GLASS_PRESETS.items():
        rel = f"glass/{name}.png"
        render_glass(drum, design).save(out_dir / rel, optimize=True)
        assets.append(
            {
                "id": name,
                "kind": "glass",
                "path": rel,
                "params": asdict(design),
                "panel": {"x0": drum.x0, "x1": drum.x1, "y0": drum.y0, "y1": drum.y1},
                "note": "the dome's drum unrolled: x round it, y up from its foot",
            }
        )
    for room_id, glass_id in (("hammam", OCULI_GLASS), ("sarbineh", COLD_GLASS)):
        room = _layout().room(room_id)
        rel = f"glass/{glass_id}.png"
        render_oculi(room).save(out_dir / rel, optimize=True)
        _, (x0, x1, y0, y1) = room.skylight_plane()
        assets.append(
            {
                "id": glass_id,
                "kind": "glass",
                "path": rel,
                "params": {"tiling": "oculi", "contact_angle": 0, "palette": "hammam"},
                "panel": {"x0": x0, "x1": x1, "y0": y0, "y1": y1},
                "note": f"the {room_id}'s skylight seen from below: x along world x, y along "
                "world z",
            }
        )
    return assets


@cache
def _layout() -> Layout:
    """The complex, with the ambient sound its architecture implies (core/ambience.py)."""
    return with_ambience(nasir_al_mulk(tuple(GLASS_PRESETS), CARPET_IDS, tuple(DOME_GLASS_PRESETS)))


def _hammam_meshes() -> dict[str, Any]:
    """The hammam's vaults (an oculus at every crown), columns and stair."""
    layout = _layout()
    grid = layout.room("hammam").bays
    assert grid is not None
    return {
        HAMMAM_VAULTS_ASSET: build_vaults(grid, oculus=oculus(), colors=VAULT_COLORS),
        HAMMAM_COLUMN_ASSET: build_column(
            ColumnSpec(height=grid.spring, radius=COLUMN_RADIUS), colors=COLUMN_COLORS
        ),
        STAIR_ASSET: stair_mesh(layout.room("stair")),
        COLD_DOME_ASSET: build_dome(layout.room("sarbineh").dome),
        HAMMAM_PASSAGE_ASSET: dome_wall.passage_mesh(
            hammam_door(0.0),
            HAMMAM_WALL,
            colours=hammam_wall.PASSAGE,
            skirting=hammam_wall.HOT.dado,
            edge=hammam_wall.HOT.edge,
        ),
    }


def _build_hammam(out_dir: Path) -> list[dict[str, Any]]:
    notes = {
        HAMMAM_VAULTS_ASSET: "world coordinates, from the hammam's floor: place at its level; "
        "an eight-pointed oculus at every crown, under the skylight's glass",
        HAMMAM_COLUMN_ASSET: "y up; standing at the origin on the floor; drawn once per column",
        STAIR_ASSET: "treads, risers and soffit of the hammam's stair, in world position: "
        "place at the origin",
        COLD_DOME_ASSET: "the cold hall's pendentives, drum and dome, open at the crown, in world "
        "position from its floor: place at its level",
        HAMMAM_PASSAGE_ASSET: "the lining of each door through the walls between the baths' rooms, "
        "as dome-passage: placed at each passage's east face, turned to run west",
    }
    out = []
    for asset, mesh in _hammam_meshes().items():
        rel = f"hammam/{asset}.glb"
        write_glb(as_placed(_layout(), asset, mesh), out_dir / rel)
        out.append(
            {
                "id": asset,
                "kind": "mesh",
                "path": rel,
                "units": "m",
                "faces": len(mesh.faces),
                "note": notes[asset],
            }
        )
    return out


def _build_svgs(out_dir: Path) -> list[dict[str, Any]]:
    (out_dir / "patterns").mkdir(parents=True, exist_ok=True)
    assets = []
    for tiling in TILINGS:
        angle = DEFAULT_ANGLE[tiling]
        cells = star_pattern(tiling, angle, SVG_BOUNDS, origin=(6.0, 4.0))
        for construction in (False, True):
            suffix = "-construction" if construction else ""
            rel = f"patterns/{tiling}{suffix}.svg"
            (out_dir / rel).write_text(
                pattern_svg(cells, SVG_BOUNDS, "Isfahan", construction=construction)
            )
            assets.append(
                {
                    "id": f"{tiling}{suffix}",
                    "kind": "pattern-svg",
                    "path": rel,
                    "params": {"tiling": tiling, "contact_angle": angle, "palette": "Isfahan"},
                }
            )
    return assets


GIRIH_SVG_ORDERS: dict[str, tuple[str, ...]] = {
    "girih-decagon": DEFAULT_ORDER,
    "girih-hexagon": ("hexagon", "bowtie", "decagon", "pentagon", "rhombus"),
}


def _build_girih_svgs(out_dir: Path) -> list[dict[str, Any]]:
    (out_dir / "patterns").mkdir(parents=True, exist_ok=True)
    bounds = (-6.0, -4.0, 6.0, 4.0)
    assets = []
    for name, order in GIRIH_SVG_ORDERS.items():
        tiles = grow_patch(box(*bounds), order=order, center=(0.0, 0.0))
        for construction in (False, True):
            suffix = "-construction" if construction else ""
            rel = f"patterns/{name}{suffix}.svg"
            svg = girih_svg(tiles, bounds, "Isfahan", construction=construction)
            (out_dir / rel).write_text(svg)
            assets.append(
                {
                    "id": f"{name}{suffix}",
                    "kind": "pattern-svg",
                    "path": rel,
                    "params": {"tiling": "girih", "order": list(order), "palette": "Isfahan"},
                }
            )
    return assets


def _build_muqarnas(out_dir: Path) -> list[dict[str, Any]]:
    spec = HALL_NICHE
    mesh = build_mesh(spec)
    write_glb(as_placed(_layout(), "muqarnas-niche", mesh), out_dir / "muqarnas/niche.glb")
    (out_dir / "muqarnas/niche-plan.svg").write_text(muqarnas_plan_svg(spec))
    params = asdict(spec)
    return [
        {
            "id": "muqarnas-niche",
            "kind": "mesh",
            "path": "muqarnas/niche.glb",
            "params": params,
            "units": "m",
            "faces": len(mesh.faces),
            "note": "y up; opening faces -z; origin at the centre of the opening, on the floor",
        },
        {
            "id": "muqarnas-niche-plan",
            "kind": "plan-svg",
            "path": "muqarnas/niche-plan.svg",
            "params": params,
        },
    ]


@cache
def _dome_textures() -> dict[str, Image.Image]:
    return {"dome": render_tile(dome_tiles(DOME))}


def _build_iwan(out_dir: Path) -> list[dict[str, Any]]:
    mesh = build_iwan(IWAN)
    rel = f"iwan/{IWAN_ASSET}.glb"
    write_glb(as_placed(_layout(), IWAN_ASSET, mesh), out_dir / rel, _iwan_textures())
    d = dims(IWAN)
    return [
        {
            "id": IWAN_ASSET,
            "kind": "mesh",
            "path": rel,
            "units": "m",
            "faces": len(mesh.faces),
            "params": {**asdict(IWAN), "arch_spring": d.spring, "apex": d.apex, "top": d.top},
            "note": "tympanum, vault, pishtaq and shell round muqarnas-niche: place it as the "
            "niche is (opening toward -z unturned); the façade is at depth + thickness; "
            "placed in the nasir-al-mulk layout on the court's east wall",
        }
    ]


@cache
def _iwan_textures() -> dict[str, Image.Image]:
    return {p: render_tile(d) for p, d in iwan_tiles(IWAN).items()}


def _build_dome(out_dir: Path) -> list[dict[str, Any]]:
    mesh = build_dome(DOME)
    rel = f"dome/{DOME_ASSET}.glb"
    write_glb(as_placed(_layout(), DOME_ASSET, mesh), out_dir / rel, _dome_textures())
    return [
        {
            "id": DOME_ASSET,
            "kind": "mesh",
            "path": rel,
            "units": "m",
            "faces": len(mesh.faces),
            "params": {"half": DOME.half, "spring": DOME.spring, "crown": DOME.crown},
            "note": "pendentives, drum and dome in world coordinates: place at the origin",
        }
    ]


def _hall_shell() -> Mesh:
    roof = build_vaults(HALL_BAYS)
    wall = hall_masonry()
    return Mesh(
        np.vstack((roof.vertices, wall.vertices)),
        np.vstack((roof.faces, wall.faces + len(roof.vertices))),
        np.vstack((roof.colors, wall.colors)),
        roof.face_parts + wall.face_parts,
        np.vstack((roof.uvs, wall.uvs)),
    )


@cache
def _vault_textures() -> dict[str, Image.Image]:
    """One repeat of the tilework for each part of the hall's vaults."""
    textures = {part: render_tile(design) for part, design in vault_tiles(HALL_BAYS).items()}
    textures["masonry"] = render_hall_wall(11.9, up=12)
    textures["spandrel"] = render_spandrels(GLASS_HALL_PANEL.windows[0], BAY_SPAN, FACE_HEIGHT)
    return textures


def _build_vaults(out_dir: Path) -> list[dict[str, Any]]:
    mesh = _hall_shell()
    rel = f"vaults/{HALL_VAULTS_ASSET}.glb"
    write_glb(
        as_placed(_layout(), HALL_VAULTS_ASSET, mesh),
        out_dir / rel,
        _vault_textures(),
        (*matte_parts(HALL_BAYS), "masonry"),
    )
    # The tile textures on their own too, for looking at; the .glb carries its own copies.
    for part, image in _vault_textures().items():
        image.save(out_dir / f"vaults/{HALL_VAULTS_ASSET}-{part}.png", optimize=True)
    return [
        {
            "id": HALL_VAULTS_ASSET,
            "kind": "mesh",
            "path": rel,
            "units": "m",
            "faces": len(mesh.faces),
            "params": {
                "bays": len(HALL_BAYS.bays()),
                "spring": HALL_BAYS.spring,
                "tiles": {p: asdict(d) for p, d in vault_tiles(HALL_BAYS).items()},
            },
            "note": "world coordinates: place at the origin; tiled parts are textured",
        }
    ]


def _build_trees(out_dir: Path) -> list[dict[str, Any]]:
    """The garden's cypresses and orange trees, a few variants of each, each instanced per tree."""
    assets = []
    for spec in ALL_TREES:
        mesh = tree_mesh(spec)
        rel = f"trees/{spec.asset}.glb"
        write_glb(mesh, out_dir / rel)
        assets.append(
            {
                "id": spec.asset,
                "kind": "mesh",
                "path": rel,
                "units": "m",
                "faces": len(mesh.faces),
                "params": asdict(spec),
                "note": "y up; standing at the origin on the ground; drawn once per tree",
            }
        )
    return assets


def _build_birds(out_dir: Path) -> list[dict[str, Any]]:
    """The garden's birds: a body and one spread wing per species (persia/birds.py)."""
    assets = []
    for sp in BIRDS:
        for asset, mesh, note in (
            (sp.body_asset, bird_mesh(sp), "facing +x; origin on the wings' hinge, above the feet"),
            (sp.wing_asset, wing_mesh(sp), "spread along -z, hinged on x; mirror for the other"),
        ):
            rel = f"birds/{asset}.glb"
            write_glb(mesh, out_dir / rel)
            assets.append(
                {
                    "id": asset,
                    "kind": "mesh",
                    "path": rel,
                    "units": "m",
                    "faces": len(mesh.faces),
                    "note": "y up; " + note,
                }
            )
    return assets


def _build_columns(out_dir: Path) -> list[dict[str, Any]]:
    spec = ColumnSpec(height=HALL_BAYS.spring, radius=COLUMN_RADIUS)
    mesh = build_column(spec)
    rel = f"columns/{HALL_COLUMN_ASSET}.glb"
    write_glb(mesh, out_dir / rel)
    return [
        {
            "id": HALL_COLUMN_ASSET,
            "kind": "mesh",
            "path": rel,
            "units": "m",
            "faces": len(mesh.faces),
            "params": asdict(spec),
            "note": "y up; standing at the origin on the floor; drawn once per column",
        }
    ]


# Carpet designs for the Glass Hall: central aisle first, then the two side-aisle designs.
CARPET_IDS = ("carpet-kashan", "carpet-isfahan", "carpet-tabriz")


def _build_carpets(out_dir: Path) -> list[dict[str, Any]]:
    (out_dir / "carpets").mkdir(parents=True, exist_ok=True)
    width, length = hall_carpet_size(HALL_BAYS)
    assets = []
    for asset_id, palette in zip(CARPET_IDS, CARPET_PALETTES, strict=True):
        design = CarpetDesign(palette, width, length)
        # Lossy WebP: the pile grain is noise PNG can't compress (2 MB a carpet, ~0.4 MB so);
        # its alpha (the fringes) stays lossless.
        rel = f"carpets/{asset_id}.webp"
        (out_dir / f"carpets/{asset_id}.png").unlink(missing_ok=True)  # the old format's
        finish_carpet(render_carpet(design), design).save(out_dir / rel, quality=90, method=6)
        assets.append({"id": asset_id, "kind": "carpet", "path": rel, "params": asdict(design)})
    return assets


def _build_courtyard_textures(out_dir: Path) -> list[dict[str, Any]]:
    """The courtyard's arcade façade (one bay, repeating) and the planting of its beds."""
    (out_dir / "courtyard").mkdir(parents=True, exist_ok=True)
    facade = FacadeDesign()
    facade_rel = f"courtyard/{COURT_FACADE_ASSET}.png"
    render_facade(facade).save(out_dir / facade_rel, optimize=True)
    # For renderers that light the arches' depth themselves (pl-psu.19): the bay with its
    # recesses unpainted, and the mask of where they are.
    open_rel = f"courtyard/{COURT_FACADE_ASSET}-open.png"
    render_facade(facade, painted=False).save(out_dir / open_rel, optimize=True)
    mask_rel = f"courtyard/{COURT_FACADE_ASSET}-recess.png"
    render_facade_recess(facade).save(out_dir / mask_rel, optimize=True)
    bed = courtyard().beds[0]
    bed_design = BedDesign(bed.width, bed.length, roses=0.0)  # the roses stand in 3D now
    bed_rel = f"courtyard/{COURT_BED_ASSET}.png"
    render_bed(bed_design).save(out_dir / bed_rel, optimize=True)
    tiles_rel = f"courtyard/{POOL_TILES_ASSET}.png"
    render_pool_tiles().save(out_dir / tiles_rel, optimize=True)
    planting = _court_planting()
    mesh = planting_mesh(planting)
    planting_rel = f"courtyard/{PLANTING_ASSET}.glb"
    write_glb(mesh, out_dir / planting_rel)
    return [
        {
            "id": COURT_FACADE_ASSET,
            "kind": "wall-texture",
            "path": facade_rel,
            "params": {**asdict(facade), "period": [facade.bay, facade.height]},
            "recess": {"albedo": open_rel, "mask": mask_rel, "depth": facade.recess},
            "note": "repeats every params.period metres along (x) and up (y) a wall; recess: "
            "the arches set back recess.depth m, for renderers that light the depth (the "
            "texture with its recesses unpainted, and their mask: white inside an opening)",
        },
        {"id": COURT_BED_ASSET, "kind": "bed", "path": bed_rel, "params": asdict(bed_design)},
        {
            "id": POOL_TILES_ASSET,
            "kind": "texture",
            "path": tiles_rel,
            "params": {"period": 1.0},
            "note": "the pools' floors and sides, seen through the water; repeats every metre",
        },
        {
            "id": PLANTING_ASSET,
            "kind": "mesh",
            "path": planting_rel,
            "units": "m",
            "faces": len(mesh.faces),
            "params": asdict(planting),
            "note": "y up; centred on a bed, on its planting's ground; drawn once per bed",
        },
    ]


def _court_planting() -> Planting:
    """The court's beds' planting (all four alike), clear of their trees' trunks."""
    layout = courtyard()
    bed = layout.beds[0]
    (bx, bz), (w, ln) = bed.center, (bed.width / 2, bed.length / 2)
    trunks = tuple(
        (round(t.center[0] - bx, 4), round(-(t.center[1] - bz), 4))  # plan y is world -z
        for t in layout.trees
        if abs(t.center[0] - bx) < w and abs(t.center[1] - bz) < ln
    )
    return Planting(bed.width, bed.length, clear_of=trunks)


# The Book's pages (pl-eg7): an opening page on the right (a Persian book opens right to left),
# then text pages for either side of a spread.
BOOK_PAGES = {
    "opening-right": PageDesign("opening", "right"),
    "text-right": PageDesign("text", "right"),
    "text-left": PageDesign("text", "left"),
}


def _build_book(out_dir: Path) -> list[dict[str, Any]]:
    """The Book's pages without their text, and where the text goes (pages.json), for the
    renderer to write the calligraphy in (persia/manuscript.py)."""
    (out_dir / "book").mkdir(parents=True, exist_ok=True)
    assets, layout = [], {}
    for name, design in BOOK_PAGES.items():
        image, boxes = render_page(design)
        rel = f"book/page-{name}.png"
        image.save(out_dir / rel, optimize=True)
        layout[name] = {
            "image": rel,
            "size_m": [design.width, design.height],
            "boxes": [asdict(b) for b in boxes],
        }
        assets.append(
            {"id": f"book-page-{name}", "kind": "book-page", "path": rel, "params": asdict(design)}
        )
    (out_dir / "book" / "pages.json").write_text(json.dumps(layout, indent=1))
    assets.append({"id": "book-pages", "kind": "book-layout", "path": "book/pages.json"})
    # The text the renderer writes in them: ghazals of Hafez, checked (persia/divan.py).
    divan = load_divan()
    problems = check_divan(divan)
    assert not problems, problems
    (out_dir / "book" / "divan.json").write_text(
        json.dumps(divan, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    assets.append({"id": "book-divan", "kind": "book-text", "path": "book/divan.json"})
    return assets


def _build_drafting(out_dir: Path) -> list[dict[str, Any]]:
    """The drafting table in the Glass Hall (persia/drafting.py): its mesh, and the tilings,
    palettes and reference stars the viewer draws patterns from."""
    (out_dir / "drafting").mkdir(parents=True, exist_ok=True)
    mesh = drafting.table_mesh()
    rel = f"drafting/{drafting.ASSET}.glb"
    write_glb(as_placed(_layout(), drafting.ASSET, mesh), out_dir / rel)
    data_rel = "drafting/drafting.json"
    (out_dir / data_rel).write_text(json.dumps(drafting.to_json(), separators=(",", ":")) + "\n")
    return [
        {
            "id": drafting.ASSET,
            "kind": "mesh",
            "path": rel,
            "units": "m",
            "faces": len(mesh.faces),
            "note": "y up; origin on the floor under the board's centre",
        },
        {"id": drafting.DATA_ASSET, "kind": "drafting", "path": data_rel},
    ]


def _lamps() -> dict[str, Mesh]:
    """The hanging oil lamps (persia/lamps.py), each on its own room's length of chain."""
    return {
        lamps.ASSET: lamps.lamp_mesh(HALL_BAYS.crown() - lamps.FLAME_HEIGHT),
        lamps.DOME_ASSET: lamps.lamp_mesh(lamps.dome_chain(DOME)),
        lamps.VESTIBULE_ASSET: lamps.lamp_mesh(VESTIBULE_HEIGHT - lamps.VESTIBULE_FLAME),
        lamps.HAMMAM_COLD_ASSET: lamps.lamp_mesh(
            lamps.dome_chain(_layout().room("sarbineh").dome, COLD_APART)
        ),
        lamps.HAMMAM_HOT_ASSET: lamps.lamp_mesh(chain_to_arch(_layout().room("hammam").bays)),
    }


def _lantern() -> Mesh:
    """The drafting table's lantern (persia/lantern.py), its chain up to the vault above it."""
    x, _, z = lantern.flame()
    return lantern.lantern_mesh(HALL_BAYS.height(x, z) - lantern.flame()[1])


def _build_lantern(out_dir: Path) -> list[dict[str, Any]]:
    """The drafting table's lantern: its mesh, told the ports' numbers, and its first glass
    (the table's opening design, as a strip once round the lantern)."""
    (out_dir / "lamps").mkdir(parents=True, exist_ok=True)
    (out_dir / "glass").mkdir(parents=True, exist_ok=True)
    mesh = _lantern()
    glass = render_pattern(lantern.OPENING, lantern.strip_px())
    glass_rel = f"glass/{lantern.GLASS_ASSET}.png"
    glass.save(out_dir / glass_rel, optimize=True)
    rel = f"lamps/{lantern.ASSET}.glb"
    write_glb(
        as_placed(_layout(), lantern.ASSET, mesh),
        out_dir / rel,
        textures={lantern.GLASS_ASSET: glass},
        matte=(lantern.GLASS_ASSET,),
    )
    return [
        {
            "id": lantern.ASSET,
            "kind": "mesh",
            "path": rel,
            "units": "m",
            "faces": len(mesh.faces),
            "note": "y up; origin at the flame; the panes' UVs are once round the glass strip",
            "params": lantern.port_params(),
        },
        {
            "id": lantern.GLASS_ASSET,
            "kind": "shade",
            "path": glass_rel,
            "params": asdict(lantern.OPENING),
        },
    ]


def _build_lamps(out_dir: Path) -> list[dict[str, Any]]:
    (out_dir / "lamps").mkdir(parents=True, exist_ok=True)
    assets = []
    for asset, mesh in _lamps().items():
        rel = f"lamps/{asset}.glb"
        write_glb(as_placed(_layout(), asset, mesh), out_dir / rel)
        assets.append(
            {
                "id": asset,
                "kind": "mesh",
                "path": rel,
                "units": "m",
                "faces": len(mesh.faces),
                "note": "y up; origin at the flame, its chain reaching what it hangs from",
            }
        )
    return assets


def _build_music(out_dir: Path) -> list[dict[str, Any]]:
    """The dastgāh modes as data, and each instrument playing Shur's scale up and back down
    (persia/dastgah.py, core/music.py): to hear the voices and the koron."""
    (out_dir / "music").mkdir(parents=True, exist_ok=True)
    rel = "music/dastgah.json"
    (out_dir / rel).write_text(json.dumps(dastgah.to_json(), indent=2, ensure_ascii=False) + "\n")
    assets: list[dict[str, Any]] = [
        {
            "id": "dastgah-modes",
            "kind": "music",
            "path": rel,
            "note": "modes as cents above a tonic",
        }
    ]
    mode, tonic = dastgah.MODES["shur"]
    up = list(range(8))
    notes = [(d, 0.42 * i) for i, d in enumerate(up + up[-2::-1])]
    for name, voice in dastgah.INSTRUMENTS.items():
        if isinstance(voice, music.Strike):
            play = lambda f, s, seed, v=voice: music.strike(f, s, v, seed)  # noqa: E731
        else:
            play = lambda f, s, seed, v=voice: music.pluck(f, s, v, seed)  # noqa: E731
        samples = music.phrase(mode, dastgah.TONICS_HZ[tonic], notes, play)
        wav = f"music/{name}-shur.wav"
        write_wav(out_dir / wav, samples, music.SAMPLE_RATE)
        assets.append(
            {
                "id": f"music-{name}-shur",
                "kind": "music",
                "path": wav,
                "params": {"instrument": name, "mode": "shur", "tonic": tonic},
            }
        )
    # The niche's answer (pl-0z9.4): a setar phrase in Shur, rising to the fourth and coming
    # down to rest on the tonic, unhurried, as a reply rather than a scale.
    niche = [(0, 0.0), (1, 0.6), (2, 1.0), (3, 1.7), (2, 2.5), (3, 2.85), (4, 3.3)]
    niche += [(3, 4.3), (2, 4.75), (1, 5.2), (2, 5.9), (1, 6.3), (0, 7.0)]
    setar = dastgah.INSTRUMENTS["setar"]
    samples = music.phrase(
        mode,
        dastgah.TONICS_HZ[tonic],
        niche,
        lambda f, s, seed: music.pluck(f, s, setar, seed),
        ring=2.5,
    )
    wav = "music/setar-shur-niche.wav"
    write_wav(out_dir / wav, samples, music.SAMPLE_RATE)
    assets.append(
        {
            "id": "music-setar-shur-niche",
            "kind": "music",
            "path": wav,
            "params": {"instrument": "setar", "mode": "shur", "tonic": tonic, "for": "niche"},
        }
    )
    return assets


def _build_layouts(out_dir: Path) -> list[dict[str, Any]]:
    """The connected spaces as one layout (vestibule, court, iwan, hall, dome, hammam), its
    acoustics, and the same as one glTF file for other engines and tools."""
    layout = to_engine(_layout())  # the renderers' frame (pl-5xc)
    # The space's reverb is the hall's, where the voice is; each room also gets its own.
    data, entries = write_layout(out_dir, layout, acoustics_rooms={"hall"})
    meshes = {
        "muqarnas-niche": build_mesh(HALL_NICHE),
        HALL_VAULTS_ASSET: _hall_shell(),
        HALL_COLUMN_ASSET: build_column(ColumnSpec(height=HALL_BAYS.spring, radius=COLUMN_RADIUS)),
        DOME_ASSET: build_dome(DOME),
        dome_wall.PASSAGE_ASSET: _dome_passage(),
        dome_wall.BASE_ASSET: _dome_base(),
        IWAN_ASSET: build_iwan(IWAN),
        **_hammam_meshes(),
        **{spec.asset: tree_mesh(spec) for spec in ALL_TREES},
        **{sp.body_asset: bird_mesh(sp) for sp in BIRDS},
        **{sp.wing_asset: wing_mesh(sp) for sp in BIRDS},
        PLANTING_ASSET: planting_mesh(_court_planting()),
        drafting.ASSET: drafting.table_mesh(),
        lantern.ASSET: _lantern(),
        **_lamps(),
    }
    textures = {
        p.stem: Image.open(p)
        for folder in ("glass", "carpets", "courtyard")
        for p in (out_dir / folder).glob("*.png")
    }
    carpet_webp = {p.stem: p.read_bytes() for p in (out_dir / "carpets").glob("*.webp")}
    textures |= {stem: Image.open(out_dir / f"carpets/{stem}.webp") for stem in carpet_webp}
    space = write_space(
        out_dir,
        layout,
        data,
        meshes,
        textures,
        webp=carpet_webp,
        part_textures={
            HALL_VAULTS_ASSET: _vault_textures(),
            DOME_ASSET: _dome_textures(),
            IWAN_ASSET: _iwan_textures(),
            # The lantern's first glass, which drafting tables swap for the design drawn.
            lantern.ASSET: {
                lantern.GLASS_ASSET: render_pattern(lantern.OPENING, lantern.strip_px())
            },
        },
        wall_textures=_wall_textures(out_dir),
        matte_parts={HALL_VAULTS_ASSET: (*matte_parts(HALL_BAYS), "masonry")},
    )
    return [space, *entries]


def _wall_textures(out_dir: Path) -> dict[str, tuple[Image.Image, tuple[float, float]]]:
    """The court's arcade façade, painted (renderers that light its depth, as Godot's space
    shader does, take the recess images from the manifest), with the metres it repeats."""
    facade = FacadeDesign()
    image = Image.open(out_dir / f"courtyard/{COURT_FACADE_ASSET}.png")
    hall = Image.open(out_dir / f"vaults/{HALL_WALL_ASSET}.png")
    return {
        COURT_FACADE_ASSET: (image, (facade.bay, facade.height)),
        HALL_WALL_ASSET: (hall, HALL_WALL_PERIOD),
        dome_wall.ASSET: (dome_wall.render_wall(), DOME_WALL_PERIOD),
        vestibule_wall.ASSET: (vestibule_wall.render_wall(), VESTIBULE_WALL_PERIOD),
        hammam_wall.COLD_ASSET: (
            hammam_wall.render_wall(hammam_wall.COLD),
            _period(hammam_wall.COLD),
        ),
        hammam_wall.HOT_ASSET: (hammam_wall.render_wall(hammam_wall.HOT), _period(hammam_wall.HOT)),
    }


DOME_WALL_PERIOD = (2 * dome_wall.DESIGN.half, dome_wall.DESIGN.height)  # a whole wall
VESTIBULE_WALL_PERIOD = (2 * vestibule_wall.DESIGN.half, vestibule_wall.DESIGN.height)
HALL_WALL_PERIOD = (2.32, 8.0)  # metres along and up a wall: taller than any (7.2 m)


def _build_hall_wall(out_dir: Path) -> list[dict[str, Any]]:
    """The Glass Hall's walls (pl-51j.4): brick, a tiled frieze at the springing, pink
    plaster above."""
    (out_dir / "vaults").mkdir(parents=True, exist_ok=True)
    rel = f"vaults/{HALL_WALL_ASSET}.png"
    along, up = HALL_WALL_PERIOD
    render_hall_wall(HALL_BAYS.spring, along, up).save(out_dir / rel, optimize=True)
    return [
        {
            "id": HALL_WALL_ASSET,
            "kind": "wall-texture",
            "path": rel,
            "params": {"period": [along, up], "spring": HALL_BAYS.spring},
            "note": "repeats every params.period metres along (x) and up (y) a wall, from its foot",
        }
    ]


def _dome_passage() -> Mesh:
    return dome_wall.passage_mesh(VESTIBULE_DOOR.outline(), COURT_WALL)


def _dome_base() -> Mesh:
    return dome_wall.base_mesh(DOME, COURT_WALL, _layout().room("court").height - 0.5)


def _period(d: hammam_wall.BathWall) -> tuple[float, float]:
    return (2 * d.half, d.height)


def _build_hammam_walls(out_dir: Path) -> list[dict[str, Any]]:
    """The baths' walls (persia/hammam_wall.py), and the masks of their niches."""
    (out_dir / "hammam").mkdir(parents=True, exist_ok=True)
    out = []
    for asset, d, hall in (
        (hammam_wall.COLD_ASSET, hammam_wall.COLD, "cold hall"),
        (hammam_wall.HOT_ASSET, hammam_wall.HOT, "hot hall"),
    ):
        rel, mask_rel = f"hammam/{asset}.png", f"hammam/{asset}-recess.png"
        hammam_wall.render_wall(d).save(out_dir / rel, optimize=True)
        hammam_wall.render_mask(d).save(out_dir / mask_rel, optimize=True)
        out.append(
            {
                "id": asset,
                "kind": "wall-texture",
                "path": rel,
                "params": {"period": list(_period(d))},
                "recess": {"albedo": rel, "mask": mask_rel, "depth": d.depth},
                "note": f"a whole wall of the baths' {hall}, corner to corner; recess: "
                "the niches set back recess.depth m, as the vestibule's",
            }
        )
    return out


def _build_vestibule_wall(out_dir: Path) -> list[dict[str, Any]]:
    """The vestibule's walls (persia/vestibule_wall.py), and the mask of their niches."""
    (out_dir / "vestibule").mkdir(parents=True, exist_ok=True)
    rel = f"vestibule/{vestibule_wall.ASSET}.png"
    mask_rel = f"vestibule/{vestibule_wall.ASSET}-recess.png"
    vestibule_wall.render_wall().save(out_dir / rel, optimize=True)
    vestibule_wall.render_mask().save(out_dir / mask_rel, optimize=True)
    return [
        {
            "id": vestibule_wall.ASSET,
            "kind": "wall-texture",
            "path": rel,
            "params": {"period": list(VESTIBULE_WALL_PERIOD)},
            "recess": {"albedo": rel, "mask": mask_rel, "depth": vestibule_wall.DESIGN.depth},
            "note": "a whole wall of the vestibule, corner to corner; recess: "
            "the niches set back recess.depth m, as the court's facade's arches",
        }
    ]


def _build_dome_wall(out_dir: Path) -> list[dict[str, Any]]:
    """The dome chamber's walls (persia/dome_wall.py), and the mask of their set-back arches."""
    (out_dir / "dome").mkdir(parents=True, exist_ok=True)
    rel, mask_rel = f"dome/{dome_wall.ASSET}.png", f"dome/{dome_wall.ASSET}-recess.png"
    dome_wall.render_wall().save(out_dir / rel, optimize=True)
    dome_wall.render_mask().save(out_dir / mask_rel, optimize=True)
    passage, passage_rel = _dome_passage(), f"dome/{dome_wall.PASSAGE_ASSET}.glb"
    write_glb(as_placed(_layout(), dome_wall.PASSAGE_ASSET, passage), out_dir / passage_rel)
    base, base_rel = _dome_base(), f"dome/{dome_wall.BASE_ASSET}.glb"
    write_glb(as_placed(_layout(), dome_wall.BASE_ASSET, base), out_dir / base_rel)
    return [
        {
            "id": dome_wall.ASSET,
            "kind": "wall-texture",
            "path": rel,
            "params": {"period": list(DOME_WALL_PERIOD)},
            "recess": {"albedo": rel, "mask": mask_rel, "depth": dome_wall.DESIGN.depth},
            "note": "a whole wall of the dome chamber, corner to corner; recess: "
            "the arches set back recess.depth m, as the court's facade's",
        },
        {
            "id": dome_wall.PASSAGE_ASSET,
            "kind": "mesh",
            "path": passage_rel,
            "units": "m",
            "faces": len(passage.faces),
            "note": "the lining of the chamber's door through its wall (and the vestibule's); "
            "y up, origin on the floor at the room's face",
        },
        {
            "id": dome_wall.BASE_ASSET,
            "kind": "mesh",
            "path": base_rel,
            "units": "m",
            "faces": len(base.faces),
            "note": "the chamber's outside under its drum, its faces looking in; y up, origin on "
            "the floor in the chamber's middle",
        },
    ]


def _build_first_playable(out_dir: Path, connected: dict[str, Any]) -> list[dict[str, Any]]:
    """The first playable's layout (the connected spaces, one arch broken), its glass (the
    shards, every candidate, the hall's glass without that arch) and the hidden panel.
    Shares the connected spaces' acoustics."""
    glass_dir = out_dir / "glass"
    glass_dir.mkdir(parents=True, exist_ok=True)
    panel = fp.broken_panel()
    target = render_glass(panel, fp.TARGET)
    # In the renderers' frame (pl-5xc) the hall's wall runs the other way: each panel's
    # rectangle is mirrored along it (core.frame.engine_panel), and so is its glass, exactly.
    engine = engine_panel(panel)
    rect = {"x0": engine.x0, "x1": engine.x1, "y0": engine.y0, "y1": engine.y1}
    assets = []

    def add(asset_id: str, image: Image.Image, params: dict[str, Any], rect=rect) -> None:
        rel = f"glass/{asset_id}.png"
        ImageOps.mirror(image).save(out_dir / rel, optimize=True)
        assets.append(
            {"id": asset_id, "kind": "glass", "path": rel, "params": params, "panel": rect}
        )

    add(fp.OPEN, fp.render_open(), {"tiling": "open", "contact_angle": 0, "palette": "clear"})
    for asset_id, design in fp.candidates().items():
        add(asset_id, fp.with_shards(render_glass(panel, design), target), asdict(design))
    main = fp.main_panel()
    em = engine_panel(main)
    add(fp.MAIN_GLASS, render_glass(main, GLASS_PRESETS["hall-8fold-shiraz"]),
        asdict(GLASS_PRESETS["hall-8fold-shiraz"]),
        rect={"x0": em.x0, "x1": em.x1, "y0": em.y0, "y1": em.y1})  # fmt: skip
    (out_dir / "textures").mkdir(parents=True, exist_ok=True)
    rel = f"textures/{fp.FLOOR_SHARDS}.png"
    # Reflected in z: the image turned top to bottom, its rectangle's z reflected.
    ImageOps.flip(fp.render_floor_shards()).save(out_dir / rel, optimize=True)
    x0, x1, authored_z0, authored_z1 = fp.floor_rect()
    z0, z1 = -authored_z1, -authored_z0
    note = "the broken window's shards on the floor: image right is plan +x, down is plan +z"
    assets.append({"id": fp.FLOOR_SHARDS, "kind": "texture", "path": rel,
                   "rect": {"x0": x0, "x1": x1, "z0": z0, "z1": z1}, "note": note})  # fmt: skip
    rel = f"textures/{fp.INSCRIPTION}.png"
    fp.render_inscription().save(out_dir / rel, optimize=True)
    note = "the first playable's hidden panel, shown by the restored window's light"
    assets.append({"id": fp.INSCRIPTION, "kind": "texture", "path": rel, "note": note})

    authored = fp.first_playable(_layout())
    layout = to_engine(authored)
    data = layout.to_json()
    data["acoustics"] = connected["acoustics"]
    data["puzzle"] = fp.engine_puzzle_json(authored)
    # Its rooms are the connected spaces', so their baked light is too (blender/bake_bounce.py
    # bakes the connected spaces; the viewer loads a space's own bake by default).
    data["bake"] = _layout().id
    rel = f"layouts/{layout.id}.json"
    (out_dir / rel).write_text(json.dumps(data, indent=2) + "\n")
    return [*assets, {"id": layout.id, "kind": "layout", "path": rel, "name": layout.name}]


def build_assets(out_dir: Path) -> list[dict[str, Any]]:
    """Write this world's assets into ``out_dir`` and return their manifest entries."""
    out_dir.mkdir(parents=True, exist_ok=True)
    return (
        _build_glass(out_dir)
        + _build_shades(out_dir)
        + _build_svgs(out_dir)
        + _build_girih_svgs(out_dir)
        + _build_muqarnas(out_dir)
        + _build_vaults(out_dir)
        + _build_hall_wall(out_dir)
        + _build_dome(out_dir)
        + _build_dome_wall(out_dir)
        + _build_vestibule_wall(out_dir)
        + _build_hammam_walls(out_dir)
        + _build_iwan(out_dir)
        + _build_hammam(out_dir)
        + _build_columns(out_dir)
        + _build_trees(out_dir)
        + _build_birds(out_dir)
        + _build_carpets(out_dir)
        + write_ambience(out_dir)
        + _build_music(out_dir)
        + _build_drafting(out_dir)
        + _build_lamps(out_dir)
        + _build_lantern(out_dir)
        + _build_book(out_dir)
        + _build_courtyard_textures(out_dir)
        + write_surfaces(out_dir)
        + (layouts := _build_layouts(out_dir))
        + _build_first_playable(out_dir, _connected_json(out_dir, layouts))
    )


def _connected_json(out_dir: Path, entries: list[dict[str, Any]]) -> dict[str, Any]:
    entry = next(e for e in entries if e["kind"] == "layout")
    return json.loads((out_dir / entry["path"]).read_text())
