"""A text prototype of the endless branching world (docs/game-concept.md, "Branching").

Every room has two doors: one bears left, one bears right, and one of them is a long
passage, the other short (which is which is decided per room). A walk is an address: the
sequence of sides taken, ``v1:LRRL...``. Every address gives the same room every time,
generated from a hash of the address. A few hand-made rooms sit at particular addresses,
looked up before anything is generated, so they never move between versions:

- the **meter**: walk the *lengths* of the doors through a line of Hafez's meter (16 rooms);
- the **rosette**: walk the *sides* as "turn, turn, return", eight times (24 rooms);
- the **quasicrystal room**: walk the *sides* as the Fibonacci word (21 rooms).

Twenty-odd two-way choices is one in millions: these can be found by understanding, not by
wandering. The rooms carry clues, and a path that is right so far shows it, now and then.

Play:            python prototypes/branching/branching.py
Scripted:        python prototypes/branching/branching.py --play "l r long short b"
Random walkers:  python prototypes/branching/branching.py --walks 100000

No verse is generated: the only verse is a quoted line's meter, logged in
docs/references.md for expert review.
"""

from __future__ import annotations

import argparse
import hashlib
import random
import sys
from dataclasses import dataclass

VERSION = "v1"

# --------------------------------------------------------------------------- the endings

# Hafez, Divan, ghazal 1 (Qazvini-Ghani): its meter is hazaj-e mosamman-e salem,
# mafa'ilun x 4, each foot short-long-long-long. The path follows the meter's template for
# one hemistich (16 syllables); an overlong syllable would scan as long plus short, which
# the template already settles. Logged in docs/references.md for the expert review.
METER_LINE = "Alā yā ayyuha s-sāqī, adir ka'san wa nāwilhā"
METER_GLOSS = "O cupbearer, bring round the cup and pass it on: our gloss"
METER = "SLLL" * 4  # S short, L long

# "Turn, turn, return": two turns one way, one back. Each turn is 45 degrees and each room a
# step, so every LLR turns you a net 45 degrees left, and eight of them close a rosette,
# facing the way you began.
ROSETTE = "LLR" * 8


def fibonacci_word(n: int) -> str:
    """The first n letters of the Fibonacci word (L -> LR, R -> L): the one-dimensional
    quasicrystal, ordered but never repeating."""
    word = "L"
    while len(word) < n:
        word = "".join("LR" if c == "L" else "L" for c in word)
    return word[:n]


QUASICRYSTAL = fibonacci_word(21)


@dataclass(frozen=True)
class Ending:
    name: str
    code: str  # the path, in the alphabet of `reads`
    reads: str  # "sides" (L/R) or "lengths" (S/L)
    signs: tuple[int, ...]  # path lengths at which a room shows the path is right so far
    sign: str  # what that room shows
    text: str  # the hand-made room


ENDINGS = (
    Ending(
        "the scribe's room",
        METER,
        "lengths",
        (4, 8, 12),
        "A voice somewhere ahead keeps time, short, long, long, long. It is clearer now.",
        "A small square room, its walls plaster, one line of nasta'liq running round them at "
        "eye height. Under each syllable someone has marked, in red, a short or a long: "
        "the marks are the doors you took.\n\n"
        f"    {METER_LINE}\n    ({METER_GLOSS})\n\n"
        "You walked the meter of Hafez's first ghazal. In the floor's centre, a low lectern "
        "holds an open Divan.",
    ),
    Ending(
        "the rosette",
        ROSETTE,
        "sides",
        (6, 12, 18),
        "An eight-pointed star is inlaid underfoot. Beside one point, scratched into the "
        "glaze: turn, turn, return. You have kept to it.",
        "You come out where you went in, facing the way you began, but the room has "
        "changed: the floor is a single eight-fold rosette, and you can see in it the line "
        "you walked, two turns and a return, eight times round.\n\n"
        "{rosette}",
    ),
    Ending(
        "the quasicrystal room",
        QUASICRYSTAL,
        "sides",
        (5, 8, 13),
        "Two tiles, a large and a small, run along the floor in an order that never quite "
        "repeats. It has not broken under your feet.",
        "Girih overhead, decagons and bowties in tile and strapwork. Toward the far wall "
        "each tile breaks into smaller girih tiles, and those into smaller, in the golden "
        "ratio, until the strapwork fades and Penrose's thick and thin rhombi show through: "
        "the same pattern at another scale. A path that never repeats has led to a room "
        "that never repeats.\n\n(After Lu and Steinhardt, Science, 2007, on the girih of the "
        "Darb-i Imam shrine, Isfahan, 1453.)",
    ),
)

