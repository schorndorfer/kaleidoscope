"""Read the filled polygons (with their fill colour, in page coordinates) out of a PDF page's
content stream: enough of the PDF path operators for vector figures drawn with straight
lines (m, l, h, re, f, f*, B, q, Q, cm, colour operators). For reading the girih
subdivision rules from Lu & Steinhardt (2007), Fig. 3D-E, exactly rather than off pixels.

    uv run python -I prototypes/girih_subdivision/pdf_polygons.py <paper.pdf> <stream offset> <out.json>
"""

from __future__ import annotations

import json
import re
import sys
import zlib

import numpy as np

NUM = rb"-?(?:\d+\.?\d*|\.\d+)"
TOKEN = re.compile(rb"\[[^\]]*\]|\([^)]*\)|/[^\s/\[\]()<>]+|" + NUM + rb"|[A-Za-z'\"*]+")


def stream_at(data: bytes, offset: int) -> bytes:
    m = re.compile(rb"stream\r?\n").search(data, offset)
    end = data.find(b"endstream", m.end())
    return zlib.decompress(data[m.end() : end])


def polygons(content: bytes) -> list[dict]:
    stack: list[np.ndarray] = []
    ctm = np.eye(3)
    fill = None
    path: list[list[tuple[float, float]]] = []
    operands: list[bytes] = []
    out = []

    def pt(x: float, y: float) -> tuple[float, float]:
        v = np.array([x, y, 1.0]) @ ctm
        return float(v[0]), float(v[1])

    for tok in TOKEN.findall(content):
        if re.fullmatch(NUM, tok) or tok[:1] in (b"/", b"[", b"("):
            operands.append(tok)
            continue
        op = tok
        nums = [float(o) for o in operands if re.fullmatch(NUM, o)]
        if op == b"q":
            stack.append(ctm.copy())
        elif op == b"Q":
            ctm = stack.pop() if stack else np.eye(3)
        elif op == b"cm" and len(nums) >= 6:
            a, b, c, d, e, f = nums[-6:]
            ctm = np.array([[a, b, 0], [c, d, 0], [e, f, 1]]) @ ctm
        elif op in (b"rg", b"sc", b"scn") and len(nums) >= 3:
            fill = tuple(round(x, 3) for x in nums[-3:])
        elif op in (b"g",) and nums:
            fill = (nums[-1],) * 3
        elif op == b"m" and len(nums) >= 2:
            path.append([pt(*nums[-2:])])
        elif op == b"l" and len(nums) >= 2 and path:
            path[-1].append(pt(*nums[-2:]))
        elif op == b"re" and len(nums) >= 4:
            x, y, w, h = nums[-4:]
            path.append([pt(x, y), pt(x + w, y), pt(x + w, y + h), pt(x, y + h)])
        elif op in (b"f", b"F", b"f*", b"B", b"B*", b"b", b"b*"):
            for sub in path:
                if len(sub) >= 3:
                    out.append({"fill": fill, "points": sub})
            path = []
        elif op in (b"S", b"s", b"n", b"W", b"W*"):
            if op in (b"S", b"s", b"n"):
                path = []
        operands = []
    return out


def main() -> None:
    data = open(sys.argv[1], "rb").read()
    polys = polygons(stream_at(data, int(sys.argv[2])))
    with open(sys.argv[3], "w") as f:
        json.dump(polys, f)
    print(len(polys), "filled polygons")


if __name__ == "__main__":
    main()
