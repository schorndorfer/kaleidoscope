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


def test_no_second_moment_while_one_plays(tmp_path):
    seen = _frames(
        tmp_path,
        [f"twice={HALL}&record=t&glass={SIX}&found=check"],
        SECONDS="9",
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
