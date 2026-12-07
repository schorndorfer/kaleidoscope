"""Command-line entry point: ``uv run persian-light <command>``."""

from __future__ import annotations

import argparse
import json
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from persian_light import __version__
from persian_light.persia import build as persia

DEFAULT_OUT = Path("web/public/assets")

# Every world, in order: its id (also its asset folder) and the function that builds it.
WORLDS: dict[str, Callable[[Path], list[dict[str, Any]]]] = {
    "persia": persia.build_assets,
}


def build_assets(out_dir: Path) -> Path:
    """Regenerate every world's assets into ``out_dir/<world>/`` and write one manifest.

    Each manifest entry gets its ``world``, and its ``path`` becomes relative to
    ``out_dir`` (e.g. ``persia/glass/hall-8fold-shiraz.png``), as do the paths in a
    façade's ``recess`` and a window frame's ``mask``.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    assets = []
    for world, build in WORLDS.items():
        for entry in build(out_dir / world):
            entry = {**entry, "world": world, "path": f"{world}/{entry['path']}"}
            if "recess" in entry:  # a façade's second and third images (pl-psu.19)
                r = entry["recess"]
                entry["recess"] = {
                    **r,
                    "albedo": f"{world}/{r['albedo']}",
                    "mask": f"{world}/{r['mask']}",
                }
            if "mask" in entry:  # a window's glass area, beside its frame (pl-aul.3)
                entry["mask"] = f"{world}/{entry['mask']}"
            assets.append(entry)
    manifest = {
        "generator": "persian-light",
        "version": __version__,
        "built_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "worlds": list(WORLDS),
        "assets": assets,
    }
    path = out_dir / "manifest.json"
    path.write_text(json.dumps(manifest, indent=2) + "\n")
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="persian-light", description=__doc__)
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    build = sub.add_parser("build-assets", help="regenerate all assets for the renderers")
    build.add_argument(
        "--out", type=Path, default=DEFAULT_OUT, help=f"output folder (default: {DEFAULT_OUT})"
    )

    args = parser.parse_args(argv)
    if args.command == "build-assets":
        path = build_assets(args.out)
        count = len(json.loads(path.read_text())["assets"])
        print(f"wrote {count} assets and {path}")
    return 0
