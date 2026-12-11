"""The Book's text: ghazals of Hafez (pl-eg7.2).

The Persian is copied, never retyped or recalled, from the Qazvini–Ghani edition as Ganjoor
publishes it (``texts/divan.json`` records where each poem came from). ``check`` guards what
copying can't: every couplet two half-lines, Persian script only (letters, harakat,
half-spaces, quotation marks), each couplet ending in the poem's refrain (radif), or in its
rhyme where it has none. A ghazal with ``found_by`` is found in the world, not open in the
Book from the start. The text is to be checked by the expert reviewer (docs/expert-review.md).

Each ghazal's English is Gertrude Bell's (*Poems from the Divan of Hafiz*, 1897, public
domain), extracted by script from Project Gutenberg's text, never retyped: her poem's number
and its stanzas of lines. Her verse is loose, not couplet for couplet, so nothing pairs a
line with a couplet; ``check`` only guards that it's there, whole and in Latin script.
"""

from __future__ import annotations

import json
import unicodedata
from importlib import resources

ALLOWED_OTHER = set(" !؟?،‌«»")  # space, punctuation, quotation marks, the half-space (ZWNJ)
ENDING_MARKS = "؟?!» "  # what may follow a half-line's rhyme
FINDERS = {"niche"}  # where in the world a found ghazal is found (persia/resonance.py)


def load() -> dict:
    return json.loads(
        resources.files("persian_light.persia").joinpath("texts/divan.json").read_text("utf-8")
    )


def check(divan: dict) -> list[str]:
    """Problems with the text, as messages (none if it's sound)."""
    problems = []
    for g in divan["ghazals"]:
        n = g["number"]
        # A ghazal without a refrain (radif) ends each couplet on its rhyme alone.
        ending = g["radif"] or g.get("rhyme") or ""
        if not ending:
            problems.append(f"ghazal {n}: neither a radif nor a rhyme")
        if "found_by" in g and g["found_by"] not in FINDERS:
            problems.append(f"ghazal {n}: found by {g['found_by']!r}, which finds nothing")
        if not g.get("source"):
            problems.append(f"ghazal {n}: no source")
        for i, couplet in enumerate(g["couplets"], 1):
            if len(couplet) != 2 or not all(h.strip() for h in couplet):
                problems.append(f"ghazal {n}, couplet {i}: not two half-lines")
                continue
            for h in couplet:
                odd = {
                    c
                    for c in h
                    if c not in ALLOWED_OTHER and "ARABIC" not in unicodedata.name(c, "")
                }
                if odd:
                    problems.append(
                        f"ghazal {n}, couplet {i}: characters outside Persian script {sorted(odd)}"
                    )
            if not couplet[1].rstrip(ENDING_MARKS).endswith(ending):
                what = "radif" if g["radif"] else "rhyme"
                problems.append(f"ghazal {n}, couplet {i}: doesn't end in the {what} {ending}")
        english = g.get("english")
        if english is not None:
            stanzas = english.get("stanzas") or []
            lines = [line for s in stanzas for line in s]
            if not divan.get("translation", {}).get("source"):
                problems.append(f"ghazal {n}: English without a recorded source")
            if not stanzas or not all(stanzas) or not all(line.strip() for line in lines):
                problems.append(f"ghazal {n}: English has an empty stanza or line")
            if any("ARABIC" in unicodedata.name(c, "") for line in lines for c in line):
                problems.append(f"ghazal {n}: English has Persian script in it")
        # The opening couplet of a ghazal rhymes in both half-lines.
        first = g["couplets"][0][0].rstrip(ENDING_MARKS)
        if not first.endswith(ending):
            problems.append(f"ghazal {n}: its opening half-line doesn't end in the radif or rhyme")
    return problems
