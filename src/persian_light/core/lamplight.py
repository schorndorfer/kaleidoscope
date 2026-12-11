"""How brightly a space's lamps burn: a level of their own each night, which the player may turn
down or up. The renderers multiply all their lamps' light by it (Godot lamps.gd, the web's
lamplight.ts), which mirror these functions exactly: tests/test_night.py checks they agree.

A night's level is drawn from its date, not at random, so the same night always looks the same
and pictures stay comparable; the nights differ as if the lamps were filled or trimmed afresh.
"""

LOW = 0.7  # the dimmest a night burns of itself, against the lamps' designed brightness
HIGH = 1.2  # and the brightest
BRIGHTEST = 2.0  # the most the player can turn them up to
STEP = 0.1  # one press of a key

_MASK = 0xFFFFFFFF


def _hash(n: int) -> int:
    """A 32-bit integer hash (lowbias32, C. Wellons): neighbouring nights land far apart."""
    x = n & _MASK
    x ^= x >> 16
    x = (x * 0x7FEB352D) & _MASK
    x ^= x >> 15
    x = (x * 0x846CA68B) & _MASK
    x ^= x >> 16
    return x


def night_of(day: float, hour: float) -> int:
    """The night a moment belongs to, named by its evening's day: it runs from noon to noon."""
    return int(day // 1) - (1 if hour < 12.0 else 0)


def night_level(night: int) -> float:
    """How brightly the lamps burn of themselves on this night, between LOW and HIGH."""
    return LOW + (HIGH - LOW) * _hash(night) / 2**32


def turned(level: float, way: int) -> float:
    """The level after one press down (way -1) or up (+1), from out to BRIGHTEST."""
    return min(max(round(level + way * STEP, 6), 0.0), BRIGHTEST)
