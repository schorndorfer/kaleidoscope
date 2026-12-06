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