# --------------------------------------------------------------------------- generated rooms

PALETTES = ("Shiraz", "Isfahan", "Kashan")  # the core's (src/persian_light/persia/palettes.py)
GLASS_LIGHT = {
    "Shiraz": "rose and gold",
    "Isfahan": "blue and turquoise",
    "Kashan": "green and amber",
}
SHAPES = (
    "a square room under a dome on pendentives",
    "a long hall of cross vaults on twisted columns",
    "a narrow room roofed by a single pointed barrel vault",
    "an octagonal room under a star vault",
    "a small court open to the sky, a pool at its centre",
    "a room with a muqarnas hood over a niche",
    "a vaulted passage, wider than it is long",
)
TILINGS = (
    "eight-fold stars",
    "ten-fold girih, decagons and bowties",
    "six-fold rosettes",
    "a plain brick weave in square Kufic",
    "twelve-fold stars round a central rose",
)
HOURS = (
    "at dawn",
    "in the early morning",
    "at mid-morning",
    "at noon",
    "in the afternoon",
    "at dusk",
)
SOUNDS = (
    "Water runs somewhere below the floor.",
    "Wind moves in a high window.",
    "Your steps come back from the vault a moment late.",
    "Pigeons, far off.",
    "It is quiet enough to hear the lamps.",
)
PASSAGES = {
    "L": ("a long passage under ribbed vaults", "a long corridor of blind arches"),
    "S": ("a short step through a low arch", "a short doorway, its jambs tiled"),
}
GENERAL_CLUES = (
    "On a wall, a line of verse with each syllable marked short or long, its first marks "
    "short, long, long, long.",
    "An eight-pointed star is drawn in the dust, with a note: turn, turn, return.",
    "Two kinds of tile, large and small, are laid in a row: large, small, large, large, "
    "small, large, small, large, large...",
)


@dataclass(frozen=True)
class Room:
    address: str  # the sides taken, "LRRL..."
    lengths: str  # the length of each door taken, "SLLS..."
    long_side: str  # which door of this room is long: "L" or "R"
    text: str
    ending: Ending | None = None


def _rng(address: str) -> random.Random:
    seed = hashlib.sha256(f"{VERSION}:{address}".encode()).digest()
    return random.Random(int.from_bytes(seed[:8], "big"))


def long_side(address: str) -> str:
    """Which of this room's two doors is the long passage (decided by its address)."""
    return "L" if _rng(address + "#doors").random() < 0.5 else "R"


def lengths_of(address: str) -> str:
    """The length of each door taken along `address`: S or L per step."""
    out = []
    for i, side in enumerate(address):
        out.append("L" if long_side(address[:i]) == side else "S")
    return "".join(out)


def ending_at(address: str, lengths: str) -> Ending | None:
    """A hand-made room at this address, looked up before anything is generated."""
    for e in ENDINGS:
        if (address if e.reads == "sides" else lengths) == e.code:
            return e
    return None


def room(address: str) -> Room:
    """The room at `address`: hand-made if one sits there, else generated."""
    lengths = lengths_of(address)
    door = long_side(address)
    ending = ending_at(address, lengths)
    if ending:
        text = (
            ending.text.replace("{rosette}", rosette_map())
            if "{rosette}" in ending.text
            else ending.text
        )
        return Room(address, lengths, door, text, ending)

    r = _rng(address)
    palette = r.choice(PALETTES)
    lines = [
        f"{r.choice(SHAPES).capitalize()}, its walls in {r.choice(TILINGS)}.",
        f"{palette} glass {r.choice(HOURS)}: "
        f"the light lies {GLASS_LIGHT[palette]} across the floor.",
        r.choice(SOUNDS),
    ]
    if address == "" or r.random() < 0.12:
        lines.append(r.choice(GENERAL_CLUES) if address else "\n".join(GENERAL_CLUES))
    for e in ENDINGS:
        walked = address if e.reads == "sides" else lengths
        if len(walked) in e.signs and e.code.startswith(walked):
            lines.append(e.sign)
    return Room(address, lengths, door, "\n".join(lines))


