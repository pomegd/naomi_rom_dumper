# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 pomegd (original contributions)
"""Build a flat SH-4 application for the SDRAM loader."""
import zlib
from pathlib import Path
from common.abi import LOAD, LIMIT
from . import cart, transfer as link, rom

OUT = Path('build/apps/rom_dumper')
BASE = LOAD - cart.ENTRY


def build():
    data = cart.cart_stage(link.ENTRY, rom.MODE, base=BASE, auto=True)
    assert len(data) <= link.ENTRY - cart.ENTRY
    data = data.ljust(link.ENTRY-cart.ENTRY, b'\xff')
    data += link.transfer_stage(rom.ENTRY, base=BASE, auto=True)
    assert len(data) <= rom.ENTRY - cart.ENTRY
    data = data.ljust(rom.ENTRY-cart.ENTRY, b'\xff') + rom.stage(
        base=BASE, pipeline=True, turbo=True, wide=True, maximum=True, auto=True)
    # Align to one Maple block so the file and both receivers report the same CRC.
    data += bytes(-len(data) % 256)
    data += bytes(248) + b'AUTO4-V1'
    assert len(data) <= LIMIT
    assert LOAD + len(data) <= rom.BUFFER
    return data


if __name__ == '__main__':
    data = build()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT/"rom_dumper_auto.bin").write_bytes(data)
    print(f'Load/entry {LOAD:08X}, {len(data)} bytes, CRC32 {zlib.crc32(data):08X}')
