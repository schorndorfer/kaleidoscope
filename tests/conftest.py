"""What several test files share."""

import pytest
from plain_world import PLAIN

from persian_light import cli


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Auto-mark every test that depends on ``built_manifest`` (directly or via a fixture)
    as ``slow``, so inner-loop runs can use ``pytest -m 'not slow'`` while ``tools/check.py``
    keeps running the full suite."""
    slow = pytest.mark.slow
    for item in items:
        if "built_manifest" in getattr(item, "fixturenames", ()):
            item.add_marker(slow)


@pytest.fixture(scope="session")
def built_manifest(tmp_path_factory):
    """The manifest of every real world, built once for all the tests that read it (over a minute).
    Don't change its files; a test of the build itself can use a small world of its own."""
    return cli.build_assets(tmp_path_factory.mktemp("built") / "assets")


@pytest.fixture(scope="session")
def plain_assets(tmp_path_factory):
    """The folder of the plain world's assets, built alone."""
    out = tmp_path_factory.mktemp("plain")
    with pytest.MonkeyPatch.context() as m:
        m.setattr(cli, "WORLDS", (PLAIN,))
        cli.build_assets(out)
    return out
