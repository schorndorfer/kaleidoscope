import dataclasses
import math
import wave

import numpy as np
import pytest

from persian_light.core.acoustics import (
    AIR,
    BANDS,
    MATERIALS,
    _band_weights,
    impulse_response,
    reverb_times,
    room_acoustics,
    write_wav,
)
from persian_light.persia.glass_hall import glass_hall

SR = 16000  # enough for the 4 kHz band; keeps the tests quick


@pytest.fixture(scope="module")
def hall():
    return glass_hall(("glass",), ("a", "b", "c"))


def test_sabine_matches_a_hand_calculation():
    # A 10 m cube of plaster: V = 1000 m³, S = 600 m².
    sabine, eyring = reverb_times(1000.0, {"plaster": 600.0})
    a = 600 * MATERIALS["plaster"][3]  # 1 kHz
    assert sabine[3] == pytest.approx(0.161 * 1000 / (a + 4 * AIR[3] * 1000))
    assert all(e < s for e, s in zip(eyring, sabine, strict=True))  # Eyring is always shorter


def test_hall_volume_and_surfaces_are_plausible(hall):
    a = room_acoustics(hall)
    # 28 × 13 m with vaults springing at 4.2 m and crowning at 7.7 m.
    assert 28 * 13 * 4.2 < a.volume < 28 * 13 * 7.7
    assert a.surfaces["carpet"] == pytest.approx(sum(c.width * c.length for c in hall.carpets))
    assert a.surfaces["glass"] > 7 * 2.8 * 3.5  # seven orosi doors
    assert a.surfaces["marble"] == pytest.approx(12 * 2 * math.pi * 0.3 * 4.2)
    assert set(a.surfaces) == {"carpet", "glass", "marble", "plaster", "stone"}


def test_carpets_shorten_the_reverberation(hall):
    with_carpets = room_acoustics(hall)
    bare = room_acoustics(dataclasses.replace(hall, carpets=()))
    mid = BANDS.index(1000)
    assert with_carpets.eyring[mid] < 0.5 * bare.eyring[mid]
    # Stone and plaster ring longest in the bass; carpets mostly absorb the middle and top.
    assert with_carpets.eyring[0] > with_carpets.eyring[mid] > with_carpets.eyring[-1]


def test_band_weights_sum_to_one():
    freqs = np.linspace(0, SR / 2, 2001)
    assert np.allclose(sum(_band_weights(freqs)), 1.0)


def _measured_rt(ir: np.ndarray, band: int) -> float:
    """Schroeder backward integration of one band, fitted from −5 to −25 dB (T20)."""
    n = len(ir)
    w = _band_weights(np.fft.rfftfreq(n, 1 / SR))[band]
    x = np.fft.irfft(np.fft.rfft(ir) * w, n)
    energy = np.cumsum((x**2)[::-1])[::-1]
    db = 10 * np.log10(energy / energy[0] + 1e-30)
    t = np.arange(n) / SR
    fit = (db <= -5) & (db >= -25)
    slope = np.polyfit(t[fit], db[fit], 1)[0]  # dB per second
    return -60 / slope


def test_impulse_response_decays_at_the_computed_rates(hall):
    a = room_acoustics(hall)
    ir = impulse_response(a, sample_rate=SR, max_seconds=8)
    assert ir.shape[1] == 2 and np.abs(ir).max() == pytest.approx(0.9)
    # The tail starts after one mean free path.
    onset = np.argmax(np.abs(ir[:, 0]) > 1e-6) / SR
    assert onset == pytest.approx(a.mean_free_path / 343, abs=2 / SR)
    for band in (1, 3, 4):  # 250 Hz, 1 kHz, 2 kHz (outer bands overlap the band edges)
        assert _measured_rt(ir[:, 0], band) == pytest.approx(a.eyring[band], rel=0.15)
    # Left and right are independent noise, so the reverb surrounds the listener.
    assert abs(np.corrcoef(ir[:, 0], ir[:, 1])[0, 1]) < 0.1


def test_wav_round_trip(tmp_path):
    samples = np.stack([np.linspace(-0.5, 0.5, 100), np.zeros(100)], axis=1)
    path = tmp_path / "ir.wav"
    write_wav(path, samples, SR)
    with wave.open(str(path)) as w:
        assert (w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()) == (
            2,
            2,
            SR,
            100,
        )


def test_a_room_alone_loses_sound_through_its_doors():
    """Taken alone, a room's doorway to another room absorbs (what leaves doesn't return),
    so a small vestibule doesn't ring like a sealed stone box; taken with its neighbour,
    the doorway between them absorbs nothing; a shut door is wood (pl-tv7.6)."""
    from persian_light.persia.build import _layout

    layout = _layout()
    vestibule = room_acoustics(layout, rooms={"vestibule"})
    doors = sum(
        o.polygon.area
        for i in range(len(layout.room("vestibule").walls()))
        for o in layout.room("vestibule").openings.get(i, ())
        if o.kind == "door"
    )
    assert vestibule.surfaces["open"] == pytest.approx(doors)
    assert vestibule.eyring[BANDS.index(500)] < 2.5  # it was 7.7 s with the doors as nothing
    together = room_acoustics(layout, rooms={"vestibule", "court"})
    open_court = room_acoustics(layout, rooms={"court"}).surfaces["open"]
    alone_open = vestibule.surfaces["open"] + open_court
    assert together.surfaces["open"] < alone_open  # the door between them no longer counts
    shut = next(
        (o for r in layout.rooms for i in range(len(r.walls())) for o in r.openings.get(i, ())
         if o.kind == "door" and o.shut),
        None,
    )  # fmt: skip
    if shut is not None:
        assert "wood" in room_acoustics(layout).surfaces


def test_every_room_of_the_connected_spaces_has_its_own_reverb(tmp_path):
    """The build gives each room its acoustics and impulse response; the dome rings longer
    than the open court, and the hall (the space's own reverb) shares its file."""
    import json

    from persian_light.cli import build_assets

    manifest_path = build_assets(tmp_path / "assets")
    root = manifest_path.parent
    ids = {a["id"]: a for a in json.loads(manifest_path.read_text())["assets"]}
    data = json.loads((root / ids["nasir-al-mulk"]["path"]).read_text())
    rooms = data["acoustics"]["rooms"]
    assert set(rooms) == {r["id"] for r in data["rooms"]}
    for r in rooms.values():
        assert (root / ids[r["impulse_response"]]["path"]).is_file()
    mid = BANDS.index(1000)
    assert rooms["dome"]["rt60_eyring_s"][mid] > 3 * rooms["court"]["rt60_eyring_s"][mid]
    assert rooms["hall"]["impulse_response"] == data["acoustics"]["impulse_response"]