def doors(here: Room) -> str:
    r = _rng(here.address + "#passages")
    long_text = r.choice(PASSAGES["L"])
    short_text = r.choice(PASSAGES["S"])
    left = long_text if here.long_side == "L" else short_text
    right = long_text if here.long_side == "R" else short_text
    return f"To your left, {left}. To your right, {right}."


def rosette_map(size: int = 21) -> str:
    """The rosette walk drawn from above: LLR eight times, each turn 45 degrees, a step a room."""
    import math

    x = y = 0.0
    heading = 90.0
    points = [(x, y)]
    for side in ROSETTE:
        heading += 45 if side == "L" else -45
        x += math.cos(math.radians(heading))
        y += math.sin(math.radians(heading))
        points.append((x, y))
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    scale = (size - 1) / max(max(xs) - min(xs), max(ys) - min(ys))
    grid = [[" "] * size for _ in range(size)]
    for px, py in points:
        grid[int(round((max(ys) - py) * scale))][int(round((px - min(xs)) * scale))] = "*"
    return "\n".join("    " + " ".join(row).rstrip() for row in grid)


# --------------------------------------------------------------------------- play

HELP = (
    "l / r: the left or right door.  long / short: the long or short passage.  b: back.\n"
    "where: your address.  go <address>: walk straight to an address.  q: leave."
)


def step(address: str, command: str) -> tuple[str, str | None]:
    """Apply one command; returns the new address and a message (or None)."""
    words = command.strip().split()
    if not words:
        return address, None
    c = words[0].lower()
    if c in ("l", "left", "r", "right"):
        return address + c[0].upper(), None
    if c in ("long", "short"):
        side = long_side(address)
        if c == "short":
            side = "R" if side == "L" else "L"
        return address + side, None
    if c in ("b", "back"):
        return address[:-1], None if address else "You are at the gate."
    if c == "where":
        return address, f"{VERSION}:{address or '(the gate)'}"
    if c == "go" and len(words) > 1:
        target = words[1].split(":")[-1].upper()
        if set(target) <= {"L", "R"}:
            return target, None
        return address, "An address is a run of L and R."
    return address, HELP


def show(here: Room) -> str:
    depth = len(here.address)
    title = (
        f"[{here.ending.name}]"
        if here.ending
        else f"[room {depth} deep]"
        if depth
        else "[the gate]"
    )
    body = here.text if here.ending else f"{here.text}\n{doors(here)}"
    return f"\n{title}\n{body}"


def play(commands: list[str] | None = None) -> None:
    address = ""
    print("You stand at a gate. Every way on is two doors.\n" + HELP)
    print(show(room(address)))
    feed = iter(commands) if commands is not None else None
    while True:
        if feed is None:
            try:
                command = input("\n> ")
            except EOFError:
                return
        else:
            command = next(feed, "q")
            print(f"\n> {command}")
        if command.strip().lower() in ("q", "quit"):
            return
        address, message = step(address, command)
        if message:
            print(message)
        else:
            print(show(room(address)))


def random_walks(n: int, depth: int, seed: int = 1) -> dict[str, int]:
    """How often n random walks of up to `depth` rooms stumble on each ending."""
    rng = random.Random(seed)
    found = {e.name: 0 for e in ENDINGS}
    for _ in range(n):
        address = ""
        for _ in range(rng.randint(1, depth)):
            address += rng.choice("LR")
            e = ending_at(address, lengths_of(address))
            if e:
                found[e.name] += 1
                break
    return found


def main(argv: list[str]) -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--play", help="play these commands, separated by spaces or commas")
    ap.add_argument("--walks", type=int, help="run this many random walks and report endings found")
    ap.add_argument("--depth", type=int, default=30, help="the random walks' longest walk")
    args = ap.parse_args(argv)
    if args.walks:
        print(random_walks(args.walks, args.depth))
    elif args.play:
        play(args.play.replace(",", " ").split())
    else:
        play()


if __name__ == "__main__":
    main(sys.argv[1:])
