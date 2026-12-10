import json
import struct

import numpy as np
import pytest
from PIL import Image
from shapely.geometry import Point
from shapely.ops import unary_union

from persian_light.core.acoustics import room_acoustics
from persian_light.core.gltf import with_vertex_color_material
from persian_light.core.space_gltf import space_scene
from persian_light.persia.courtyard import (
    COURT_HEIGHT,
    COURT_X0,
    FACADE_BAY,
    FacadeDesign,
    courtyard,
    render_facade,
)
from persian_light.persia.garden import BedDesign, render_bed
from persian_light.persia.glass_hall import glass_hall


@pytest.fixture(scope="module")
def court():
    return courtyard()


def test_courtyard_shares_the_glass_halls_glass_wall(court):
    hall = glass_hall(("g",)).room("hall")
    room = court.room("court")
    assert room.polygon.bounds[0] == COURT_X0 == hall.polygon.bounds[2]
    assert room.open_to_sky and not hall.open_to_sky


def test_open_top_is_a_window_facing_down_over_the_whole_court(court):
    room = court.room("court")
    plane, (x0, x1, y0, y1) = room.sky()
    assert plane.normal == (0.0, -1.0, 0.0)  # into the court
    assert plane.origin[1] == COURT_HEIGHT
    # Its rectangle, mapped back to the plan, is the floor.
    corners = [plane.to_world(x, y) for x, y in ((x0, y0), (x1, y1))]
    bx0, bz0, bx1, bz1 = room.polygon.bounds
    assert corners[0][0] == pytest.approx(bx0) and corners[0][2] == pytest.approx(bz0)
    assert corners[1][0] == pytest.approx(bx1) and corners[1][2] == pytest.approx(bz1)
    sky = court.to_json()["rooms"][0]["sky"]
    assert sky["panel"] == {"x0": x0, "x1": x1, "y0": y0, "y1": y1}
    assert "sky" not in glass_hall(("g",)).to_json()["rooms"][0]


def test_every_wall_is_a_whole_number_of_facade_bays(court):
    room = court.room("court")
    for i in range(len(room.walls())):
        bays = room.wall_length(i) / FACADE_BAY
        assert bays == pytest.approx(round(bays))  # bays meet the corners (UVs start there)
    # Across the court an odd number, so a bay (and its arch) is centred on the pool's axis.
    assert round(room.wall_length(0) / FACADE_BAY) % 2 == 1


def test_chahar_bag_beds_lie_in_the_four_quarters_clear_of_the_pool(court):
    (pool,) = court.pools
    assert len(court.beds) == 4
    cx, cz = pool.center
    quarters = {(b.center[0] > cx, b.center[1] > cz) for b in court.beds}
    assert len(quarters) == 4
    room = court.room("court").polygon
    shapes = [pool.footprint, *(b.footprint for b in court.beds)]
    for i, a in enumerate(shapes):
        assert room.buffer(-1.0).contains(a)  # paving all round
        for b in shapes[i + 1 :]:
            assert a.distance(b) > 1.5  # paths between them


def test_pool_and_beds_are_not_walkable_but_views_are(court):
    walkable = court.walkable()
    for shape in (court.pools[0].footprint, *(b.footprint for b in court.beds)):
        assert not walkable.intersects(shape.buffer(-0.01))
    for v in court.views:
        assert walkable.contains(Point(v.eye[0], v.eye[2])), v.id
    # The paving joins up: you can walk everywhere that isn't pool or bed.
    assert len(walkable.geoms) == 1


def test_open_top_and_planting_absorb_so_the_court_rings_less_than_the_hall(court):
    a = room_acoustics(court)
    hall = room_acoustics(glass_hall(("g",), ("c1", "c2", "c3")))
    assert a.surfaces["open"] == pytest.approx(court.room("court").polygon.area)
    assert a.surfaces["planting"] == pytest.approx(sum(b.width * b.length for b in court.beds))
    assert max(a.eyring) < 1.5 < max(hall.eyring)


def test_facade_bay_repeats_along_the_wall():
    design = FacadeDesign(px_per_m=64)
    img = np.asarray(render_facade(design)).astype(int)
    assert img.shape[:2] == (design.size_px[1], design.size_px[0])
    # Bands run on across the join: the last column matches the first as closely as
    # neighbouring columns inside the image match each other.
    inner = np.abs(np.diff(img, axis=1)).mean()
    wrap = np.abs(img[:, 0] - img[:, -1]).mean()
    assert wrap <= 2 * inner
    # And the bay is mirror-symmetric, as an arcade is.
    assert np.abs(img - img[:, ::-1]).mean() < 6


def test_bed_texture_is_the_beds_size_and_mostly_green():
    design = BedDesign(4.0, 10.0, px_per_m=32)
    img = np.asarray(render_bed(design)).astype(int)
    assert img.shape == (320, 128, 3)
    green = (img[..., 1] > img[..., 0]) & (img[..., 1] > img[..., 2])
    assert green.mean() > 0.9
    assert (img == np.asarray(render_bed(design))).all()  # seeded: always the same


