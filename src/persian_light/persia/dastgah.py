"""Persia's sound grammar beside its visual one: the dastgāh modes as intervals, and the tar,
setar and santur as synthesized voices that can sound them (core/music.py).

Persian art music is organised in dastgāhs (and their derived āvāzes), each a family of
melodic models (gushehs) round a characteristic scale. Its intervals are not those of
Western equal temperament: besides whole tones and semitones it has *neutral* steps, written
since Ali-Naqi Vaziri (early 20th century) with the koron (lowering a note by about a
quarter tone) and the sori (raising one by about a quarter tone). In that notation an octave
has 24 quarter tones, and the modes below are written so: 50 cents a quarter tone. Measured
performances (Hormoz Farhat, *The Dastgāh Concept in Persian Music*, 1990) show the neutral
steps vary by player, mode and context, and are rarely exact quarter tones; so ``KORON`` and
``SORI`` are parameters, not facts, and a mode's koron degrees can be retuned in one place.

**Ours, not sourced**: the scales here are the author's understanding of each mode's
commonly taught basic scale, in Vaziri's notation, on a conventional tonic. A mode is far
more than its scale (its gushehs, its shāhed or focal note, its cadences), none of which is
modelled. To check in the expert review (pl-pqa, docs/expert-review.md).
"""

from __future__ import annotations

from dataclasses import asdict

from persian_light.core.music import Membrane, Mode, Pluck, Strike

KORON = -50.0  # cents: a note lowered "about a quarter tone" (Vaziri); in practice it varies
SORI = 50.0  # cents: raised about a quarter tone


def _degrees(*steps: tuple[float, float]) -> tuple[float, ...]:
    """Degrees as (semitones above the tonic, accidental in cents)."""
    return tuple(100.0 * s + acc for s, acc in steps)


NATURAL = 0.0

# Each mode's basic scale above its tonic, in Vaziri's quarter-tone notation, with the tonic
# it's commonly taught on (G4 is 392 Hz; these sit an octave down for the instruments).
MODES: dict[str, tuple[Mode, str]] = {
    # Shur, the "mother" dastgāh: a neutral second, a minor third.
    "shur": (
        Mode(
            "shur",
            _degrees(
                (0, NATURAL),
                (2, KORON),
                (3, NATURAL),
                (5, NATURAL),
                (7, NATURAL),
                (8, NATURAL),
                (10, NATURAL),
            ),
        ),
        "G",  # G, A-koron, B♭, C, D, E♭, F
    ),
    # Homayoun: a neutral second and a major third above the tonic.
    "homayoun": (
        Mode(
            "homayoun",
            _degrees(
                (0, NATURAL),
                (2, KORON),
                (4, NATURAL),
                (5, NATURAL),
                (7, NATURAL),
                (8, NATURAL),
                (10, NATURAL),
            ),
        ),
        "G",  # G, A-koron, B, C, D, E♭, F
    ),
    # Chahargah: neutral seconds on the first and fifth degrees, each followed by a step and
    # a half to a major third.
    "chahargah": (
        Mode(
            "chahargah",
            _degrees(
                (0, NATURAL),
                (2, KORON),
                (4, NATURAL),
                (5, NATURAL),
                (7, NATURAL),
                (9, KORON),
                (11, NATURAL),
            ),
        ),
        "C",  # C, D-koron, E, F, G, A-koron, B
    ),
    # Mahur: the same notes as the Western major scale.
    "mahur": (
        Mode(
            "mahur",
            _degrees(
                (0, NATURAL),
                (2, NATURAL),
                (4, NATURAL),
                (5, NATURAL),
                (7, NATURAL),
                (9, NATURAL),
                (11, NATURAL),
            ),
        ),
        "C",
    ),
    # Navā, as the tour's soundtrack takes it (prototypes/music/nava.py): Shur's notes with
    # the tonic on Shur's fourth degree (docs/references.md).
    "nava": (
        Mode(
            "nava",
            _degrees(
                (0, NATURAL),
                (2, NATURAL),
                (3, NATURAL),
                (5, NATURAL),
                (7, NATURAL),
                (9, KORON),
                (10, NATURAL),
            ),
        ),
        "G",  # G, A, B♭, C, D, E-koron, F
    ),
}

TONICS_HZ = {"C": 130.81, "G": 196.0}  # C3 and G3: in the instruments' middle register


# The instruments, as synthesized voices (core/music.py). Character, not measurement.
# The tar: a double-bellied mulberry lute with a lambskin face, plucked with a small brass
# plectrum (mezrāb): bright, a crisp attack, paired steel courses, the skin's ringing.
TAR = Pluck(
    decay=0.994, brightness=0.85, position=0.12, detune=3.0, body=((320.0, 0.35), (1100.0, 0.2))
)
# The setār ("three strings", now four): smaller, wooden-faced, plucked with the nail of the
# index finger: softer, quieter, sustaining longer.
SETAR = Pluck(decay=0.9975, brightness=0.3, position=0.25, detune=2.0, body=((420.0, 0.25),))
# The santur: a trapezoidal hammered dulcimer, each note on four strings struck with two light
# wooden hammers (mezrāb): bright, ringing long, the strings beating gently.
SANTUR = Strike(partials=9, stretch=0.0004, decay=0.9, decay_per_partial=1.4, detune=2.5)

INSTRUMENTS = {"tar": TAR, "setar": SETAR, "santur": SANTUR}
# The daf: a large frame drum (half a metre and more across) with rings of metal inside its
# frame, played in Sufi gatherings: a deep, slow dum from the middle of the skin, a bright
# tak near the rim, and the rings' shimmer. A drum, so not among the tuned INSTRUMENTS.
DAF = Membrane(fundamental=58.0, decay=3.2, decay_per_mode=2.2, jingles=0.28, glide=0.05)


def to_json() -> dict:
    """The modes, for renderers and the explainer: each mode's degrees in cents, its tonic,
    the koron and sori sizes used, and the instruments' settings."""
    return {
        "notation": "Vaziri's quarter tones: a koron lowers, a sori raises, by about 50 cents",
        "koron_cents": KORON,
        "sori_cents": SORI,
        "status": "ours, not sourced: to check in the expert review (pl-pqa)",
        "modes": {
            name: {"cents": list(mode.cents), "tonic": tonic, "tonic_hz": TONICS_HZ[tonic]}
            for name, (mode, tonic) in MODES.items()
        },
        # The voices' settings (core/music.py), so a renderer synthesizes the same strings.
        "instruments": {
            name: {"model": "strike" if isinstance(v, Strike) else "pluck", **asdict(v)}
            for name, v in INSTRUMENTS.items()
        },
    }
