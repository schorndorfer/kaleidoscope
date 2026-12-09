"""Build every Persian asset: glass, pattern SVGs, muqarnas, vaults, columns, carpets and
the Glass Hall layout. Paths in the returned entries are relative to this world's folder."""

from __future__ import annotations

import json
import shutil
from dataclasses import asdict
from functools import cache
from pathlib import Path
from typing import Any

import numpy as np
import trimesh
from PIL import Image, ImageOps
from shapely.geometry import box

from persian_light.core import moon, music, weather
from persian_light.core.acoustics import Acoustics, impulse_response, room_acoustics, write_wav
from persian_light.core.ambience import SR as AMBIENCE_SR
from persian_light.core.ambience import STEP_SECONDS, STEP_VARIANTS, sounds, with_ambience
from persian_light.core.frame import engine_mesh, engine_panel, to_engine
from persian_light.core.gltf import write_glb
from persian_light.core.layout import COLUMN_RADIUS, Layout
from persian_light.core.space_gltf import SURFACE_TILES, space_scene, write_space_glb
from persian_light.core.stairs import stair_mesh
from persian_light.core.stars import BSC5_URL, galactic_matrix, star_table
from persian_light.core.sunlight import SHIRAZ_LATITUDE
from persian_light.core.tilings import TILINGS
from persian_light.persia import dastgah, drafting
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
    HALL_BAYS,
    HALL_COLUMN_ASSET,
    HALL_NICHE,
    HALL_VAULTS_ASSET,
    HALL_WALL_ASSET,
    hall_carpet_size,
)
from persian_light.persia.haft_rangi import render_hall_wall
from persian_light.persia.hammam import (
    COLD_DOME_ASSET,
    COLD_GLASS,
    COLUMN_COLORS,
    HAMMAM_COLUMN_ASSET,
    HAMMAM_VAULTS_ASSET,
    OCULI_GLASS,
    STAIR_ASSET,
    VAULT_COLORS,
    oculus,
    render_oculi,
)
from persian_light.persia.iwan import build_iwan, dims, iwan_tiles
from persian_light.persia.manuscript import PageDesign, render_page
from persian_light.persia.muqarnas import build_mesh
from persian_light.persia.nasir_al_mulk import DOME, DOME_ASSET, IWAN, IWAN_ASSET, nasir_al_mulk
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
    "hall-penrose-isfahan": GlassDesign("penrose", 36, "Isfahan", star_radius_px=19),  # edge: as the table draws it
    # Girih within girih (pl-1gd): the Darb-i Imam's subdivision, large decagons about a metre round.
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


def _build_sky(out_dir: Path) -> list[dict[str, Any]]:
    """The real night sky over Shiraz (pl-gdo.3): the Bright Star Catalogue as a float32
    table, a row per star (``core.stars.star_table``: equatorial unit vector, V magnitude,
    linear colour), for the hub, which shows the sky over the world last visited."""
    (out_dir / "sky").mkdir(parents=True, exist_ok=True)
    table = star_table()
    rel = "sky/stars.bin"
    (out_dir / rel).write_bytes(table.tobytes())
    params = {
        "count": len(table),
        "columns": ["x", "y", "z", "vmag", "r", "g", "b"],
        "source": f"Bright Star Catalogue, 5th Revised Ed. (Hoffleit & Warren 1991), {BSC5_URL}",
        "latitude": SHIRAZ_LATITUDE,
        "galactic": np.round(galactic_matrix(), 9).tolist(),  # equatorial -> galactic, rows
    }
    return [{"id": "stars", "kind": "stars", "path": rel, "params": params}]


def _build_clouds(out_dir: Path) -> list[dict[str, Any]]:
    """The clouds over the open courts (pl-2rl.1): the seamless noise both renderers read,
    and how they read it (``core.weather``), so the field is the same in each."""
    (out_dir / "sky").mkdir(parents=True, exist_ok=True)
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
    return [{"id": "clouds", "kind": "clouds", "path": rel, "params": params}]


