"""The web viewer's first resonance (pl-0z9.4): the niche answers, the moment plays once, and
what was found is kept between visits, in the browser. ``found=check`` (the dev server only)
lets the watch answer without the light, so these tests name no answering window or hour."""

import json
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
CHROME = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
HALL = "view=glass&t=8.5&day=172&clouds=0"
SIX = "east-3:6.6.6:30:Kashan"  # never answers by the light: six points


def _frames(tmp_path, pages, **env):
    if not (ROOT / "web" / "node_modules").is_dir() or not CHROME.exists():
        pytest.skip("the web viewer or Chrome isn't installed")
    run = subprocess.run(
        ["node", str(ROOT / "tools" / "web_frames.mjs"), str(tmp_path), *pages],
        capture_output=True,
        text=True,
        timeout=600,
        env={**os.environ, "WIDTH": "640", "HEIGHT": "360", **env},
    )
    assert run.returncode == 0, run.stdout[-2000:] + run.stderr[-2000:]
    # One line a page: the picture, the backend, and #scene's data attributes.
    return {
        Path(line.split(" ", 2)[0]).stem.removeprefix("web-"): json.loads(line.split(" ", 2)[2])
        for line in run.stdout.splitlines()
        if line.startswith(str(tmp_path))
    }


def test_the_niche_is_found_and_kept(tmp_path):
    seen = _frames(
        tmp_path,
        [f"found={HALL}&record=t&glass={SIX}&found=check", f"back={HALL}&record=t"],
    )
    assert seen["found"]["found"] == "niche"
    assert seen["found"]["moment"] == "1"
    assert seen["back"]["found"] == "niche"  # kept, though nothing answered this visit
    assert seen["back"]["moment"] == "0"


def test_no_second_moment_while_one_plays_nor_after(tmp_path):
    """Setting another window mid-moment starts no second one, and nor does the watch's next
    look once the moment is over (about 30 s): the star in the niche is the same window's
    (found=check: the first window set answers)."""
    seen = _frames(
        tmp_path,
        [f"twice={HALL}&record=t&glass={SIX}&found=check"],
        SECONDS="40",
        AT="5:window.__setGlass('east-4:6.6.6:30:Kashan')",
    )
    assert seen["twice"]["moment"] == "1"


def test_it_answers_on_arrival(tmp_path):
    seen = _frames(
        tmp_path,
        [f"set={HALL}&record=u&glass={SIX}", f"arrive={HALL}&record=u&found=check"],
    )
    assert seen["set"].get("found", "") == ""  # six points: the light didn't answer
    assert seen["arrive"]["found"] == "niche"  # the restored windows, with no window set
    assert seen["arrive"]["moment"] == "1"


def test_a_view_that_keeps_nothing_still_answers(tmp_path):
    """A ?glass= view keeps no record between visits, but the windows it sets are this visit's,
    and the niche can answer them (as Godot's --glass); the next ordinary visit finds nothing of
    it saved, neither its windows nor what it found (pl-ca2.3)."""
    seen = _frames(tmp_path, [f"view={HALL}&glass={SIX}&found=check", f"after={HALL}"])
    assert seen["view"]["moment"] == "1"
    assert seen["view"]["found"] == "niche"
    assert seen["after"]["found"] == ""
    assert seen["after"]["moment"] == "0"


def test_out_of_the_hall_the_moment_writes_nothing(tmp_path):
    """Out of the room the niche opens from, the moment is the light and a far setar; the
    couplet is for one who's there (owner, 11 Dec 2026). The Book still gets the ghazal."""
    court = "view=pool&t=8.5&day=172&clouds=0"
    seen = _frames(
        tmp_path,
        [f"court={court}&glass={SIX}&found=check", f"hall={HALL}&glass={SIX}&found=check"],
    )
    assert seen["court"]["moment"] == "1"
    assert seen["court"]["found"] == "niche"
    assert seen["court"]["written"] == "0"
    assert seen["hall"]["written"] == "1"
