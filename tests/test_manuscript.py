"""The Book's manuscript pages (persia/manuscript.py, pl-eg7.1)."""

import numpy as np
import pytest

from persian_light.persia.manuscript import PageDesign, block, render_page, text_boxes


@pytest.fixture(scope="module")
def opening():
    return render_page(PageDesign("opening", "right", px_per_m=1500))


def test_page_size_and_boxes(opening):
    img, boxes = opening
    assert img.size == PageDesign(px_per_m=1500).size_px
    assert boxes[0].role == "title" and boxes[0].side == "centre"
    hemistichs = [b for b in boxes if b.role == "hemistich"]
    lines = {b.line for b in hemistichs}
    assert len(hemistichs) == 2 * len(lines)
    # The first hemistich is on the right (Persian reads right to left), the second on the left.
    for k in lines:
        right = next(b for b in hemistichs if b.line == k and b.side == "right")
        left = next(b for b in hemistichs if b.line == k and b.side == "left")
        assert left.box[2] < right.box[0]
        assert right.box[1] == left.box[1]


def test_boxes_lie_inside_the_block_and_dont_overlap():
    for design in (PageDesign("opening", "right"), PageDesign("text", "left")):
        u0, v0, u1, v1 = block(design)
        boxes = text_boxes(design)
        for b in boxes:
            x0, y0, x1, y1 = b.box
            assert u0 <= x0 < x1 <= u1 and v0 <= y0 < y1 <= v1
        rows = [b.box for b in boxes if b.role == "hemistich" and b.side == "right"]
        assert all(a[3] <= b[1] + 1e-9 for a, b in zip(rows, rows[1:], strict=False))


def test_an_opening_page_has_fewer_couplets_than_a_text_page():
    def count(kind):
        return len([b for b in text_boxes(PageDesign(kind)) if b.side == "right"])

    assert count("opening") < count("text") == PageDesign().lines


def test_facing_pages_mirror():
    """The outer margin is on each page's outside: a left page's block mirrors a right page's."""
    r = block(PageDesign(side="right"))
    lft = block(PageDesign(side="left"))
    assert r[0] == pytest.approx(1 - lft[2]) and r[2] == pytest.approx(1 - lft[0])
    assert r[0] < 1 - r[2]  # the inner margin (at the spine, on the right page's left) is narrower


def test_the_sarlowh_is_illuminated_and_symmetric(opening):
    img, _ = opening
    a = np.asarray(img).astype(float)
    u0, v0, u1, v1 = block(PageDesign("opening", "right"))
    h, w = a.shape[:2]
    # A window centred on the panel (rounding both ends separately would shift it a pixel).
    centre, half = (u0 + u1) / 2 * w, (u1 - u0) / 2 * w - 3
    head = a[
        int(v0 * h) : int((v0 + 0.25 * (v1 - v0)) * h), round(centre - half) : round(centre + half)
    ]
    # Gold and lapis dominate the headpiece, not paper.
    blue = (head[..., 2] > head[..., 0] + 40).mean()
    assert blue > 0.25
    # It mirrors left to right (to the pixel, give or take antialiasing).
    assert np.abs(head - head[:, ::-1]).mean() < 6


def test_text_areas_are_left_blank(opening):
    img, boxes = opening
    a = np.asarray(img).astype(float)
    h, w = a.shape[:2]
    b = next(x for x in boxes if x.role == "hemistich").box
    cell = a[int(b[1] * h) + 2 : int(b[3] * h) - 2, int(b[0] * w) + 2 : int(b[2] * w) - 2]
    assert cell.std(axis=(0, 1)).max() < 12  # paper only: no drawing where the text goes


def test_the_same_every_build():
    a, _ = render_page(PageDesign("text", "left", px_per_m=1000))
    b, _ = render_page(PageDesign("text", "left", px_per_m=1000))
    assert np.array_equal(np.asarray(a), np.asarray(b))