def _build_moon(out_dir: Path) -> list[dict[str, Any]]:
    """The moon's face (pl-2rl.3): the grey map the sky shaders light by the phase, and its
    mean, so the markings ride on the light the core computes (``core.moon``)."""
    (out_dir / "sky").mkdir(parents=True, exist_ok=True)
    rel = "sky/moon.png"
    shutil.copyfile(moon.ALBEDO_PATH, out_dir / rel)
    params = {
        "mean": moon.albedo_mean(),
        "default_year": moon.DEFAULT_YEAR,
        "longitude": moon.SHIRAZ_LONGITUDE,
        "source": moon.ALBEDO_SOURCE,
    }
    return [{"id": "moon", "kind": "moon", "path": rel, "params": params}]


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
        render_glass(panel, design).save(out_dir / rel, optimize=True)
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
    mask, frame = window_mask_and_frame(panel)
    mask.save(out_dir / "glass/hall-window-mask.png", optimize=True)
    frame.save(out_dir / "glass/hall-window-frame.png", optimize=True)
    assets.append(
        {
            "id": "hall-window",
            "kind": "glass-frame",
            "path": "glass/hall-window-frame.png",
            "mask": "glass/hall-window-mask.png",
            "params": {
                "origin": pattern_origin(panel).tolist(),
                "px_per_m": panel.px_per_m,
                "reference_px_per_m": REFERENCE_PX_PER_M,
                "star_radius_px": GlassDesign("", 0, "").star_radius_px,
            },
            "note": "the hall's east windows without glass: draw a pattern centred at origin, "
            "its largest polygons star_radius_px × px_per_m / reference_px_per_m round, keep "
            "it where the mask is opaque, and lay the frame over it",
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


@cache
def _placed_assets() -> frozenset[str]:
    """The meshes a layout places as objects: they go out in the renderers' frame."""
    return frozenset(o.asset for o in _layout().objects)


def _engine(asset: str, mesh: Any) -> Any:
    """A mesh asset as the renderers read it: reflected into their frame if a layout places
    it (``core.frame.engine_mesh``, pl-5xc); trees, birds and columns stand as they are."""
    return engine_mesh(mesh) if asset in _placed_assets() else mesh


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
    }
    out = []
    for asset, mesh in _hammam_meshes().items():
        rel = f"hammam/{asset}.glb"
        write_glb(_engine(asset, mesh), out_dir / rel)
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
    write_glb(_engine("muqarnas-niche", mesh), out_dir / "muqarnas/niche.glb")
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
    write_glb(_engine(IWAN_ASSET, mesh), out_dir / rel, _iwan_textures())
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
    write_glb(_engine(DOME_ASSET, mesh), out_dir / rel, _dome_textures())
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


@cache
def _vault_textures() -> dict[str, Image.Image]:
    """One repeat of the tilework for each part of the hall's vaults."""
    return {part: render_tile(design) for part, design in vault_tiles(HALL_BAYS).items()}


def _build_vaults(out_dir: Path) -> list[dict[str, Any]]:
    mesh = build_vaults(HALL_BAYS)
    rel = f"vaults/{HALL_VAULTS_ASSET}.glb"
    write_glb(
        _engine(HALL_VAULTS_ASSET, mesh), out_dir / rel, _vault_textures(), matte_parts(HALL_BAYS)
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


IR_SAMPLE_RATE = 48000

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
    write_glb(_engine(drafting.ASSET, mesh), out_dir / rel)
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
    return assets


def _build_ambience(out_dir: Path) -> list[dict[str, Any]]:
    """The synthesized ambient loops and footsteps (core/ambience.py), as WAVs."""
    assets = []
    for name, samples in sounds().items():
        rel = f"ambience/{name}.wav"
        write_wav(out_dir / rel, samples, AMBIENCE_SR)
        entry: dict[str, Any] = {"id": f"sound-{name}", "kind": "sound", "path": rel}
        if name.startswith("steps-"):
            entry["params"] = {"variants": STEP_VARIANTS, "seconds_each": STEP_SECONDS}
        elif name.startswith("plop-"):
            entry["params"] = {"one_shot": True}
        else:
            entry["params"] = {"loop": True}
        assets.append(entry)
    return assets


def _build_layouts(out_dir: Path) -> list[dict[str, Any]]:
    """The connected spaces as one layout (vestibule, court, iwan, hall, dome, hammam), its
    acoustics, and the same as one glTF file for other engines and tools."""
    layout = to_engine(_layout())  # the renderers' frame (pl-5xc)
    # The space's reverb is the hall's, where the voice is; each room also gets its own.
    data, entries = _write_layout(out_dir, layout, acoustics_rooms={"hall"})
    authored_meshes = {
        "muqarnas-niche": build_mesh(HALL_NICHE),
        HALL_VAULTS_ASSET: build_vaults(HALL_BAYS),
        HALL_COLUMN_ASSET: build_column(ColumnSpec(height=HALL_BAYS.spring, radius=COLUMN_RADIUS)),
        DOME_ASSET: build_dome(DOME),
        IWAN_ASSET: build_iwan(IWAN),
        **_hammam_meshes(),
        **{spec.asset: tree_mesh(spec) for spec in ALL_TREES},
        **{sp.body_asset: bird_mesh(sp) for sp in BIRDS},
        **{sp.wing_asset: wing_mesh(sp) for sp in BIRDS},
        PLANTING_ASSET: planting_mesh(_court_planting()),
        drafting.ASSET: drafting.table_mesh(),
    }
    meshes = {asset: _engine(asset, m) for asset, m in authored_meshes.items()}
    textures = {
        p.stem: Image.open(p)
        for folder in ("glass", "carpets", "courtyard")
        for p in (out_dir / folder).glob("*.png")
    }
    carpet_webp = {p.stem: p.read_bytes() for p in (out_dir / "carpets").glob("*.webp")}
    textures |= {stem: Image.open(out_dir / f"carpets/{stem}.webp") for stem in carpet_webp}
    space_rel = f"spaces/{layout.id}.glb"
    scene = space_scene(
        layout,
        meshes,
        textures,
        extras=data,
        part_textures={
            HALL_VAULTS_ASSET: _vault_textures(),
            DOME_ASSET: _dome_textures(),
            IWAN_ASSET: _iwan_textures(),
        },
        wall_textures=_wall_textures(out_dir),
        matte_parts={HALL_VAULTS_ASSET: matte_parts(HALL_BAYS)},
    )
    write_space_glb(out_dir / space_rel, scene, webp=carpet_webp)
    return [
        {
            "id": f"{layout.id}-space",
            "kind": "space",
            "path": space_rel,
            "note": "the whole space as one glTF: metres, y up, x east, z south; layout in extras",
        },
        *entries,
    ]


def _wall_textures(out_dir: Path) -> dict[str, tuple[Image.Image, tuple[float, float]]]:
    """The court's arcade façade, painted (renderers that light its depth, as Godot's space
    shader does, take the recess images from the manifest), with the metres it repeats."""
    facade = FacadeDesign()
    image = Image.open(out_dir / f"courtyard/{COURT_FACADE_ASSET}.png")
    hall = Image.open(out_dir / f"vaults/{HALL_WALL_ASSET}.png")
    return {
        COURT_FACADE_ASSET: (image, (facade.bay, facade.height)),
        HALL_WALL_ASSET: (hall, HALL_WALL_PERIOD),
    }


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


def _write_layout(
    out_dir: Path, layout: Layout, acoustics_rooms: set[str] | None = None
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Write a layout's JSON with its acoustics and the impulse response for its reverb.
    Returns the JSON and the manifest entries."""
    (out_dir / "layouts").mkdir(parents=True, exist_ok=True)
    entries: list[dict[str, Any]] = []

    def write_ir(ir_id: str, acoustics: Acoustics) -> None:
        ir_rel = f"acoustics/{ir_id}.wav"
        write_wav(out_dir / ir_rel, impulse_response(acoustics, IR_SAMPLE_RATE), IR_SAMPLE_RATE)
        entries.append(
            {
                "id": ir_id,
                "kind": "impulse-response",
                "path": ir_rel,
                "params": {"sample_rate": IR_SAMPLE_RATE, "channels": 2},
            }
        )

    acoustics = room_acoustics(layout, rooms=acoustics_rooms)
    ir_id = f"{layout.id}-ir"
    write_ir(ir_id, acoustics)
    data = layout.to_json()
    data["acoustics"] = {**acoustics.to_json(), "impulse_response": ir_id}
    # And each room its own, for renderers that change the reverb as you walk between them
    # (a ringing dome, a close, wet hammam, an open court; pl-tv7.6). A room the space's own
    # reverb already describes shares its impulse response.
    rooms = {}
    for room in layout.rooms:
        same = acoustics_rooms == {room.id} or (acoustics_rooms is None and len(layout.rooms) == 1)
        own = acoustics if same else room_acoustics(layout, rooms={room.id})
        room_ir = ir_id if same else f"{layout.id}-{room.id}-ir"
        if not same:
            write_ir(room_ir, own)
        rooms[room.id] = {**own.to_json(), "impulse_response": room_ir}
    data["acoustics"]["rooms"] = rooms
    rel = f"layouts/{layout.id}.json"
    (out_dir / rel).write_text(json.dumps(data, indent=2) + "\n")
    return data, [*entries, {"id": layout.id, "kind": "layout", "path": rel, "name": layout.name}]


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


def _build_surfaces(out_dir: Path) -> list[dict[str, Any]]:
    """The generated plaster and stone paving (core/materials.py) as seamless tiles for the
    web viewer, which builds its own rooms (the space glb carries them already). Lossy WebP,
    as the carpets: their fine grain is noise PNG can't compress."""
    (out_dir / "textures").mkdir(parents=True, exist_ok=True)
    assets = []
    for material, make in SURFACE_TILES.items():
        tile = make()
        rel = f"textures/surface-{material}.webp"
        tile.image.save(out_dir / rel, quality=90, method=6)
        note = f"{material}: a seamless tile, {tile.metres} m each way (UVs in metres / metres)"
        params = {"material": material, "metres": tile.metres}
        assets.append(
            {
                "id": f"surface-{material}",
                "kind": "surface",
                "path": rel,
                "params": params,
                "note": note,
            }
        )
    return assets


def build_assets(out_dir: Path) -> list[dict[str, Any]]:
    """Write this world's assets into ``out_dir`` and return their manifest entries."""
    out_dir.mkdir(parents=True, exist_ok=True)
    return _with_bounds(
        out_dir,
        _build_glass(out_dir)
        + _build_shades(out_dir)
        + _build_sky(out_dir)
        + _build_clouds(out_dir)
        + _build_moon(out_dir)
        + _build_svgs(out_dir)
        + _build_girih_svgs(out_dir)
        + _build_muqarnas(out_dir)
        + _build_vaults(out_dir)
        + _build_hall_wall(out_dir)
        + _build_dome(out_dir)
        + _build_iwan(out_dir)
        + _build_hammam(out_dir)
        + _build_columns(out_dir)
        + _build_trees(out_dir)
        + _build_birds(out_dir)
        + _build_carpets(out_dir)
        + _build_ambience(out_dir)
        + _build_music(out_dir)
        + _build_drafting(out_dir)
        + _build_book(out_dir)
        + _build_courtyard_textures(out_dir)
        + _build_surfaces(out_dir)
        + (layouts := _build_layouts(out_dir))
        + _build_first_playable(out_dir, _connected_json(out_dir, layouts)),
    )


def _with_bounds(out_dir: Path, entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Each mesh asset's bounding box in its own coordinates (y up, metres), so a viewer can
    tell where a placed mesh is before loading it (the web's streaming loads the nearest
    first, pl-tv7.4)."""
    for e in entries:
        if e["kind"] == "mesh" and str(e["path"]).endswith(".glb"):
            lo, hi = trimesh.load(out_dir / e["path"], force="scene").bounds
            e["bounds"] = [np.round(lo, 3).tolist(), np.round(hi, 3).tolist()]
    return entries


def _connected_json(out_dir: Path, entries: list[dict[str, Any]]) -> dict[str, Any]:
    entry = next(e for e in entries if e["kind"] == "layout")
    return json.loads((out_dir / entry["path"]).read_text())
