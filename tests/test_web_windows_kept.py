"""The web viewer keeps the windows you set between visits (pl-0z9.3), in the browser."""

import os
import subprocess
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

ROOT = Path(__file__).parent.parent
CHROME = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
HALL = "view=glass&t=8.5&day=172&clouds=0"
THIRD = (slice(250, 450), slice(730, 815))  # the 3rd east window from the north, in this view


def test_the_window_you_set_is_there_next_time(tmp_path):
    if not (ROOT / "web" / "node_modules").is_dir() or not CHROME.exists():
        pytest.skip("the web viewer or Chrome isn't installed")
    pages = [
        f"set={HALL}&record=t&glass=east-3:6.6.6:30:Kashan",  # set, and kept in record t
        f"view={HALL}&glass=east-4:4.8.8:70:Isfahan",  # a view: keeps nothing, loads nothing
        f"back={HALL}&record=t",  # come back
    ]
    run = subprocess.run(
        ["node", str(ROOT / "tools" / "web_frames.mjs"), str(tmp_path), *pages],
        capture_output=True,
        text=True,
        timeout=300,
        env={**os.environ, "WIDTH": "1280", "HEIGHT": "720"},
    )
    assert run.returncode == 0, run.stdout[-2000:] + run.stderr[-2000:]
    seen = {
        n: np.asarray(Image.open(tmp_path / f"web-{n}.png").convert("RGB"), float)[THIRD]
        for n in ("set", "view", "back")
    }
    assert np.abs(seen["back"] - seen["set"]).mean() < 1
    assert np.abs(seen["view"] - seen["set"]).mean() > 10
