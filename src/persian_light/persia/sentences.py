"""The Glass Hall's windows as sentences (docs/making-the-glass.md, pl-0z9.3).

A sentence is what the drafting table set in a window, as a short string:
``east-3:6.6.6:30:Kashan`` is the 3rd east window from the north (``east`` alone: all of them),
the tiling the stars are drawn on, the contact angle, and the palette; and a fifth part, when
it isn't 1, the stars' size relative to the glass's own (``east-3:6.6.6:30:Kashan:0.6``,
pl-0z9.4), so records kept before scale was a word still read. A visit's *record* is
the list of sentences that rebuilds the hall from its built glass, oldest first; the renderers
keep it between visits (web/src/sentences.ts, godot/drafting.gd), and this is the reference
they're tested against. A sentence describes a window; it doesn't unlock anything.
"""

from __future__ import annotations

ALL = "east"


def sentence(
    window: int | None, tiling: str, angle: float, palette: str, scale: float = 1.0
) -> str:
    """`window` counts from 0 at the northernmost; None is all the east windows."""
    where = ALL if window is None else f"{ALL}-{window + 1}"
    said = f"{where}:{tiling}:{round(angle, 2):g}:{palette}"
    return said if round(scale, 2) == 1 else f"{said}:{round(scale, 2):g}"


def parse_sentence(s: str) -> tuple[int | None, str, float, str, float]:
    """(window, tiling, angle, palette, scale), as `sentence` takes them; ValueError if it
    isn't one."""
    parts = s.split(":")
    if len(parts) not in (4, 5) or not all(parts):
        raise ValueError(f"not a sentence: {s!r}")
    where, tiling, angle, palette = parts[:4]
    scale = float(parts[4]) if len(parts) == 5 else 1.0
    if not scale > 0:
        raise ValueError(f"no scale {parts[4]!r}")
    if where == ALL:
        window = None
    elif where.startswith(f"{ALL}-") and where[len(ALL) + 1 :].isdigit():
        window = int(where[len(ALL) + 1 :]) - 1
        if window < 0:
            raise ValueError(f"no window {where!r}")
    else:
        raise ValueError(f"no window {where!r}")
    return window, tiling, float(angle), palette, scale


def kept(record: list[str], said: str) -> list[str]:
    """The record once `said` is set: it replaces what was said of its window before; said of
    all the windows, it replaces everything."""
    window = parse_sentence(said)[0]
    if window is None:
        return [said]
    return [s for s in record if parse_sentence(s)[0] != window] + [said]
