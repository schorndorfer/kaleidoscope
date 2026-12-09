"""Reference frames from Godot and the web viewer, to check that work on the renderers
leaves Persia looking the same (pl-8xw.1). ``persian-light baseline`` checks the assets.

    uv run python tools/frames.py capture frames/before
    ... change a renderer ...
    uv run python tools/frames.py capture frames/after
    uv run python tools/frames.py compare frames/before frames/after

``plain <folder>`` builds the plain test world (tests/plain_world.py) and draws it in both and in
Cycles, to look at: it has no reference.

``frames/`` is ignored by git: to make the "before" again, capture from the commit before the
change. Use the same machine and the same assets, bakes included, for both. Godot opens a
window for each frame; leave the mouse and keyboard off it (pl-iwu).
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
GODOT = "/Applications/Godot.app/Contents/MacOS/Godot"
BLOCK = 8  # pixels: differences are averaged over blocks this size, so sparkle cancels out
# Of 255, in any channel. Between identical runs the worst block differed by 2.6 (the web's
# water). The whole frame's mean is held tighter, since a dark room's light can be wrong by
# a lot and move each pixel by one.
BLOCK_TOLERANCE = 5.0
MEAN_TOLERANCE = 0.25

# name: (view, hour, day). Every kind of space, by day, in winter and under a full moon.
VIEWS = {
    "pool": ("pool", 9, 172),
    "pool-moon": ("pool", 23, 364),  # the full moon of 29 December 1876
    "garden": ("garden", 15, 80),
    "glass": ("glass", 8, 172),
    "glass-winter": ("glass", 9.5, 355),
    "iwan": ("iwan", 16, 172),
    "hammam": ("hammam", 12, 172),
    "dome": ("dome", 10, 172),
}


def compare(first: Path, second: Path) -> list[str]:
    """The frames that differ between two folders, a line each; empty if none do."""
    a, b = ({p.name for p in folder.glob("*.png")} for folder in (first, second))
    if not a | b:
        return ["no frames to compare"]
    problems = [f"{name}: only in the first" for name in a - b]
    problems += [f"{name}: only in the second" for name in b - a]
    for name in a & b:
        x, y = (np.asarray(Image.open(f / name).convert("RGB"), float) for f in (first, second))
        if x.shape != y.shape:
            problems.append(f"{name}: sizes differ")
            continue
        worst = _block_means(x - y)
        shift = np.abs((x - y).mean(axis=(0, 1))).max()
        if worst.max() > BLOCK_TOLERANCE or shift > MEAN_TOLERANCE:
            row, col = np.unravel_index(worst.argmax(), worst.shape)
            problems.append(
                f"{name}: mean differs by {shift:.2f} of 255, most by {worst.max():.1f} "
                f"near x={col * BLOCK}, y={row * BLOCK}"
            )
    return sorted(problems)


def _block_means(diff: np.ndarray) -> np.ndarray:
    """The largest channel's absolute mean difference in each block (edges cropped)."""
    h, w = (n // BLOCK for n in diff.shape[:2])
    blocks = diff[: h * BLOCK, : w * BLOCK].reshape(h, BLOCK, w, BLOCK, 3)
    return np.abs(blocks.mean(axis=(1, 3))).max(axis=2)


def capture_godot(out: Path) -> None:
    shots = {
        name: ["--view", view, "--hour", str(hour), "--day", str(day)]
        for name, (view, hour, day) in VIEWS.items()
    }
    shots["aerial"] = ["--view", "aerial", "--hour", "10", "--day", "172"]
    for name, options in shots.items():
        _godot(out / f"godot-{name}.png", [], ["--clouds", "0", "--bare", "--mute", *options])
    _godot(out / "godot-hub.png", ["res://hub.tscn"], ["--day", "172", "--hour", "22"])


def _godot(png: Path, scene: list[str], options: list[str]) -> None:
    shot = ["--clean", "--shot", str(png), "--frames", "60"]
    command = [GODOT, "--path", str(ROOT / "godot"), "--fixed-fps", "30", *scene, "--"]
    run = subprocess.run([*command, *options, *shot], capture_output=True, text=True, timeout=180)
    if not png.exists():
        sys.exit(f"Godot wrote no {png.name}:\n{run.stdout[-2000:]}{run.stderr[-2000:]}")
    print(png)


def capture_web(out: Path) -> None:
    urls = [
        f"{name}=view={view}&t={hour}&day={day}&clouds=0"
        for name, (view, hour, day) in VIEWS.items()
    ]
    subprocess.run(["node", str(ROOT / "tools" / "web_frames.mjs"), str(out), *urls], check=True)


def capture_plain(out: Path) -> None:
    """The plain test world where it starts, its hub, and the same view in Cycles."""
    sys.path.insert(0, str(ROOT / "tests"))
    from plain_world import PLAIN

    from persian_light import cli

    cli.WORLDS = (PLAIN,)
    assets = out / "public" / "assets"
    cli.build_assets(assets)
    options = ["--assets", str(assets), "--clouds", "0", "--bare", "--mute"]
    _godot(out / "godot-plain.png", [], options)
    _godot(out / "godot-plain-aerial.png", [], [*options, "--view", "aerial"])
    _godot(out / "godot-plain-hub.png", ["res://hub.tscn"], options)
    frames = ["node", str(ROOT / "tools" / "web_frames.mjs"), str(out), "plain=clouds=0"]
    subprocess.run(frames, check=True, env={**os.environ, "PUBLIC": str(out / "public")})
    start = PLAIN.start
    world = assets / PLAIN.id
    command = ["blender", "-b", "-P", str(ROOT / "blender" / "reference_render.py"), "--"]
    command += ["--glb", str(world / f"spaces/{start.space}.glb")]
    command += ["--layout", str(world / f"layouts/{start.space}.json"), "--view", start.view]
    command += ["--hour", str(start.hour), "--day", str(start.day)]
    command += ["--samples", "64", "--out", str(out / "cycles-plain.png")]
    subprocess.run(command, check=True, stdout=subprocess.DEVNULL)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    cap = sub.add_parser("capture")
    cap.add_argument("out", type=Path)
    cap.add_argument("--only", choices=["godot", "web"])
    plain = sub.add_parser("plain")
    plain.add_argument("out", type=Path)
    com = sub.add_parser("compare")
    com.add_argument("first", type=Path)
    com.add_argument("second", type=Path)
    args = parser.parse_args()
    if args.command == "compare":
        problems = compare(args.first, args.second)
        print("\n".join(problems) or "every frame matches")
        return 1 if problems else 0
    out = args.out.resolve()
    if out.exists() and any(out.glob("*.png")):
        sys.exit(f"{out} already holds frames; choose a new folder")  # never mix two captures
    out.mkdir(parents=True, exist_ok=True)
    if args.command == "plain":
        capture_plain(out)
        return 0
    if args.only != "web":
        capture_godot(out)
    if args.only != "godot":
        capture_web(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
