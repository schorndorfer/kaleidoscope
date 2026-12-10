"""/world works only in the studio, on the world's own branch (pl-gh3)."""

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
GUARD = ROOT / ".agents" / "skills" / "world" / "studio.py"
PUBLIC = "https://github.com/schorndorfer/kaleidoscope.git"
STUDIO = "https://github.com/schorndorfer/kaleidoscope-studio.git"


@pytest.fixture
def checkout(tmp_path):
    """A checkout like the studio's, with a brief for a world called moon."""

    def git(*arguments):
        subprocess.run(["git", "-C", tmp_path, *arguments], check=True, capture_output=True)

    git("init", "-b", "world/moon")
    git("remote", "add", "origin", STUDIO)
    git("remote", "add", "public", PUBLIC)
    git("remote", "set-url", "--push", "public", "DISABLED-release-from-the-public-checkout")
    briefs = tmp_path / "docs" / "worlds" / "briefs"
    briefs.mkdir(parents=True)
    (briefs / "moon.md").write_text("# Moon\n")
    return tmp_path, git


def guard(folder, world="moon"):
    run = subprocess.run([sys.executable, GUARD, world], cwd=folder, capture_output=True, text=True)
    return run.returncode, run.stdout + run.stderr


def test_it_starts_in_the_studio(checkout):
    code, said = guard(checkout[0])
    assert code == 0, said
    assert "Next: stage 1" in said


def test_it_goes_on_from_the_log(checkout):
    log = checkout[0] / "docs" / "worlds" / "moon" / "log.md"
    log.parent.mkdir()
    log.write_text("- 2026-12-10 stage 1 done\n- 2026-12-11 stage 2 done\n")
    assert "Next: stage 3" in guard(checkout[0])[1]


def test_it_refuses_the_public_checkout(checkout):
    folder, git = checkout
    git("remote", "set-url", "origin", PUBLIC)
    code, said = guard(folder)
    assert code != 0
    assert "kaleidoscope-studio" in said


def test_it_refuses_a_studio_that_can_push_to_public(checkout):
    folder, git = checkout
    git("remote", "set-url", "--push", "public", PUBLIC)
    code, said = guard(folder)
    assert code != 0
    assert "push" in said


def test_it_refuses_another_branch(checkout):
    folder, git = checkout
    git("symbolic-ref", "HEAD", "refs/heads/main")
    code, said = guard(folder)
    assert code != 0
    assert "world/moon" in said


@pytest.mark.parametrize("world", ["sun", "../moon", ""])
def test_it_refuses_a_world_with_no_brief(checkout, world):
    code, said = guard(checkout[0], world)
    assert code != 0
    assert "brief" in said


def test_both_tools_find_the_skill():
    assert (ROOT / ".claude" / "skills" / "world" / "SKILL.md").samefile(GUARD.parent / "SKILL.md")
