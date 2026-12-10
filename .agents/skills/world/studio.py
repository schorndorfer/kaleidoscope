"""May /world run here, and which stage is next? Run from the checkout: studio.py <world>

A new world is made only in kaleidoscope-studio, which is private and can't push to the public
repository, on its own branch (docs/worlds/process.md, "Two repositories"). Exits 1 with the
reason if this isn't the place.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

PROCESS = 'See "Two repositories" in docs/worlds/process.md.'


def git(*arguments: str) -> str:
    return subprocess.run(["git", *arguments], capture_output=True, text=True).stdout.strip()


def repository(url: str) -> str:
    return url.rstrip("/").removesuffix(".git").rsplit("/", 1)[-1]


def refusal(world: str) -> str | None:
    if repository(git("remote", "get-url", "--push", "origin")) != "kaleidoscope-studio":
        return f"New worlds are made only in kaleidoscope-studio, and this isn't it. {PROCESS}"
    for remote in git("remote").split():
        if repository(git("remote", "get-url", "--push", remote)) == "kaleidoscope":
            return f"This checkout can push to the public repository ({remote}). {PROCESS}"
    if not re.fullmatch(r"[a-z0-9-]+", world) or not brief(world).is_file():
        return f'No brief for "{world}" in docs/worlds/briefs/. Write one from brief-template.md.'
    branch = git("symbolic-ref", "--short", "HEAD")
    if branch != f"world/{world}":
        return f"This is the branch {branch or '(none)'}; the world's is world/{world}."
    return None


def brief(world: str) -> Path:
    return Path("docs/worlds/briefs") / f"{world}.md"


def next_stage(world: str) -> int:
    """After the last one the world's log says is done."""
    log = Path("docs/worlds") / world / "log.md"
    done = re.findall(r"^- \S+ stage (\d) done", log.read_text() if log.is_file() else "", re.M)
    return max(map(int, done), default=0) + 1


def main() -> int:
    world = sys.argv[1] if len(sys.argv) > 1 else ""
    if reason := refusal(world):
        print(f"/world stops here. {reason}", file=sys.stderr)
        return 1
    stage = next_stage(world)
    print(f"The brief: {brief(world)}")
    print(f"Next: stage {stage}" if stage <= 7 else "Every stage is done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
