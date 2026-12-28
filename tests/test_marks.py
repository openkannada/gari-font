# SPDX-FileCopyrightText: 2026 The Open Kannada Authors
# SPDX-License-Identifier: MIT OR Apache-2.0
"""The nukta and the candrabindu with every consonant, vowel sign and common subscript."""

import pathops
import pytest
import uharfbuzz as hb
from fontTools.pens.areaPen import AreaPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

from kannada import CONSONANTS, FONT, VIRAMA, Shaper

NUKTA, CANDRABINDU = "಼", "ಁ"
SIGNS = ["", *map(chr, [0x0CBE, 0x0CBF, 0x0CC0, 0x0CC1, 0x0CC2, 0x0CC3, 0x0CC6, 0x0CC7])]
SIGNS += list(map(chr, [0x0CC8, 0x0CCA, 0x0CCB, 0x0CCC]))
SUBSCRIPTS = [VIRAMA + c for c in "ರಲವಯ"]
ASCENT = 2160
TOUCH = 50  # square units of shared ink that count as a collision


@pytest.fixture(scope="module")
def font() -> TTFont:
    return TTFont(FONT)


@pytest.fixture(scope="module")
def shaper() -> Shaper:
    return Shaper(FONT.read_bytes())


def inked(font: TTFont, shaper: Shaper, text: str) -> list[tuple[str, pathops.Path]]:
    """Each output glyph's outline where HarfBuzz places it."""
    glyphs, order = font.getGlyphSet(), font.getGlyphOrder()
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(shaper.font, buf)
    out, x = [], 0
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions, strict=True):
        name, path = order[info.codepoint], pathops.Path()
        move = (1, 0, 0, 1, x + pos.x_offset, pos.y_offset)
        glyphs[name].draw(TransformPen(path.getPen(), move))
        out.append((name, path))
        x += pos.x_advance
    return out


def area(path: pathops.Path) -> float:
    pen = AreaPen()
    path.draw(pen)
    return abs(pen.value)


def collisions(font: TTFont, shaper: Shaper, text: str, mark: str) -> list[str]:
    name = font.getBestCmap()[ord(mark)]
    shaped = inked(font, shaper, text)
    out = []
    for i, (glyph, path) in enumerate(shaped):
        if glyph != name:
            continue
        if path.bounds[3] > ASCENT:
            out.append(f"{text}: above the ascent")
        for j, (other, ink) in enumerate(shaped):
            if j != i and area(pathops.op(path, ink, pathops.PathOp.INTERSECTION)) > TOUCH:
                out.append(f"{text}: {other}")
    return out


@pytest.mark.parametrize("consonant", CONSONANTS)
def test_nukta_clears_the_consonant_its_signs_and_subscripts(font, shaper, consonant):
    texts = [consonant + NUKTA + s for s in SIGNS + SUBSCRIPTS]
    assert [c for t in texts for c in collisions(font, shaper, t, NUKTA)] == []


@pytest.mark.parametrize("consonant", CONSONANTS)
def test_candrabindu_clears_the_consonant_and_its_signs(font, shaper, consonant):
    texts = [consonant + s + CANDRABINDU for s in SIGNS]
    assert [c for t in texts for c in collisions(font, shaper, t, CANDRABINDU)] == []


@pytest.mark.parametrize("consonant", CONSONANTS)
def test_vowel_signs_and_subscripts_form_through_the_nukta(font, shaper, consonant):
    nukta = font.getBestCmap()[ord(NUKTA)]
    order = font.getGlyphOrder()
    differ = []
    # A ra with a nukta is not a reph, so it keeps its own shape before a subscript.
    for sign in SIGNS + (SUBSCRIPTS if consonant != "\u0cb0" else []):
        with_nukta = [order[g] for g in shaper.glyphs(consonant + NUKTA + sign)]
        without = [order[g] for g in shaper.glyphs(consonant + sign)]
        if [g for g in with_nukta if g != nukta] != without:
            differ.append(sign)
    assert differ == []


