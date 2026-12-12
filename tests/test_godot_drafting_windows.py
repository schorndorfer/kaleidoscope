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
            # pl-0z9.4: its arch's head too, where the sunburst was (the top 2.1 m of the picture)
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


def test_the_niche_is_found_and_kept(tmp_path):
    record = tmp_path / "windows.json"
    assert _niche(record, "--glass", SIX, "--found", "check") == {"found": ["niche"], "moments": 1}
    assert json.loads((tmp_path / "windows.found.json").read_text()) == ["niche"]
    # Kept, though nothing answers this visit.
    assert _niche(record) == {"found": ["niche"], "moments": 0}


def test_no_second_moment_while_one_plays(tmp_path):
    seen = _niche(
        tmp_path / "windows.json",
        *["--glass", SIX, "--found", "check", "--niche_set_at", "5:east-4:6.6.6:30:Kashan"],
        seconds=9,
    )
    assert seen["moments"] == 1


def test_it_answers_on_arrival(tmp_path):
    record = tmp_path / "windows.json"
    assert _niche(record, "--glass", SIX)["found"] == []  # six points: the light didn't answer
    # The restored windows, with no window set this visit.
    assert _niche(record, "--found", "check") == {"found": ["niche"], "moments": 1}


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
