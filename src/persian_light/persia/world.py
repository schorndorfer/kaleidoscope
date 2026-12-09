"""Persia, the first world: where it stands, when it opens and how it is built."""

from __future__ import annotations

from persian_light.core.world import Place, Start, World
from persian_light.persia.build import build_assets

# Wikipedia: 29°36′36″N 52°32′33″E; the latitude is rounded, as the light was first set up.
SHIRAZ = Place("Shiraz", latitude=29.6, longitude=52.5425)

PERSIA = World(
    id="persia",
    title="Persia",
    place=SHIRAZ,
    # When the Nasir al-Mulk mosque was begun (the owner's choice): a year of the major lunar
    # standstill, when December's full moons rode almost to the zenith over Shiraz.
    year=1876,
    # In the vestibule (the owner's choice), so you walk from the dark into the light. 9:30 on
    # 21 December: the Glass Hall faces east, and like Nasir al-Mulk's winter hall it performs
    # in the morning, when the low sun reaches deep inside.
    start=Start(space="nasir-al-mulk", view="vestibule", day=355, hour=9.5),
    shade="shade-8fold-isfahan",
    license="CC-BY-NC-4.0",
    build=build_assets,
)