def test_courtyard_space_gltf_has_its_pool_and_beds(court):
    textures = {"garden-bed": Image.new("RGB", (8, 8), (40, 90, 40))}
    scene = space_scene(court, {}, textures)
    glb = with_vertex_color_material(scene.export(file_type="glb"))
    length = struct.unpack_from("<I", glb, 12)[0]
    doc = json.loads(glb[20 : 20 + length])
    names = {n.get("name") for n in doc["nodes"]}
    assert {"court/floor", "pool-0/water", "pool-0/rim"} <= names
    assert {f"bed-{i}" for i in range(4)} | {f"bed-{i}/kerb" for i in range(4)} <= names
    rim = scene.geometry["pool-0/rim"]
    footprint = unary_union([court.pools[0].footprint])
    assert rim.bounds[0][0] == pytest.approx(footprint.bounds[0])
    assert rim.bounds[1][1] == pytest.approx(court.pools[0].rim_height)


def test_the_recess_mask_is_where_the_painted_shadows_are():
    """The façade's recess mask (pl-psu.19) covers the arches the painted texture shades,
    and nothing else: the renderer that lights the depth uses the unpainted texture, which
    matches the painted one off the mask."""
    import numpy as np

    from persian_light.persia.courtyard import (
        FacadeDesign,
        render_facade,
        render_facade_recess,
    )

    d = FacadeDesign()
    painted = np.asarray(render_facade(d)).astype(int)
    unpainted = np.asarray(render_facade(d, painted=False)).astype(int)
    mask = np.asarray(render_facade_recess(d))
    assert mask.shape == painted.shape[:2]
    inside = mask > 250
    assert painted[inside].mean() < 0.5 * unpainted[inside].mean()  # shaded only when painted
    # The face is the same, away from the few anti-aliased pixels at the arches' edges.
    near = mask > 5
    for _ in range(3):  # grow the mask three pixels each way
        near = (
            near
            | np.roll(near, 1, 0)
            | np.roll(near, -1, 0)
            | np.roll(near, 1, 1)
            | np.roll(near, -1, 1)
        )
    face = ~near
    assert np.abs(painted[face] - unpainted[face]).max() == 0
    assert 0.2 < inside.mean() < 0.5  # two arches in the bay, not the whole wall
    # Mirror-symmetric about the bay's centre, as the arches are.
    assert np.abs(mask.astype(int) - mask[:, ::-1].astype(int)).mean() < 2


def test_the_facade_asset_carries_its_recess_images(built_manifest):
    import json

    facade = next(
        a for a in json.loads(built_manifest.read_text())["assets"] if a["id"] == "courtyard-facade"
    )
    r = facade["recess"]
    assert r["depth"] > 0
    for key in ("albedo", "mask"):
        assert r[key].startswith(f"{facade['world']}/")  # as the asset's own path is
        assert (built_manifest.parent / r[key]).is_file()


def test_the_courts_walls_carry_the_facade_in_the_space_file(court):
    """The space glb gives the court's textured walls the façade, repeating every bay and
    the wall's height (pl-psu.20), so Godot and Blender see the arcades, not plain stone."""
    from persian_light.persia.courtyard import COURT_FACADE_ASSET, FacadeDesign

    d = FacadeDesign()
    facade = Image.new("RGB", (8, 16), (200, 160, 120))
    scene = space_scene(
        court, {}, {}, wall_textures={COURT_FACADE_ASSET: (facade, (d.bay, d.height))}
    )
    room = court.room("court")
    textured = [i for i in range(len(room.walls())) if i not in room.plain_walls]
    assert textured
    for i in textured:
        wall = scene.geometry[f"court/wall-{i}"]
        assert wall.visual.material.name == COURT_FACADE_ASSET
        uv = wall.visual.uv
        along, up = np.ptp(wall.vertices[:, [0, 2]], axis=0).max(), np.ptp(wall.vertices[:, 1])
        assert np.ptp(uv[:, 0]) == pytest.approx(along / d.bay, rel=0.01)
        assert np.ptp(uv[:, 1]) == pytest.approx(up / d.height, rel=0.01)
        # From the wall's end, as the web viewer draws it: on a wall of seven bays, counting
        # from the middle put the door between two arches (pl-g4d).
        assert uv[:, 0].min() == pytest.approx(0, abs=0.01)
    for i in room.plain_walls:  # the glass wall keeps its plain surface
        assert scene.geometry[f"court/wall-{i}"].visual.material.name != COURT_FACADE_ASSET


def test_the_pool_has_a_depth_and_tiles_to_see_through_the_water():
    """Renderers look through the water to its tiled floor (pl-s92.5): each pool says how
    deep it is, and the tiles repeat seamlessly, grout on the edge."""
    import numpy as np

    from persian_light.persia.courtyard import render_pool_tiles

    pool = courtyard().to_json()["pools"][0]
    assert 0.3 <= pool["depth"] <= 1.5
    tiles = np.asarray(render_pool_tiles(), float)
    assert tiles.shape == (512, 512, 3)
    # Grout along the edges, matching the far side (so it repeats without a seam).
    assert np.allclose(tiles[0], tiles[0, 0]) and np.allclose(tiles[:, 0], tiles[0, 0])
    assert tiles[288, 288, 1] > tiles[288, 288, 0]  # a tile's middle: turquoise, not red
