# SPDX-FileCopyrightText: 2026 The Open Kannada Authors
# SPDX-License-Identifier: MIT OR Apache-2.0
"""The siddham's 2 turns stay apart from 16 px up, at any horizontal pixel phase.

FreeType renders without hinting; a pixel at half coverage or more is ink. From the middle of
the spiral, white pixels must lead out, and the way out must go round: a short one would mean
the stroke itself had broken.
"""

import json
import math
from collections import deque
from pathlib import Path

import freetype
import pytest
from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont

from kannada import FONT

SIDDHAM = 0x0C84
SIGNS = Path(__file__).parent.parent / "sources" / "signs.json"


def middle(font: TTFont) -> tuple[float, float]:
    """The middle of the channel at the spiral's inner end: between that end and the turn
    outside it."""
    data = json.loads(SIGNS.read_text())
    segments = data["glyphs"]["uni0C84"]["strokes"][0]["segments"]
    ends = [s[3] for s in segments]
    inner, outer = ends[-1], ends[-1 - len(segments) // 2]
    glyphs = font.getGlyphSet()
    pen = BoundsPen(glyphs)
    glyphs[font.getBestCmap()[SIDDHAM]].draw(pen)
    left = min(p[0] for s in segments for p in (s[0], s[3])) - data["stem"] / 2
    return (inner[0] + outer[0]) / 2 + pen.bounds[0] - left, (inner[1] + outer[1]) / 2


def way_out(face: freetype.Face, start: tuple[float, float], px: int, phase: float) -> int:
    """White pixels from the start to outside the glyph, or 0 if there is no way."""
    face.set_pixel_sizes(0, px)
    face.set_transform(freetype.Matrix(0x10000, 0, 0, 0x10000), freetype.Vector(int(phase * 64), 0))
    face.load_char(chr(SIDDHAM), freetype.FT_LOAD_NO_HINTING | freetype.FT_LOAD_RENDER)
    glyph, bm = face.glyph, face.glyph.bitmap
    scale = px / face.units_per_EM
    white = {
        (r, c)
        for r in range(-1, bm.rows + 1)
        for c in range(-1, bm.width + 1)
        if not (0 <= r < bm.rows and 0 <= c < bm.width) or bm.buffer[r * bm.pitch + c] < 128
    }
    here = (
        glyph.bitmap_top - 1 - math.floor(start[1] * scale),
        math.floor(start[0] * scale + phase) - glyph.bitmap_left,
    )
    if here not in white:
        return 0
    queue, seen = deque([(here, 0)]), {here}
    while queue:
        (r, c), steps = queue.popleft()
        if r in (-1, bm.rows) or c in (-1, bm.width):
            return steps
        for near in ((r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)):
            if near in white and near not in seen:
                seen.add(near)
                queue.append((near, steps + 1))
    return 0


@pytest.mark.parametrize("px", [16, 17, 18, 20, 24, 32])
def test_siddham_turns_stay_apart(px):
    start = middle(TTFont(FONT))
    face = freetype.Face(str(FONT))
    once_round = 2 * math.pi * 400 * px / face.units_per_EM
    ways = [way_out(face, start, px, k / 32) for k in range(32)]
    assert min(ways) >= once_round, ways
