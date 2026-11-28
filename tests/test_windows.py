import json

import numpy as np

from persian_light.cli import build_assets
from persian_light.windows import GLASS_HALL_PANEL, SOUTH_WALL, WallPlane


def test_south_wall_faces_into_the_room():
    # The hall's interior is north of the south wall, i.e. toward +z.
    assert SOUTH_WALL.normal == (0.0, 0.0, 1.0)
    assert SOUTH_WALL.to_world(2.0, 3.0) == (2.0, 3.0, -6.0)


def test_wall_axes_are_orthonormal_and_right_handed():
    # An east wall at x = 10, seen from inside looking east: right = forward × up = +z.
    east = WallPlane(origin=(10.0, 0.0, 0.0), u=(0.0, 0.0, 1.0), v=(0.0, 1.0, 0.0))
    u, v, n = (np.array(a) for a in (east.u, east.v, east.normal))
    assert np.isclose(u @ v, 0) and np.isclose(u @ u, 1) and np.isclose(v @ v, 1)
    assert np.allclose(n, (-1.0, 0.0, 0.0))  # points back into the room, toward -x


def test_glass_panel_is_on_the_south_wall():
    assert GLASS_HALL_PANEL.wall == SOUTH_WALL


def test_manifest_carries_the_wall_plane(tmp_path):
    manifest = json.loads(build_assets(tmp_path).read_text())
    glass = [a for a in manifest["assets"] if a["kind"] == "glass"]
    assert glass
    for a in glass:
        wall = a["wall"]
        assert wall["origin"] == [0.0, 0.0, -6.0]
        assert wall["u"] == [1.0, 0.0, 0.0] and wall["v"] == [0.0, 1.0, 0.0]
        assert wall["normal"] == [0.0, 0.0, 1.0]
