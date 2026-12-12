"""The drafting table's lamp in the web viewer (pl-0z9.10): its glass is the last design drawn
at the table, and it is kept between visits with the board, in the browser. The pages of one
run share their storage; ``window.__drafting`` (the dev server) works the table's controls."""

import json
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
CHROME = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
HALL = "view=glass&t=8.5&day=172&clouds=0"
OPENING = "4.8.8:62:Shiraz:1"


def _frames(tmp_path, pages, **env):
    if not (ROOT / "web" / "node_modules").is_dir() or not CHROME.exists():
        pytest.skip("the web viewer or Chrome isn't installed")
    run = subprocess.run(
        ["node", str(ROOT / "tools" / "web_frames.mjs"), str(tmp_path), *pages],
        capture_output=True,
        text=True,
        timeout=600,
        env={**os.environ, "WIDTH": "640", "HEIGHT": "360", "SECONDS": "8", **env},
    )
    assert run.returncode == 0, run.stdout[-2000:] + run.stderr[-2000:]
    return {
        Path(line.split(" ", 2)[0]).stem.removeprefix("web-"): json.loads(line.split(" ", 2)[2])
        for line in run.stdout.splitlines()
        if line.startswith(str(tmp_path))
    }


def _on(page: str, script: str) -> str:
    """An AT script that runs only on pages whose address names ``page`` (x=<page>)."""
    return f"6:if (location.search.includes('x={page}')) {{ {script} }}"


def _parts(said: str) -> tuple[str, str, str]:
    tiling, _, palette, scale = said.split(":")
    return tiling, palette, scale


def test_the_lantern_shows_the_opening_design_at_first(tmp_path):
    seen = _frames(tmp_path, [f"first={HALL}&record=t"])
    assert seen["first"]["lantern"] == OPENING


def test_drawing_changes_the_lantern_and_it_is_kept(tmp_path):
    seen = _frames(
        tmp_path,
        [f"draw={HALL}&record=t&x=draw", f"back={HALL}&record=t"],
        AT=_on("draw", "window.__drafting.choose({tiling: '6.6.6', palette: 'Kashan'})"),
    )
    assert _parts(seen["draw"]["lantern"]) == ("6.6.6", "Kashan", "1")
    assert _parts(seen["back"]["lantern"]) == ("6.6.6", "Kashan", "1")  # without a window set
    assert seen["back"]["board"] == seen["back"]["lantern"]  # the board opens as the lantern


def test_a_corrupt_saved_design_falls_back(tmp_path):
    bad = json.dumps({"tiling": "9.9.9"})
    seen = _frames(
        tmp_path,
        [f"spoil={HALL}&record=t&x=spoil", f"back={HALL}&record=t"],
        AT=_on("spoil", f"localStorage.setItem('kaleidoscope/record/t-drawn', {json.dumps(bad)})"),
    )
    assert seen["back"]["lantern"] == OPENING
    assert seen["back"]["board"] == OPENING


def test_girih_leaves_the_lantern_as_it_was(tmp_path):
    seen = _frames(
        tmp_path,
        [f"girih={HALL}&record=t&x=girih"],
        AT=_on(
            "girih",
            "window.__drafting.choose({tiling: '6.6.6'});"
            " window.__drafting.choose({tiling: 'girih'})",
        ),
    )
    assert _parts(seen["girih"]["lantern"])[0] == "6.6.6"
    assert seen["girih"]["board"].startswith("girih:")


def test_a_view_that_keeps_nothing_still_shows_the_drawing(tmp_path):
    seen = _frames(
        tmp_path,
        [f"nokeep={HALL}&glass=east-3:6.6.6:30:Kashan&x=nokeep", f"after={HALL}"],
        AT=_on("nokeep", "window.__drafting.choose({tiling: '3.12.12', palette: 'Kashan'})"),
    )
    assert _parts(seen["nokeep"]["lantern"]) == ("3.12.12", "Kashan", "1")
    assert seen["after"]["lantern"] == OPENING
