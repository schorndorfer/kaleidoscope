"""What several test files share."""

import pytest

from persian_light.cli import build_assets


@pytest.fixture(scope="session")
def built_manifest(tmp_path_factory):
    """The manifest of every real world, built once for all the tests that read it (over a minute).
    Don't change its files; a test of the build itself can use a small world of its own."""
    return build_assets(tmp_path_factory.mktemp("built") / "assets")
