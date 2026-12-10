"""The dome chamber's walls: blind arches set back under each wall's great arch (pl-g4d)."""

import numpy as np
import pytest
import trimesh
from shapely.geometry import Point, Polygon

from persian_light.core.space_gltf import WALL_INSET
from persian_light.persia.dome_wall import DESIGN, openings, passage_mesh, render_mask, render_wall
from persian_light.persia.nasir_al_mulk import COURT_WALL, DOME, VESTIBULE_DOOR, nasir_al_mulk


def test_the_arches_stand_clear_of_each_other_and_inside_the_wall():
    shapes = [Polygon(o) for o in openings()]
    assert len(shapes) == 6
    for i, a in enumerate(shapes):
        assert a.is_valid
        assert all(a.distance(b) > 0.3 for b in shapes[i + 1 :])
        for x, y in a.exterior.coords:
            assert abs(x) < DOME.half - 0.3
            assert y < DOME.wall_arch(x) - DESIGN.border


def test_the_door_is_the_middle_arch():
    middle = next(Polygon(o) for o in openings() if Polygon(o).contains(Point(0, 1.5)))
    door = Polygon(VESTIBULE_DOOR.outline())
    assert middle.symmetric_difference(door).area < 0.02 * door.area


def test_the_mask_and_the_wall_line_up():
    mask = np.asarray(render_mask())
    assert mask.shape == np.asarray(render_wall()).shape[:2]
    k = DESIGN.px_per_m
    row = mask.shape[0] - round(1.5 * k)  # 1.5 m up
    assert mask[row, mask.shape[1] // 2] == 255  # the middle arch
    assert mask[row, 2] == mask[row, -3] == 0  # the room's corners
    assert (mask == mask[:, ::-1]).mean() > 0.995


def test_a_walls_thickness_stands_between_the_court_and_the_chamber():
    """So the door has sides and an arch to look into, not a paper edge."""
    space = nasir_al_mulk(("glass",))
    rooms = [space.room(r).polygon for r in ("court", "dome-passage", "dome")]
    court, passage, dome = rooms
    assert court.distance(dome) == pytest.approx(COURT_WALL)
    assert COURT_WALL >= 0.5
    assert court.distance(passage) == passage.distance(dome) == 0
    walk = next(p for p in space.walkable().geoms if p.contains(dome.centroid))
    assert walk.contains(Point(court.centroid.x + 3, court.centroid.y))


def test_the_passages_lining_follows_the_doors_arch():
    mesh = passage_mesh(VESTIBULE_DOOR.outline(), COURT_WALL)
    x, y, up = mesh.vertices.T
    door = Polygon(VESTIBULE_DOOR.outline())
    assert max(door.exterior.distance(Point(a, b)) for a, b in zip(x, up, strict=True)) < 1e-6
    # Its faces look into the passage.
    a, b, c = (mesh.vertices[mesh.faces[:, i]] for i in range(3))
    middle = np.array([0.0, y.mean(), 1.5])
    assert (np.einsum("ij,ij->i", np.cross(b - a, c - a), middle - (a + b + c) / 3) > 0).all()


def test_the_lining_fills_the_wall_from_the_chambers_face_to_the_courts(built_manifest):
    """In the file Godot reads, where it once stood out into the chamber instead."""
    scene = trimesh.load(built_manifest.parent / "persia/spaces/nasir-al-mulk.glb")
    nodes = [n for n in scene.graph.nodes_geometry if "dome-passage" in n and "floor" not in n]
    assert nodes
    z = []
    for n in nodes:
        matrix, geometry = scene.graph[n]
        at = trimesh.transform_points(scene.geometry[geometry].vertices, matrix)[:, 2]
        if at.min() > 0:  # not the vestibule's, north of the court
            z.append(at)
    z = np.concatenate(z)
    # Past both walls, which stand WALL_INSET into their rooms: short of them, daylight showed
    # as a white line round the arch.
    assert 18.0 - 0.02 < z.min() < 18.0 - WALL_INSET
    assert 18.0 + COURT_WALL + WALL_INSET < z.max() < 18.0 + COURT_WALL + 0.02
