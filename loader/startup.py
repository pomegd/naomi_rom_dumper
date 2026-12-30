# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 pomegd (original contributions)
# Modified by pomegd on 2026-12-30. NaomiDIAG references and changes: licenses/NaomiDIAG.txt
"""Reset, startup pages and BIOS image writer."""
import struct
from itertools import groupby
from PIL import Image, ImageDraw
from common.abi import ROM, FB
from common.sh4 import Code
from common.font import COLORS
from .hardware import RESET, init_sdram, video_init, bus_init
from .maple import ENTRY as MAPLE_ENTRY, stage

MESSAGES = ('Starting ROM Dumper', 'SDRAM init failed', 'Maple DMA timeout',
            'MIE not detected', 'Z80 upload failed', 'Input link failed')


def jump(c, offset):
    c.load(0, ROM+offset)
    c.emit(0x402b, 9)


def reset(ready, fail):
    c = Code()
    def write(addr, value, short=False):
        c.write(addr, value, 2 if short else 4)
    video_init(c.words, write, border=0)
    bus_init(write)
    for off, value in [(0x48,9), (0x110,0x93f39), (0x118,0x8040),
                       (0x50,0x300000), (0x54,0x300000), (0x5c,(1<<20)|(479<<10)|319)]:
        c.write(0xa05f8000+off, value)
    init_sdram(c)
    # One word at each working area, before DMA or cartridge access.
    for addr, value in [(0xac004000,0x55aa55aa), (0xac100000,0xaa55aa55)]:
        c.write(addr, value)
        c.emit(0x6212,0x3200)
        c.branch(0x8b00,'fail')
    jump(c, ready)
    c.mark('fail')
    jump(c, fail)
    return RESET+c.binary()


def page(offset, index, screen):
    img = Image.new('P',(640,480))
    draw = ImageDraw.Draw(img)
    screen(draw, index)
    pixels = img.tobytes()
    words = [COLORS[x] | COLORS[y]<<16 for x,y in zip(pixels[::2],pixels[1::2])]
    data = b''.join(struct.pack('<II',len(list(g)),v) for v,g in groupby(words))
    c = Code()
    c.write(0xa05f8044,0x00800000)
    c.load(1,ROM+offset+256)
    c.load(2,FB)
    c.load(7,len(words))
    c.emit(0x6316,0x6416,0x2242,0x7204,0x4710,0x8903,0x4310,0x8bf9,0xaff6,9)
    c.load(2,FB)
    c.load(3,len(words))
    c.emit(0xe600,0x6026,0x360c,0x4310,0x8bfb)
    c.load(0,sum(words)&0xffffffff)
    c.emit(0x3060)
    c.branch(0x8900,'ok')
    c.write(0xa05f8040,0xff0000)
    c.emit(0xaffe,9)
    c.mark('ok')
    if index:
        c.write(0xa05f8044,0x00800005)
        c.emit(0xaffe,9)
    else:
        jump(c, MAPLE_ENTRY)
    raw = c.binary()
    assert len(raw)<=256
    return raw.ljust(256,b'\xff')+data


def pages(screen):
    data = bytearray()
    offsets = []
    for i in range(len(MESSAGES)):
        offsets.append(4096+len(data))
        data.extend(page(offsets[-1],i,screen))
    assert 4096+len(data)<=MAPLE_ENTRY
    return offsets, data


def startup_image(entry, screen):
    (ready, fail, *errors), data = pages(screen)
    raw = reset(ready,fail)
    assert len(raw)<=4096
    prefix = raw.ljust(4096,b'\xff')+data
    prefix = prefix.ljust(MAPLE_ENTRY,b'\xff')+stage(entry,errors=errors)
    assert len(prefix)<=entry
    return prefix.ljust(2097152,b'\xff')


def write_image(d, out):
    out.mkdir(parents=True,exist_ok=True)
    (out/'naomi1-rom.bin').write_bytes(d)
    for i in range(4):
        (out/f'bank{i}.bin').write_bytes(d[i*524288:(i+1)*524288])
    print(f'Bank 0 sum: {sum(d[:524288]):08X}')