@pytest.mark.parametrize("sign", [s for s in SIGNS if s])
def test_candrabindu_follows_the_consonant_glyph(font, shaper, sign):
    order = font.getGlyphOrder()
    names = [order[g] for g in shaper.glyphs("ಕ" + sign + CANDRABINDU)]
    assert names.index(font.getBestCmap()[ord(CANDRABINDU)]) == 1


CLEAR = 60  # ink-free space kept around a moved mark or sign


def grown(path: pathops.Path, by: float) -> pathops.Path:
    out = pathops.Path(path)
    out.stroke(2 * by, pathops.LineCap.ROUND_CAP, pathops.LineJoin.ROUND_JOIN, 4)
    out.convertConicsToQuads()
    return pathops.op(out, path, pathops.PathOp.UNION)


@pytest.mark.parametrize("consonant", CONSONANTS)
def test_subscript_drops_only_as_far_as_the_nukta_needs(font, shaper, consonant):
    nukta = font.getBestCmap()[ord(NUKTA)]
    too_far = []
    for sub in SUBSCRIPTS:
        shaped = inked(font, shaper, consonant + NUKTA + sub)
        dropped = {n: p for n, p in shaped}
        plain = dict(inked(font, shaper, consonant + sub))
        name = shaped[-1][0]
        if nukta not in dropped or name not in plain or name == nukta:
            continue
        moved = plain[name].bounds[1] - dropped[name].bounds[1]
        if moved <= 0:
            continue
        gap = dropped[nukta].bounds[1] - dropped[name].bounds[3]
        # Dropped any less, the subscript would come within the gap of the nukta.
        if (
            area(
                pathops.op(
                    grown(dropped[nukta], 70 + 20), shaped[-1][1], pathops.PathOp.INTERSECTION
                )
            )
            < TOUCH
            and gap > 70 + 20
        ):
            too_far.append(f"{consonant + NUKTA + sub}: {moved}")
    assert too_far == []


TAILED = "ಘಛಝಢಥಧಫಭ"
TAIL_GAP = 60


def tail_of(path: pathops.Path) -> tuple[float, float]:
    """The left and right edges of the ink that hangs under a consonant."""
    low = [x for _, points in path.segments for x, y in points if y < -150]
    return min(low), max(low)


@pytest.mark.parametrize("consonant", TAILED)
def test_nukta_has_a_dot_on_each_side_of_a_tail(font, shaper, consonant):
    nukta = font.getBestCmap()[ord(NUKTA)]
    plain = tail_of(inked(font, shaper, consonant)[0][1])
    wrong = []
    for sign in SIGNS + SUBSCRIPTS:
        text = consonant + NUKTA + sign
        shaped = inked(font, shaper, text)
        left, right = tail_of(shaped[0][1])
        if right - left > 2 * (plain[1] - plain[0]):  # ಫೊ is 1 glyph, with the sign's hook too
            left, right = plain
        path = next(p for n, p in shaped if n == nukta)
        first, second = sorted(c.bounds for c in path.contours)
        if first[2] > left or second[0] < right:
            wrong.append(f"{text}: not around the tail")
        if abs(first[0] + second[2] - left - right) > 40:
            wrong.append(f"{text}: off center")
        halo = grown(path, TAIL_GAP)
        for name, ink in shaped:
            if name != nukta and area(pathops.op(halo, ink, pathops.PathOp.INTERSECTION)) > TOUCH:
                wrong.append(f"{text}: {name} within {TAIL_GAP}")
    assert wrong == []


STACKED = [("ೱ", "ಕ"), ("ೱ", "ಖ"), ("ೲ", "ಪ"), ("ೲ", "ಫ")]


@pytest.mark.parametrize(("stacker", "consonant"), STACKED)
def test_signs_after_a_stacker_keep_clear_of_it(font, shaper, stacker, consonant):
    crowded = []
    for sign in SIGNS:
        shaped = inked(font, shaper, stacker + consonant + sign)
        halo = grown(shaped[0][1], CLEAR)
        for name, path in shaped[1:]:
            if area(pathops.op(halo, path, pathops.PathOp.INTERSECTION)) > TOUCH:
                crowded.append(f"{stacker + consonant + sign}: {name}")
    assert crowded == []
