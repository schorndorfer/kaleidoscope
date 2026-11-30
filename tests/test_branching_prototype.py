"""The branching prototype (prototypes/branching/branching.py, pl-274): addresses are
reproducible, the hand-made endings sit where they should, and wandering doesn't find them."""

import importlib.util
import math
import sys
from pathlib import Path

import pytest

PATH = Path(__file__).parent.parent / "prototypes" / "branching" / "branching.py"


@pytest.fixture()
def b():
    spec = importlib.util.spec_from_file_location("branching", PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules["branching"] = module  # dataclasses look their module up while loading
    spec.loader.exec_module(module)
    yield module
    sys.modules.pop("branching", None)


def walk(b, commands):
    address = ""
    for c in commands:
        address, _ = b.step(address, c)
    return address


def test_the_same_address_is_always_the_same_room(b):
    for address in ("", "L", "LRRL", "RRRRLLLLRLRL"):
        assert b.room(address) == b.room(address)
    assert b.room("LRRL").text != b.room("LRRR").text


def test_each_room_has_one_long_door_and_one_short(b):
    for address in ("", "L", "RL", "RRL"):
        here = b.long_side(address)
        assert walk(b, [f"go {address}"] * bool(address) + ["long"]) == address + here
        assert walk(b, [f"go {address}"] * bool(address) + ["short"]) == address + (
            "R" if here == "L" else "L"
        )


def test_the_rosette_and_the_quasicrystal_room_sit_at_their_addresses(b):
    assert b.room("LLR" * 8).ending.name == "the rosette"
    assert b.QUASICRYSTAL == "LRLLRLRLLRLLRLRLLRLRL"
    assert b.room(b.QUASICRYSTAL).ending.name == "the quasicrystal room"
    assert b.room("LLR" * 7 + "LL").ending is None  # one short of it: an ordinary room


def test_walking_the_meter_reaches_the_scribe(b):
    address = walk(b, ["short", "long", "long", "long"] * 4)
    assert b.lengths_of(address) == b.METER
    assert b.room(address).ending.name == "the scribe's room"


def test_the_rosette_walk_closes(b):
    x = y = 0.0
    heading = 0.0
    for side in b.ROSETTE:
        heading += 45 if side == "L" else -45
        x += math.cos(math.radians(heading))
        y += math.sin(math.radians(heading))
    assert abs(x) < 1e-9 and abs(y) < 1e-9 and heading % 360 == 0


def test_signs_show_a_path_is_right_only_while_it_is(b):
    rosette = b.ENDINGS[1]
    assert rosette.sign in b.room("LLR" * 2).text
    assert rosette.sign not in b.room("LLR" + "LLL").text


def test_hand_made_places_dont_move_between_versions(b):
    b.VERSION = "v2"
    assert b.room("LLR" * 8).ending.name == "the rosette"
    assert b.room(b.QUASICRYSTAL).ending.name == "the quasicrystal room"
    # The meter is walked in door lengths: its sides may move, the way to it doesn't.
    assert b.room(walk(b, ["short", "long", "long", "long"] * 4)).ending.name == "the scribe's room"


def test_wandering_doesnt_find_the_endings(b):
    found = b.random_walks(3000, depth=30, seed=7)
    assert found == {name: 0 for name in found}
