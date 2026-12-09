"""Command-line entry point: ``uv run persian-light <command>``."""

from __future__ import annotations

import argparse
import json
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from persian_light import __version__, baseline
from persian_light.core.build import with_bounds
from persian_light.core.sky import build_sky
from persian_light.core.world import SHARED, World
from persian_light.persia.world import PERSIA

DEFAULT_OUT = Path("web/public/assets")
DEFAULT_BASELINE = Path("tests/baseline/assets.json")

# Every world, in order: the first is the one the web viewer opens by default.
WORLDS: tuple[World, ...] = (PERSIA,)


def build_assets(out_dir: Path) -> Path:
    """Regenerate what every world shares into ``out_dir/shared/`` and each world's assets into
    ``out_dir/<world>/``, and write one manifest.

    Each manifest entry gets its ``world``, and its ``path`` becomes relative to
    ``out_dir`` (e.g. ``persia/glass/hall-8fold-shiraz.png``), as does any other value in it
    that names one of the world's files (a window's mask, say). Meshes get their bounds.
    """
    for i, world in enumerate(WORLDS):
        if world.id in [w.id for w in WORLDS[:i]]:
            raise ValueError(f"two worlds are called {world.id}")
    out_dir.mkdir(parents=True, exist_ok=True)
    assets = [
        {**entry, "world": SHARED, "path": f"{SHARED}/{entry['path']}"}
        for entry in build_sky(out_dir / SHARED)
    ]
    for world in WORLDS:
        folder = out_dir / world.id
        entries = world.build(folder)
        world.check_built(folder, entries)
        files = {p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()}
        for entry in with_bounds(folder, entries):
            assets.append({**_from_manifest(entry, files, world.id), "world": world.id})
    manifest = {
        "generator": "persian-light",
        "version": __version__,
        "built_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "worlds": [world.to_json() for world in WORLDS],
        "assets": assets,
    }
    path = out_dir / "manifest.json"
    path.write_text(json.dumps(manifest, indent=2) + "\n")
    return path


def _from_manifest(value: Any, files: set[str], folder: str) -> Any:
    """``value`` with every string in it that names one of ``files`` led by their folder."""
    if isinstance(value, dict):
        return {k: _from_manifest(v, files, folder) for k, v in value.items()}
    if isinstance(value, list):
        return [_from_manifest(v, files, folder) for v in value]
    return f"{folder}/{value}" if isinstance(value, str) and value in files else value


def check_baseline(file: Path, update: bool) -> int:
    """Build every asset afresh in a temporary folder and compare it with the baseline in
    ``file``, or record it there. (Not ``DEFAULT_OUT``: that also holds Blender's bakes.)"""
    if not update and not file.exists():
        print(f"no baseline at {file}; record one with --update")
        return 1
    with tempfile.TemporaryDirectory() as tmp:
        new = baseline.fingerprint(build_assets(Path(tmp)).parent)
    if update:
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps(new, indent=1) + "\n")
        print(f"recorded {len(new)} hashes in {file}")
        return 0
    changes = baseline.compare(json.loads(file.read_text()), new)
    print("\n".join(changes) if changes else f"all {len(new)} hashes match {file}")
    return 1 if changes else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="persian-light", description=__doc__)
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    build = sub.add_parser("build-assets", help="regenerate all assets for the renderers")
    build.add_argument(
        "--out", type=Path, default=DEFAULT_OUT, help=f"output folder (default: {DEFAULT_OUT})"
    )

    base = sub.add_parser("baseline", help="check that the build still makes the same assets")
    base.add_argument("--update", action="store_true", help="record this build as the baseline")
    base.add_argument(
        "--file", type=Path, default=DEFAULT_BASELINE, help=f"default: {DEFAULT_BASELINE}"
    )

    args = parser.parse_args(argv)
    if args.command == "baseline":
        return check_baseline(args.file, args.update)
    if args.command == "build-assets":
        path = build_assets(args.out)
        count = len(json.loads(path.read_text())["assets"])
        print(f"wrote {count} assets and {path}")
    return 0
