"""The guides match the tree (pl-8xw.11)."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
PACKAGE = ROOT / "src" / "persian_light"


@pytest.mark.parametrize("package", ["core", "persia"])
def test_agents_lists_every_module(package):
    text = (ROOT / "AGENTS.md").read_text()
    section = re.search(rf"^  {package}/.*\n((?:    .*\n)+)", text, flags=re.M)[1]
    listed = re.findall(r"^    (\w+\.py)", section, flags=re.M)
    modules = {p.name for p in (PACKAGE / package).glob("*.py")} - {"__init__.py"}
    assert sorted(listed) == sorted(modules)


@pytest.mark.parametrize("page", ["README.md", "AGENTS.md", "CLAUDE.md", "docs/worlds/building.md"])
def test_links_lead_somewhere(page):
    path = ROOT / page
    for link in re.findall(r"\]\(([^)#]+)[^)]*\)", path.read_text()):
        if not link.startswith("http"):
            assert (path.parent / link).exists(), link
