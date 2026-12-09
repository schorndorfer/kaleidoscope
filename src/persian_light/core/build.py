"""The steps of a build that any world can call (pl-8xw.6). Each writes into the world's folder
and returns manifest entries, their paths relative to it.

A space goes out in the renderers' frame: ``layout = to_engine(authored)``, then
``write_layout`` and ``write_space``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import trimesh
from PIL import Image

from persian_light.core.acoustics import Acoustics, impulse_response, room_acoustics, write_wav
from persian_light.core.ambience import SR, STEP_SECONDS, STEP_VARIANTS, sounds
from persian_light.core.frame import as_placed
from persian_light.core.layout import Layout
from persian_light.core.mesh import Mesh
from persian_light.core.space_gltf import SURFACE_TILES, space_scene, write_space_glb

IR_SAMPLE_RATE = 48000


def write_layout(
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


def write_space(
    out_dir: Path,
    layout: Layout,
    data: dict[str, Any],
    meshes: dict[str, Mesh],
    textures: dict[str, Image.Image],
    webp: dict[str, bytes] | None = None,
    **looks: Any,
) -> dict[str, Any]:
    """Write the whole of ``layout`` (in the renderers' frame) as one glTF, with ``data`` (from
    ``write_layout``) in its extras. ``meshes`` are as authored; ``webp`` gives textures to
    embed as they are (``write_space_glb``); ``looks`` go to ``space_scene``."""
    meshes = {asset: as_placed(layout, asset, m) for asset, m in meshes.items()}
    rel = f"spaces/{layout.id}.glb"
    scene = space_scene(layout, meshes, textures, extras=data, **looks)
    write_space_glb(out_dir / rel, scene, webp=webp)
    return {
        "id": f"{layout.id}-space",
        "kind": "space",
        "path": rel,
        "note": "the whole space as one glTF: metres, y up, x east, z south; layout in extras",
    }


def write_ambience(out_dir: Path) -> list[dict[str, Any]]:
    """The synthesized ambient loops and footsteps (core/ambience.py), as WAVs."""
    assets = []
    for name, samples in sounds().items():
        rel = f"ambience/{name}.wav"
        write_wav(out_dir / rel, samples, SR)
        entry: dict[str, Any] = {"id": f"sound-{name}", "kind": "sound", "path": rel}
        if name.startswith("steps-"):
            entry["params"] = {"variants": STEP_VARIANTS, "seconds_each": STEP_SECONDS}
        elif name.startswith("plop-"):
            entry["params"] = {"one_shot": True}
        else:
            entry["params"] = {"loop": True}
        assets.append(entry)
    return assets


def write_surfaces(out_dir: Path) -> list[dict[str, Any]]:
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


def with_bounds(out_dir: Path, entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Each mesh asset's bounding box in its own coordinates (y up, metres), so a viewer can
    tell where a placed mesh is before loading it (the web's streaming loads the nearest
    first, pl-tv7.4)."""
    for e in entries:
        if e["kind"] == "mesh" and str(e["path"]).endswith(".glb"):
            lo, hi = trimesh.load(out_dir / e["path"], force="scene").bounds
            e["bounds"] = [np.round(lo, 3).tolist(), np.round(hi, 3).tolist()]
    return entries
