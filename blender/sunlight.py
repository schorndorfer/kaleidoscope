"""Where the sun stands, for the Blender scripts: core/sunlight.py ported, since Blender's
Python doesn't have the core (tests/test_renderer_skies.py compares them)."""

import json
import math
from pathlib import Path


def sun_direction(hour: float, day: int, latitude: float) -> tuple[float, float, float]:
    """Unit vector toward the sun, world axes (y up, x east, z south: core/frame.py, pl-5xc)."""
    deg = math.pi / 180
    decl = -23.44 * deg * math.cos(2 * math.pi / 365 * (day + 10))
    ha = 15 * deg * (hour - 12)
    lat = latitude * deg
    sin_elev = math.sin(lat) * math.sin(decl) + math.cos(lat) * math.cos(decl) * math.cos(ha)
    elev = math.asin(sin_elev)
    az = math.pi + math.atan2(
        math.sin(ha), math.cos(ha) * math.sin(lat) - math.tan(decl) * math.cos(lat)
    )
    return (math.cos(elev) * math.sin(az), sin_elev, -math.cos(elev) * math.cos(az))


def latitude_of(layout: str | Path) -> float:
    """The latitude of the world a built layout belongs to: it lies in
    ``<assets>/<world>/layouts/``, and ``<assets>/manifest.json`` gives each world's place."""
    folder = Path(layout).resolve().parent.parent
    manifest = folder.parent / "manifest.json"
    worlds = json.loads(manifest.read_text())["worlds"] if manifest.is_file() else []
    for world in worlds:
        if world["id"] == folder.name:
            return float(world["place"]["latitude"])
    raise SystemExit(f"no world for {layout} in {manifest}: give --latitude")


def add_latitude(parser) -> None:
    """The ``--latitude`` option, for layouts outside the built assets."""
    parser.add_argument(
        "--latitude", type=float, help="degrees north; default: that of the layout's world"
    )


def chosen_latitude(args) -> float:
    return latitude_of(args.layout) if args.latitude is None else args.latitude
