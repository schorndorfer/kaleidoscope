"""Synthesized instruments that sound Persian intervals exactly (core/music.py,
persia/dastgah.py, pl-tv7.7)."""

import json
import math

import numpy as np
import pytest

from persian_light.core.music import Mode, Pluck, Strike, measured_pitch, phrase, pluck, strike
from persian_light.persia import dastgah


def cents(f: float, ref: float) -> float:
    return 1200 * math.log2(f / ref)


def test_a_mode_gives_its_degrees_and_octaves():
    m = Mode("test", (0.0, 150.0, 300.0))
    assert m.pitch(100.0, 0) == pytest.approx(100.0)
    assert cents(m.pitch(100.0, 1), 100.0) == pytest.approx(150.0)
    assert m.pitch(100.0, 3) == pytest.approx(200.0)  # past the last degree: the next octave


@pytest.mark.parametrize("name", list(dastgah.MODES))
def test_every_degree_of_every_mode_sounds_in_tune(name):
    """A whole-sample delay tunes a plucked string only in steps of many cents; the loop's
    all-pass makes up the fraction, so even the koron degrees are exact."""
    mode, tonic = dastgah.MODES[name]
    base = dastgah.TONICS_HZ[tonic]
    for degree in range(len(mode.cents) + 1):
        f = mode.pitch(base, degree)
        for note in (
            pluck(f, 0.8, Pluck(detune=0.0)),
            strike(f, 0.8, Strike(detune=0.0)),
        ):
            assert cents(measured_pitch(note[2400:], near=f), f) == pytest.approx(0, abs=0.5)


def test_the_instruments_play_in_tune_with_their_paired_strings():
    """The courses are tuned a few cents apart, either side of the note, so it beats but
    stays centred: within 3 cents (a listener tells about 5 apart; a one-second spectrum
    can't resolve the pair, so its peak leans toward the louder course)."""
    f = dastgah.MODES["shur"][0].pitch(dastgah.TONICS_HZ["G"], 1)  # A-koron
    for voice in (dastgah.TAR, dastgah.SETAR):
        assert abs(cents(measured_pitch(pluck(f, 1.0, voice)[2400:], near=f), f)) < 3
    assert abs(cents(measured_pitch(strike(f, 1.0, dastgah.SANTUR)[2400:], near=f), f)) < 3


def test_the_koron_is_a_quarter_tone_below_the_natural():
    shur = dastgah.MODES["shur"][0].cents
    assert shur[1] == pytest.approx(200 + dastgah.KORON) == pytest.approx(150)
    chahargah = dastgah.MODES["chahargah"][0].cents
    assert chahargah[5] - chahargah[4] == pytest.approx(150)  # the fifth degree's neutral step


def _centroid(x: np.ndarray, sr: int = 48000) -> float:
    spectrum = np.abs(np.fft.rfft(x * np.hanning(x.size)))
    freqs = np.fft.rfftfreq(x.size, 1 / sr)
    return float((spectrum * freqs).sum() / spectrum.sum())


def test_the_tar_is_brighter_than_the_setar():
    """Brass plectrum against fingernail: the tar's attack has more of the high partials."""
    f = 196.0
    tar, setar = pluck(f, 0.3, dastgah.TAR), pluck(f, 0.3, dastgah.SETAR)
    assert _centroid(tar) > 1.15 * _centroid(setar)


def test_a_phrase_places_its_notes():
    mode = Mode("test", (0.0, 200.0))
    out = phrase(mode, 220.0, [(0, 0.0), (1, 0.5)], lambda f, s, seed: strike(f, s), ring=0.4)
    assert out.size == int(0.9 * 48000) + 1 and np.abs(out).max() == pytest.approx(0.9)
    second = out[int(0.55 * 48000) : int(0.85 * 48000)]
    assert cents(measured_pitch(second, near=246.9), 220.0) == pytest.approx(200, abs=3)


def test_the_build_writes_the_modes_and_the_voices(tmp_path):
    from persian_light.cli import build_assets

    manifest = build_assets(tmp_path / "assets")
    music = [a for a in json.loads(manifest.read_text())["assets"] if a["kind"] == "music"]
    modes = json.loads(
        (manifest.parent / next(a for a in music if a["id"] == "dastgah-modes")["path"]).read_text()
    )
    assert set(modes["modes"]) == set(dastgah.MODES) and "ours" in modes["status"]
    voices = {a["params"]["instrument"] for a in music if "params" in a}
    assert voices == set(dastgah.INSTRUMENTS)


def test_the_daf_sounds_its_skin_and_rings():
    """The frame drum (pl-yd9): a centre stroke's energy at the skin's lowest mode (settling
    a little below its tuning), a rim stroke brighter and shorter, the rings above 2 kHz."""
    from persian_light.core.music import SAMPLE_RATE, drum
    from persian_light.persia.dastgah import DAF

    dum = drum(1.5, DAF, "dum", 1)
    tak = drum(1.5, DAF, "tak", 1)
    assert np.isfinite(dum).all() and np.abs(dum).max() == pytest.approx(1.0)
    spec = np.abs(np.fft.rfft(dum))
    freqs = np.fft.rfftfreq(dum.size, 1 / SAMPLE_RATE)
    peak = freqs[np.argmax(spec * (freqs < 500))]
    assert DAF.fundamental * (1 - DAF.glide) - 3 <= peak <= DAF.fundamental + 1

    def centroid(x):
        s = np.abs(np.fft.rfft(x))
        return (s * freqs).sum() / s.sum()

    assert centroid(tak) > centroid(dum)
    tail = slice(int(0.6 * SAMPLE_RATE), None)
    assert np.abs(tak[tail]).max() < np.abs(dum[tail]).max()  # the rim stroke dies sooner
    assert (spec * (freqs > 2000)).sum() > 0.01 * spec.sum()  # the rings
