"""What a world is, as data (pl-8xw.2): its place and sky, where you come in, the shade that
opens it from the hub, and the function that builds it.

A world package defines one ``World`` and registers it in ``cli.WORLDS``. The manifest carries
everything but the function, so renderers read a world and assume nothing about it. No field
has a default: a world that forgot its place would silently get another's sky.
"""

from __future__ import annotations

import json
import re
import struct
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

SHARED = "shared"  # the asset folder, and the manifest's `world`, of what every world uses

# Writes a world's assets into a folder and returns their manifest entries, paths relative
# to that folder.
Build = Callable[[Path], list[dict[str, Any]]]


@dataclass(frozen=True)
class Place:
    """Where on Earth a world's sun, moon and stars are seen from."""

    name: str
    latitude: float  # degrees north
    longitude: float  # degrees east

    def __post_init__(self) -> None:
        if not -90 <= self.latitude <= 90:
            raise ValueError(f"latitude {self.latitude} is not within 90 degrees of the equator")
        if not -180 <= self.longitude <= 180:
            raise ValueError(f"longitude {self.longitude} is not within 180 degrees of Greenwich")


@dataclass(frozen=True)
class Start:
    """Where and when you first stand in a world."""

    space: str  # a layout's id
    view: str  # one of that layout's views
    day: int  # of a 365-day year
    hour: float  # local solar time

    def __post_init__(self) -> None:
        if not 1 <= self.day <= 365:
            raise ValueError(f"day {self.day} is not in 1 to 365")
        if not 0 <= self.hour < 24:
            raise ValueError(f"hour {self.hour} is not in 0 to 24")


@dataclass(frozen=True)
class World:
    id: str  # also its asset folder and its name in URLs
    title: str
    place: Place
    year: int  # the moon's phases need one
    start: Start
    shade: str  # the id of its shade for the hub's lamp, whose pattern is the way in
    license: str  # of its built assets, as an SPDX id
    build: Build

    def __post_init__(self) -> None:
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", self.id):
            raise ValueError(f"id {self.id!r} is not lower-case words joined by hyphens")
        if self.id == SHARED:
            raise ValueError(f"a world can't be called {SHARED}: every world's assets go there")

    def to_json(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "place": asdict(self.place),
            "year": self.year,
            "start": asdict(self.start),
            "shade": self.shade,
            "license": self.license,
        }

    def check_built(self, folder: Path, entries: list[dict[str, Any]]) -> None:
        """Raise unless what this world names is among what it built in ``folder``."""
        for e in entries:
            if not (folder / e["path"]).is_file():
                raise ValueError(f"{self.id}: no file {e['path']} for {e['id']}")
        paths = {(e["kind"], e["id"]): e["path"] for e in entries}
        layout = paths.get(("layout", self.start.space))
        if layout is None:
            raise ValueError(f"{self.id}: no layout {self.start.space!r} to start in")
        views = {v["id"] for v in json.loads((folder / layout).read_text())["views"]}
        if self.start.view not in views:
            raise ValueError(f"{self.id}: no view {self.start.view!r} in {self.start.space}")
        if ("shade", self.shade) not in paths:
            raise ValueError(f"{self.id}: no shade {self.shade!r} for the hub's lamp")
        for (kind, name), path in paths.items():
            space = paths.get(("space", f"{name}-space"))
            if kind != "layout" or space is None:
                continue
            nodes = _glb_nodes(folder / space)
            for roof in json.loads((folder / path).read_text()).get("roofs", []):
                if roof["node"] not in nodes:
                    raise ValueError(f"{self.id}: no roof {roof['node']!r} in {name}-space")


def _glb_nodes(path: Path) -> set[str]:
    """The names of a binary glTF's nodes (its first chunk is the JSON)."""
    with path.open("rb") as f:
        (length,) = struct.unpack_from("<I", f.read(20), 12)
        return {n.get("name", "") for n in json.loads(f.read(length))["nodes"]}
