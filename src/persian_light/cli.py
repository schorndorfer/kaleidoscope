"""Command-line entry point: ``uv run persian-light <command>``."""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

from persian_light import __version__

DEFAULT_OUT = Path("web/public/assets")


def build_assets(out_dir: Path) -> Path:
    """Regenerate all assets into ``out_dir`` and return the manifest path.

    Milestone 1.1 stub: writes only the manifest. Generators are added in 1.2.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "generator": "persian-light",
        "version": __version__,
        "built_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "assets": [],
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
        print(f"wrote {path}")
    return 0
