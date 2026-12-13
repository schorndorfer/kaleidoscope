"""Godot's drafting table sets one east window at a time (pl-0z9.2), the others keeping theirs."""

import json
import subprocess
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

ROOT = Path(__file__).parent.parent
GODOT = Path("/Applications/Godot.app/Contents/MacOS/Godot")


def test_setting_one_window_leaves_the_others(tmp_path):
    if not GODOT.exists():
        pytest.skip("Godot isn't installed")
    before, after = tmp_path / "before.png", tmp_path / "after.png"
    # With a window: the glass is drawn in a viewport, and a headless Godot draws nothing.
    command = [GODOT, "--path", ROOT / "godot", "--resolution", "320x180", "--fixed-fps", "30"]
    command += ["--script", ROOT / "tools" / "godot_drafting.gd", "--", "--mute"]
    command += ["--before", before, "--after", after]
    run = subprocess.run(
        [str(c) for c in command], capture_output=True, text=True, timeout=90
    )  # (a script error hangs it)
    lines = [x for x in run.stdout.splitlines() if x.startswith("PL drafting strips ")]
    assert lines and after.exists(), run.stdout[-2000:] + run.stderr[-2000:]
    strips = json.loads(lines[0].removeprefix("PL drafting strips "))
    a = np.asarray(Image.open(before).convert("RGBA"), float)
    b = np.asarray(Image.open(after).convert("RGBA"), float)
    w = a.shape[1]
    for k, s in enumerate(strips):
        i0, i1 = round(s["u0"] * w) + 2, round(s["u1"] * w) - 2
        diff = np.abs(a[:, i0:i1] - b[:, i0:i1]).mean()
        if k == 2:
            assert diff > 4, "the window set"  # (the clear wall between arches is in the strip)
            # pl-0z9.4: its arch's head too, where the flowers were (the top 2.1 m of the picture)
            head = np.abs(a[:400, i0:i1] - b[:400, i0:i1]).mean()
            assert head > 10, f"the set window's head is unchanged ({head:.1f})"
        else:
            assert diff < 1, f"window {k + 1} from the north changed"


def test_the_window_you_set_is_there_next_time(tmp_path):
    """pl-0z9.3: what you set is kept (here in a record of the test's own) and set again when
    you come back."""
    if not GODOT.exists():
        pytest.skip("Godot isn't installed")
    record = tmp_path / "windows.json"
    after, restored = tmp_path / "after.png", tmp_path / "restored.png"
    base = [GODOT, "--path", ROOT / "godot", "--resolution", "320x180", "--fixed-fps", "30"]
    base += ["--script", ROOT / "tools" / "godot_drafting.gd", "--", "--mute"]
    base += ["--windows_record", record]
    for extra in (
        ["--before", tmp_path / "before.png", "--after", after],
        ["--restored", restored],
    ):
        run = subprocess.run(
            [str(c) for c in base + extra], capture_output=True, text=True, timeout=90
        )
        assert run.returncode == 0, run.stdout[-2000:] + run.stderr[-2000:]
    assert json.loads(record.read_text()) == ["east-3:6.6.6:30:Kashan"]
    a = np.asarray(Image.open(after).convert("RGBA"), float)
    b = np.asarray(Image.open(restored).convert("RGBA"), float)
    assert np.abs(a - b).mean() < 1


# The first resonance in Godot (pl-0z9.4): the niche answers, the moment plays once, and what
# was found is kept beside the windows' record. `--found check` lets the watch answer without
# the light, so these name no answering window or hour.
SIX = "east-3:6.6.6:30:Kashan"  # never answers by the light: six points


def _niche(record, *extra, seconds=2):
    if not GODOT.exists():
        pytest.skip("Godot isn't installed")
    command = [GODOT, "--path", ROOT / "godot", "--resolution", "320x180", "--fixed-fps", "30"]
    command += ["--script", ROOT / "tools" / "godot_drafting.gd", "--", "--mute"]
    command += ["--windows_record", record, "--day", "172", "--hour", "8.5", "--clouds", "0"]
    command += ["--niche_seconds", str(seconds), *extra]
    run = subprocess.run([str(c) for c in command], capture_output=True, text=True, timeout=180)
    lines = [x for x in run.stdout.splitlines() if x.startswith("PL niche ")]
    assert lines, run.stdout[-2000:] + run.stderr[-2000:]
    return json.loads(lines[-1].removeprefix("PL niche "))


