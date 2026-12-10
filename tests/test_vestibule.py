"""The vestibule (pl-g4d): quiet walls with niches, a door with a wall's thickness, a lamp; and
the dome chamber's outside, which its door looks out at."""

import numpy as np
import pytest
import trimesh
from shapely.geometry import Point, Polygon, box

from persian_light.core.space_gltf import WALL_INSET
from persian_light.persia import lamps, vestibule_wall
from persian_light.persia.dome_wall import base_mesh
from persian_light.persia.nasir_al_mulk import (
    COURT_WALL,
    DOME,
    VESTIBULE_DOOR,
    VESTIBULE_HEIGHT,
    VESTIBULE_WIDTH,
    nasir_al_mulk,
)

SPACE = nasir_al_mulk(("glass",))
ROOM = SPACE.room("vestibule")


def test_a_walls_thickness_stands_between_it_and_the_court():
    court, passage, room = (
        SPACE.room(r).polygon for r in ("court", "vestibule-passage", "vestibule")
    )
    assert court.distance(room) == pytest.approx(COURT_WALL)
    assert court.distance(passage) == passage.distance(room) == 0


def test_its_niches_stand_clear_of_both_doors():
    niches = [Polygon(o) for o in vestibule_wall.openings()]
    assert len(niches) == 2
    doors = [o.polygon for ops in ROOM.openings.values() for o in ops if o.kind == "door"]
    assert len(doors) == 2
    wall = box(-VESTIBULE_WIDTH / 2, 0, VESTIBULE_WIDTH / 2, VESTIBULE_HEIGHT)
    for n in niches:
        assert n.is_valid
        assert n.distance(wall.exterior) > 0.25
        assert all(n.distance(d) > 0.2 for d in doors)


def test_both_doors_stand_in_the_middle_panel():
    """Flat, not set back: the bath's door is smaller than it, and is cut at the wall's face."""
    panel = Polygon(vestibule_wall.panel()).buffer(0.01)
    for ops in ROOM.openings.values():
        for o in ops:
            assert panel.contains(o.polygon)
    assert panel.symmetric_difference(Polygon(VESTIBULE_DOOR.outline())).area < 0.2


def test_the_mask_and_the_wall_line_up():
    d = vestibule_wall.DESIGN
    mask = np.asarray(vestibule_wall.render_mask())
    assert mask.shape == np.asarray(vestibule_wall.render_wall()).shape[:2]
    assert mask.shape == (round(d.height * d.px_per_m), round(2 * d.half * d.px_per_m))
    assert (d.height, 2 * d.half) == (VESTIBULE_HEIGHT, VESTIBULE_WIDTH)
    row = mask.shape[0] - round(1.5 * d.px_per_m)
    assert mask[row, mask.shape[1] // 2] == 0
    assert mask[row, round((d.half + vestibule_wall.NICHES[1].center) * d.px_per_m)] == 255


def test_one_lamp_hangs_from_the_middle_of_its_ceiling():
    (lamp,) = [q for q in SPACE.lamps if q.room == "vestibule"]
    x, y, z = lamp.flame
    assert ROOM.polygon.centroid.distance(Point(x, z)) < 1e-6
    assert y + lamps.BOTTOM > 2.2
    (drawn,) = [o.position for o in SPACE.objects if o.asset == lamps.VESTIBULE_ASSET]
    assert drawn == lamp.flame


def test_its_doors_lining_fills_the_wall(built_manifest):
    scene = trimesh.load(built_manifest.parent / "persia/spaces/nasir-al-mulk.glb")
    z = []
    for n in scene.graph.nodes_geometry:
        if "dome-passage" in n and "floor" not in n:  # the same lining, turned round
            matrix, geometry = scene.graph[n]
            at = trimesh.transform_points(scene.geometry[geometry].vertices, matrix)[:, 2]
            if at.max() < 0:
                z.append(at)
    z = np.concatenate(z)
    assert -18.0 + WALL_INSET < z.max() < -18.0 + 0.02
    assert -18.0 - COURT_WALL - 0.02 < z.min() < -18.0 - COURT_WALL - WALL_INSET


def test_masonry_stands_round_the_dome_chamber_under_its_drum():
    """From the court you saw in over its wall: a dark gap, glowing once there were lamps."""
    mesh = base_mesh(DOME, COURT_WALL, 6.5)
    x, y, up = mesh.vertices.T
    assert up.max() == pytest.approx(DOME.drum_foot)
    court = [f for f in mesh.faces if (y[f] < -DOME.half).all() and np.ptp(up[f]) > 0]
    assert up[np.ravel(court)].min() == pytest.approx(6.5)  # over the court's wall and its door
    assert up.min() == 0  # the other sides stand on the ground
    reach = DOME.half + COURT_WALL
    assert np.abs(np.c_[x, y]).max() < reach  # inside the court's wall, not in its plane
    # A shell's faces look in, and its backs are lit as outside.
    a, b, c = (mesh.vertices[mesh.faces[:, i]] for i in range(3))
    middle = np.array([0.0, 0.0, 5.0])
    assert (np.einsum("ij,ij->i", np.cross(b - a, c - a), middle - (a + b + c) / 3) > 0).all()
    # Its roof closes the corners and leaves the drum open.
    roof = [
        Polygon(mesh.vertices[f][:, :2])
        for f, p in zip(mesh.faces, mesh.face_parts, strict=True)
        if p == "roof"
    ]
    assert sum(p.area for p in roof) == pytest.approx(
        (2 * np.abs(x).max()) ** 2 - np.pi * DOME.half**2, rel=0.02
    )
    assert min(p.distance(Point(0, 0)) for p in roof) > DOME.half * 0.99
    assert any(o.asset == "dome-base" for o in SPACE.objects)
