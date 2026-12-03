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
