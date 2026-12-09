"""Persia, the first world: where it stands, when it opens and how it is built."""

from __future__ import annotations

from persian_light.core.moon import DEFAULT_YEAR, SHIRAZ_LONGITUDE
from persian_light.core.sunlight import SHIRAZ_LATITUDE
from persian_light.core.world import Place, Start, World
from persian_light.persia.build import build_assets

PERSIA = World(
    id="persia",
    title="Persia",
    place=Place("Shiraz", latitude=SHIRAZ_LATITUDE, longitude=SHIRAZ_LONGITUDE),
    year=DEFAULT_YEAR,
    # In the vestibule (the owner's choice), so you walk from the dark into the light. 9:30 on
    # 21 December: the Glass Hall faces east, and like Nasir al-Mulk's winter hall it performs
    # in the morning, when the low sun reaches deep inside.
    start=Start(space="nasir-al-mulk", view="vestibule", day=355, hour=9.5),
    shade="shade-8fold-isfahan",
    license="CC-BY-NC-4.0",
    build=build_assets,
)
