"""Comparing reference frames from the renderers (tools/frames.py, pl-8xw.1)."""

import importlib.util
from pathlib import Path

import numpy as np
from PIL import Image

spec = importlib.util.spec_from_file_location(
    "frames", Path(__file__).parent.parent / "tools" / "frames.py"
)
frames = importlib.util.module_from_spec(spec)
spec.loader.exec_module(frames)


def save(folder, name, pixels):
    folder.mkdir(exist_ok=True)
    Image.fromarray(pixels.astype(np.uint8)).save(folder / name)


def grey(value=100):
    return np.full((64, 64, 3), value)


def test_identical_frames_pass(tmp_path):
    save(tmp_path / "a", "v.png", grey())
    save(tmp_path / "b", "v.png", grey())
    assert frames.compare(tmp_path / "a", tmp_path / "b") == []


def test_faint_noise_passes(tmp_path):
    noise = np.random.default_rng(1).integers(-1, 2, (64, 64, 3))
    save(tmp_path / "a", "v.png", grey())
    save(tmp_path / "b", "v.png", grey() + noise)
    assert frames.compare(tmp_path / "a", tmp_path / "b") == []


def test_one_shimmering_block_passes(tmp_path):
    """The web's water differs by up to 2.6 of 255 in a block between identical runs."""
    shimmer = grey()
    shimmer[8:16, 8:16] += 3
    save(tmp_path / "a", "v.png", grey())
    save(tmp_path / "b", "v.png", shimmer)
    assert frames.compare(tmp_path / "a", tmp_path / "b") == []


def test_a_small_patch_that_changed_is_caught(tmp_path):
    """A missing lamp is a tiny share of the frame: a whole-frame mean would hide it."""
    changed = grey()
    changed[8:16, 8:16] = 160
    save(tmp_path / "a", "v.png", grey())
    save(tmp_path / "b", "v.png", changed)
    assert [p.split(":")[0] for p in frames.compare(tmp_path / "a", tmp_path / "b")] == ["v.png"]


def test_a_slight_shift_of_the_whole_frame_is_caught(tmp_path):
    """A dark room's light can be wrong by a lot and move every pixel by one."""
    save(tmp_path / "a", "v.png", grey(7))
    save(tmp_path / "b", "v.png", grey(8))
    assert len(frames.compare(tmp_path / "a", tmp_path / "b")) == 1


def test_a_frame_missing_from_either_side_is_caught(tmp_path):
    save(tmp_path / "a", "one.png", grey())
    save(tmp_path / "b", "two.png", grey())
    assert frames.compare(tmp_path / "a", tmp_path / "b") == [
        "one.png: only in the first",
        "two.png: only in the second",
    ]


def test_two_empty_folders_do_not_pass(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    assert frames.compare(tmp_path / "a", tmp_path / "b") == ["no frames to compare"]
