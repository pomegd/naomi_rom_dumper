# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 pomegd (original contributions)
"""Fixed-cell Shinonome renderer for baked screens and the SH-4 ASCII atlas."""
from functools import lru_cache
from pathlib import Path
from PIL import Image

BDF = Path(__file__).resolve().parents[1] / "fonts/shinonome/shnm8x16r.bdf"


def read_ascii():
    glyphs = {}
    for block in BDF.read_bytes().split(b"STARTCHAR ")[1:]:
        code = int(block.split(b"ENCODING ")[1].splitlines()[0])
        if 32 <= code <= 126:
            assert b"BBX 8 16 0 -2" in block
            rows = bytes.fromhex(block.split(b"BITMAP")[1].split(b"ENDCHAR")[0].decode())
            assert len(rows) == 16
            glyphs[chr(code)] = Image.frombytes("1", (8, 16), rows)
    # JIS X 0201 uses yen and overline in the two differing ASCII slots.
    glyphs[chr(92)] = Image.frombytes("1", (8, 16), bytes([128 >> (i//2) for i in range(16)]))
    glyphs["~"] = Image.frombytes("1", (8, 16), bytes(6) + bytes([0x32,0x4c]) + bytes(8))
    assert len(glyphs) == 95
    return glyphs


ASCII = read_ascii()
SMALL = (8, 16)
LARGE = (12, 24)


@lru_cache(None)
def glyph(ch, size=SMALL):
    mask = ASCII.get(ch, ASCII["?"])
    if size == (7, 16):
        # The two nine-character labels have a blank eighth column.
        assert not mask.crop((7, 0, 8, 16)).getbbox()
        return mask.crop((0, 0, 7, 16))
    return mask.resize(size, Image.Resampling.NEAREST)


def text(draw, xy, message, font=SMALL, fill=1):
    x, y = xy
    for ch in message:
        draw.bitmap((x, y), glyph(ch, font), fill=fill)
        x += font[0]


COLORS = (0x1084, 0xffff, 0x6edb, 0xf800, 0x07e0, 31)
