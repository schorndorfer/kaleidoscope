"""The Book's Hafez text (persia/divan.py, pl-eg7.2)."""

from persian_light.persia.divan import check, load


def test_the_text_is_sound():
    assert check(load()) == []


def test_ghazal_3_is_whole():
    g = next(g for g in load()["ghazals"] if g["number"] == 3)
    assert len(g["couplets"]) == 9  # as Ganjoor's page numbers them
    assert g["couplets"][0][0].startswith("اگر آن تُرکِ شیرازی")
    assert g["couplets"][-1][0].endswith("حافظ")  # the takhallus, in the last couplet


def test_check_catches_damage():
    divan = load()
    g = divan["ghazals"][0]
    broken = {
        **divan,
        "ghazals": [{**g, "couplets": [*g["couplets"][:-1], [g["couplets"][-1][0] + "x", "abc"]]}],
    }
    problems = check(broken)
    assert any("outside Persian script" in p for p in problems)
    assert any("radif" in p for p in problems)


def test_ghazal_1_is_whole():
    g = next(g for g in load()["ghazals"] if g["number"] == 1)
    assert len(g["couplets"]) == 7  # Ganjoor: تعداد ابیات ۷
    assert g["couplets"][0][0].startswith("اَلا یا اَیُّهَا السّاقی")
    assert "حافظ" in g["couplets"][-1][0]  # the takhallus, in the last couplet


def test_bells_english_rides_with_each_ghazal():
    """Bell's poems I and V (1897), as Project Gutenberg's text has them: ghazal 1 is her I,
    ghazal 3 her V, in stanzas, the takhallus in the last."""
    divan = load()
    assert divan["translation"]["source"] == "https://www.gutenberg.org/ebooks/74883"
    by_number = {g["number"]: g["english"] for g in divan["ghazals"]}
    one, three = by_number[1], by_number[3]
    assert one["bell_number"] == "I" and three["bell_number"] == "V"
    assert one["stanzas"][0][0] == "Arise, oh Cup-bearer, rise! and bring"
    assert three["stanzas"][0][0] == "Oh Turkish maid of Shiraz! in thy hand"
    assert [len(s) for s in one["stanzas"]] == [8, 8, 4, 4, 4]
    assert [len(s) for s in three["stanzas"]] == [7, 7, 7, 7, 4]
    for e in (one, three):
        assert "Hafiz" in " ".join(e["stanzas"][-1])
        # No printed page numbers caught in the extraction.
        assert not any(line[0].isdigit() for s in e["stanzas"] for line in s)


def test_check_catches_missing_english():
    divan = load()
    g = divan["ghazals"][0]
    broken = {**divan, "ghazals": [{**g, "english": {"bell_number": "I", "stanzas": [["", "x"]]}}]}
    assert any("empty stanza or line" in p for p in check(broken))
    unsourced = {k: v for k, v in divan.items() if k != "translation"}
    assert any("without a recorded source" in p for p in check(unsourced))


def test_a_found_ghazal_is_whole_and_copied():
    """Ghazal 490 (Bell's XXIV), found in the Glass Hall's niche: Ganjoor's text, ten couplets,
    rhyming on ـایی with no refrain (radif), and Bell's five stanzas of seven lines."""
    divan = load()
    g = next(g for g in divan["ghazals"] if g["number"] == 490)
    assert g["found_by"] == "niche"
    assert g["source"] == "https://ganjoor.net/hafez/ghazal/sh490"
    assert check({**divan, "ghazals": [g]}) == []
    assert len(g["couplets"]) == 10  # Ganjoor: ten couplets
    assert g["couplets"][0][0].startswith("در همه دِیر مغان")
    assert "حافظ" in g["couplets"][-1][0]  # the takhallus, in the last couplet
    e = g["english"]
    assert e["bell_number"] == "XXIV"
    assert e["stanzas"][0][0] == "Not one is filled with madness like to mine"
    assert e["stanzas"][0][5] == "One ray of light from out Thy dwelling-place"
    assert [len(s) for s in e["stanzas"]] == [7, 7, 7, 7, 7]
    assert "Hafiz" in " ".join(e["stanzas"][-1])
    assert not any(line[0].isdigit() for s in e["stanzas"] for line in s)


def test_check_knows_who_finds_a_ghazal():
    divan = load()
    g = next(g for g in divan["ghazals"] if g["number"] == 490)
    stray = {**divan, "ghazals": [{**g, "found_by": "floor"}]}
    assert any("found by" in p for p in check(stray))


def test_check_holds_a_ghazal_without_radif_to_its_rhyme():
    divan = load()
    g = next(g for g in divan["ghazals"] if g["number"] == 490)
    off = [*g["couplets"][:-1], [g["couplets"][-1][0], "آه اگر از پی امروز بُوَد فردا"]]
    assert any("rhyme" in p for p in check({**divan, "ghazals": [{**g, "couplets": off}]}))