def _seen(got):  # what was found and the moments played
    return {k: got[k] for k in ("found", "moments")}


def test_the_niche_is_found_and_kept(tmp_path):
    record = tmp_path / "windows.json"
    assert _seen(_niche(record, "--glass", SIX, "--found", "check")) == {
        "found": ["niche"],
        "moments": 1,
    }
    assert json.loads((tmp_path / "windows.found.json").read_text()) == ["niche"]
    # Kept, though nothing answers this visit.
    assert _seen(_niche(record)) == {"found": ["niche"], "moments": 0}


def test_no_second_moment_while_one_plays_nor_after(tmp_path):
    """Setting another window mid-moment starts no second one, and nor does the watch's next
    look once the moment is over (about 30 s): the star in the niche is the same window's
    (--found check: the first window set answers)."""
    seen = _niche(
        tmp_path / "windows.json",
        *["--glass", SIX, "--found", "check", "--niche_set_at", "5:east-4:6.6.6:30:Kashan"],
        seconds=40,
    )
    assert seen["moments"] == 1


def test_it_answers_on_arrival(tmp_path):
    record = tmp_path / "windows.json"
    assert _niche(record, "--glass", SIX)["found"] == []  # six points: the light didn't answer
    # The restored windows, with no window set this visit.
    assert _seen(_niche(record, "--found", "check")) == {"found": ["niche"], "moments": 1}


def _book_ghazals(tmp_path, found):
    if not GODOT.exists():
        pytest.skip("Godot isn't installed")
    record = tmp_path / "found.json"
    record.write_text(json.dumps(found))
    command = [GODOT, "--path", ROOT / "godot", "--resolution", "320x180"]
    command += ["--script", ROOT / "tools" / "godot_book.gd", "--", "--found_record", record]
    run = subprocess.run([str(c) for c in command], capture_output=True, text=True, timeout=180)
    lines = [x for x in run.stdout.splitlines() if x.startswith("PL book ")]
    assert lines, run.stdout[-2000:] + run.stderr[-2000:]
    return json.loads(lines[-1].removeprefix("PL book "))


def test_the_book_holds_a_found_ghazal_only_once_found(tmp_path):
    divan = json.loads((ROOT / "src/persian_light/persia/texts/divan.json").read_text())
    hidden = {g["number"] for g in divan["ghazals"] if "found_by" in g}
    shown = {g["number"] for g in divan["ghazals"]} - hidden
    assert hidden, "no ghazal waits to be found"
    assert set(_book_ghazals(tmp_path, [])) == shown
    assert set(_book_ghazals(tmp_path, ["niche"])) == shown | hidden


def test_out_of_the_hall_the_moment_writes_nothing(tmp_path):
    """Out of the room the niche opens from, the moment is the light and a far setar; the
    couplet is for one who's there (owner, 11 Dec 2026). The Book still gets the ghazal."""
    court = _niche(tmp_path / "a.json", "--view", "pool", "--glass", SIX, "--found", "check")
    hall = _niche(tmp_path / "b.json", "--view", "glass", "--glass", SIX, "--found", "check")
    assert court["moments"] == 1 and court["found"] == ["niche"]
    assert court["written"] == 0
    assert hall["written"] == 1


# The drafting table's lamp (pl-0z9.10): its glass is the last design drawn at the table, kept
# beside the windows' record (windows-drawn.json by windows.json), as the web keeps it.
OPENING = "4.8.8:62:Shiraz:1"


