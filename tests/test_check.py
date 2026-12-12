"""The one command that runs the gates (tools/check.py)."""

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent


@pytest.fixture
def check():
    spec = importlib.util.spec_from_file_location("check", ROOT / "tools" / "check.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_it_names_the_gates_it_leaves_out(check):
    left = [line.split(":")[0] for line in check.uncovered(check.STANDARD.read_text())]
    assert left == [f"G{n}" for n in range(4, 16)]


def test_one_failure_fails_it_and_the_rest_still_run(check, monkeypatch, capfd):
    def python(code):
        return [sys.executable, "-c", code]

    checks = [
        ((), "bad", python("raise SystemExit(3)"), ROOT),
        ((), "missing", ["no-such-program"], ROOT),
        ((), "good", python("print('ran')"), ROOT),
    ]
    monkeypatch.setattr(check, "CHECKS", checks)
    assert check.main() == 1
    out = capfd.readouterr().out
    assert "FAILED  bad" in out and "FAILED  missing" in out and "passed  good" in out
    assert "ran" in out
    monkeypatch.setattr(check, "CHECKS", checks[2:])
    assert check.main() == 0


def test_slow_marker_targets_built_manifest_tests_only():
    import subprocess

    def collect(*args: str) -> list[str]:
        run = subprocess.run(
            [sys.executable, "-m", "pytest", "--collect-only", "-q", *args],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        )
        return [line for line in run.stdout.splitlines() if "::" in line]

    slow = set(collect("-m", "slow", "tests/test_cli.py", "tests/test_lamps.py"))
    fast = set(collect("-m", "not slow", "tests/test_cli.py", "tests/test_lamps.py"))
    assert "tests/test_cli.py::test_build_assets_writes_manifest" in slow  # direct built_manifest
    assert "tests/test_lamps.py::test_godot_lights_them_after_dark" in slow  # via godot fixture
    assert "tests/test_cli.py::test_main_requires_a_command" in fast
    assert slow.isdisjoint(fast)
