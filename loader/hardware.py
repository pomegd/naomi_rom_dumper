# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 pomegd (original contributions)
# Modified by pomegd on 2026-12-30. NaomiDIAG references and changes: licenses/NaomiDIAG.txt
"""NAOMI 1 reset and hardware initialization."""
import struct

BSC = 0xff800000

# Holly samples the initial sequential fetches. Set 0x005f74e4 with r1 before
# the first non-instruction read. r2 and r3 are cleared; branch skips the
# checksum word. Protocol reference: Guimli/NaomiDIAG src/crt0.S.
RESET = struct.pack('<12H',0xe05f,0x4018,0xcb74,0x4018,0xcbe4,0xe115,
                    0x2012,0xe200,0xa002,0xe300,0x3f11,0x0009)


def boot_sum(data):
    acc = carry = 0
    for byte in data:
        bits = sum((byte >> bit & 1) << (2*bit) for bit in range(8))
        acc += bits ^ carry
        if acc >= 65536:
            acc -= 65536
            carry ^= 0x1104
    return acc


def video_init(code, write, border=0x0000ff):
    # Set G1 ROM read timing before fetching any literal (SH-4 P2).
    # Build A05F7480 in r0, copy to r1, store 0x700.
    code.extend([0xe0a0, 0x4018, 0xcb5f, 0x4018, 0xcb74, 0x4018,
                 0xcb80, 0x6103, 0xe007, 0x4018, 0x2102, 0x0009])
    # No SDRAM access. PVR offsets checked against Guimli/NaomiDIAG src/pvr.c.
    for offset, value in [
        (0x08, 0), (0xa4, 0x1f), (0xa8, 0x15d1c951), (0xa0, 0x20),
        (0x44, 0x00800000), (0xe8, 0x00160008),  # FB off, blank
        (0xd8, 524 << 16 | 857), (0xd4, 0x007e0345),
        (0xdc, 40 << 16 | 520), (0xe0, 0x03f1933f),
        (0xd0, 0x100), (0xc8, 0x03450000), (0xcc, 0x00150208),
        (0xec, 168), (0xf0, 0x00280028),
        (0x40, border), (0xe8, 0x00160000),
    ]:
        write(0xa05f8000 + offset, value)

def bus_init(write):
    for off, value in [(0, 0xa3020008), (4, 0), (8, 0x01110111),
                       (12, 0x018060d8), (16, 0x07777777)]:
        write(0xff800000 + off, value, short=off == 4)


def init_sdram(c):
    # BCR/WCR already set by the video path. NAOMI 1 32 MiB values
    # from epr-21576h, cross-checked with NaomiDIAG src/sdram.c and hw.h.
    def timing():
        for off, key in ((0x1c, 0xa510), (0x24, 0xa55e), (0x20, 0xa500)):
            c.write(BSC+off, key, 2)

    timing()
    for index, mode in enumerate((0x80121210, 0xc0121210)):
        c.write(BSC+0x14, mode)
        c.write(0xff940190, 0, 1)
        if index:
            timing()
        c.write(BSC+0x14, mode | 4)
        c.write(BSC+0x28, 0xa400, 2)
        c.load(3, 1000000)
        c.load(4, 0x3ff)
        c.emit(0xe508)
        c.mark(('poll', index))
        c.emit(0x6011, 0x2049, 0x3056)  # mov.w @r1,r0; and r4,r0; cmp/hi r5,r0
        c.branch(0x8900, ('ready', index))
        c.emit(0x4310)
        c.branch(0x8b00, ('poll', index))
        c.branch(0xa000, 'fail')
        c.mark(('ready', index))