def _lantern(tmp_path, choose="-", record=None, extra=()):
    """What the lantern and the board show once the scene has started (the kept record set
    again, if ``record``) and the table has drawn ``choose`` ("tiling,palette;..." or "-")."""
    if not GODOT.exists():
        pytest.skip("Godot isn't installed")
    command = [GODOT, "--path", ROOT / "godot", "--resolution", "320x180", "--fixed-fps", "30"]
    command += ["--script", ROOT / "tools" / "godot_drafting.gd", "--", "--mute"]
    command += ["--lantern", choose, *(["--windows_record", record] if record else []), *extra]
    run = subprocess.run([str(c) for c in command], capture_output=True, text=True, timeout=90)
    lines = [x for x in run.stdout.splitlines() if x.startswith("PL lantern ")]
    assert lines, run.stdout[-2000:] + run.stderr[-2000:]
    seen = json.loads(lines[0].removeprefix("PL lantern "))
    assert seen["glass"] == [931, 400], "the lantern's glass is a strip once round it"
    return seen


def _parts(said):
    tiling, _, palette, scale = said.split(":")
    return tiling, palette, scale


def test_the_lantern_shows_the_opening_design_at_first(tmp_path):
    seen = _lantern(tmp_path, record=tmp_path / "windows.json")
    assert seen["lantern"] == OPENING
    assert seen["board"] == OPENING


def test_drawing_changes_the_lantern_and_it_is_kept(tmp_path):
    record = tmp_path / "windows.json"
    drawn = _lantern(tmp_path, "6.6.6,Kashan", record=record)
    assert _parts(drawn["lantern"]) == ("6.6.6", "Kashan", "1")
    back = _lantern(tmp_path, record=record)  # without a window set
    assert _parts(back["lantern"]) == ("6.6.6", "Kashan", "1")
    assert back["board"] == back["lantern"]  # the board opens as the lantern


def test_a_corrupt_saved_design_falls_back(tmp_path):
    (tmp_path / "windows-drawn.json").write_text(json.dumps({"tiling": "9.9.9"}))
    seen = _lantern(tmp_path, record=tmp_path / "windows.json")
    assert seen["lantern"] == OPENING
    assert seen["board"] == OPENING


def test_girih_leaves_the_lantern_as_it_was(tmp_path):
    seen = _lantern(tmp_path, "6.6.6;girih")
    assert _parts(seen["lantern"])[0] == "6.6.6"
    assert seen["board"].startswith("girih:")


def test_a_view_that_keeps_nothing_still_shows_the_drawing(tmp_path):
    seen = _lantern(tmp_path, "3.12.12,Kashan", extra=["--glass", "east-3:6.6.6:30:Kashan"])
    assert _parts(seen["lantern"]) == ("3.12.12", "Kashan", "1")
    assert not list(tmp_path.iterdir()), "a run that keeps nothing wrote nothing"
    assert _lantern(tmp_path)["lantern"] == OPENING


def test_answering_window_becomes_the_hub_shade(tmp_path):
    record = tmp_path / "windows.json"
    shade = tmp_path / "windows.shade.json"
    _niche(record, "--glass", SIX)
    assert not shade.exists()
    _niche(record, "--found", "check")
    assert json.loads(shade.read_text()) == {"world": "persia", "sentence": SIX}
    record.write_text("[]")  # the window can change after the moment

    assets = ROOT / "web/public/assets"
    manifest = json.loads((assets / "manifest.json").read_text())
    manifest["worlds"].append(dict(manifest["worlds"][0], id="next"))
    (tmp_path / "manifest.json").write_text(json.dumps(manifest))
    for folder in ("persia", "shared"):
        (tmp_path / folder).symlink_to(assets / folder, target_is_directory=True)

    def hub(name):
        shot = tmp_path / f"{name}.png"
        command = [GODOT, "--path", ROOT / "godot", "--resolution", "640x360", "--fixed-fps", "30"]
        command += ["res://hub.tscn", "--", "--assets", tmp_path, "--windows_record", record]
        command += ["--shot", shot, "--frames", "25", "--turn", "57"]
        run = subprocess.run(command, capture_output=True, text=True, timeout=90)
        assert shot.exists() and "PL the mosaic completes" in run.stdout, run.stdout + run.stderr
        assert "SCRIPT ERROR" not in run.stderr, run.stderr
        return run.stdout, np.asarray(Image.open(shot).convert("RGB"), float)

    log, earned = hub("earned")
    assert f"PL shade {SIX} -> next" in log
    shade.write_text('{"world":"persia","sentence":"bad"}')
    log, original = hub("original")
    assert "PL shade " not in log
    assert np.abs(earned - original).mean() > 1
