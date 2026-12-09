"""The gates a machine can check, in one command, as GitHub runs them on every push (pl-8xw.9):

    uv run python tools/check.py

It runs them all even if one fails, and lists the gates of docs/worlds/standard.md that it
doesn't cover, which still need doing by hand.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STANDARD = ROOT / "docs" / "worlds" / "standard.md"

# (gates, what, command, folder). The tests build every world's assets once, which is G3.
CHECKS: list[tuple[tuple[str, ...], str, list[str], Path]] = [
    (("G2",), "lint", ["ruff", "check", "."], ROOT),
    (("G2",), "format", ["ruff", "format", "--check", "."], ROOT),
    ((), "the web viewer builds", ["npm", "run", "build"], ROOT / "web"),
    (("G1", "G3"), "tests, and every asset builds", ["pytest", "-q"], ROOT),
]


def uncovered(standard: str) -> list[str]:
    """The standard's gates that no check covers whole, a line each."""
    covered = {gate for gates, *_ in CHECKS for gate in gates}
    rows = re.findall(r"^\| (G\d+) \| (.+?) \|", standard, flags=re.M)
    return [f"{gate}: {text}" for gate, text in rows if gate not in covered]


def run(command: list[str], folder: Path) -> bool:
    if shutil.which(command[0]) is None:
        print(f"{command[0]} isn't installed")
        return False
    return subprocess.run(command, cwd=folder).returncode == 0


def main() -> int:
    results = []
    for _, what, command, folder in CHECKS:
        print(f"\n== {what}: {' '.join(command)}", flush=True)
        start = time.monotonic()
        results.append((run(command, folder), what, time.monotonic() - start))
    print("\nNot checked here (docs/worlds/standard.md):")
    print("\n".join(f"  {line}" for line in uncovered(STANDARD.read_text())))
    print()
    for ok, what, seconds in results:
        print(f"{'passed' if ok else 'FAILED'}  {what} ({seconds:.0f} s)")
    return 0 if all(ok for ok, *_ in results) else 1


if __name__ == "__main__":
    sys.exit(main())
