# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 pomegd (original contributions)
"""Cartridge PIO, header checks and Dumper UI."""
from itertools import groupby
import struct
from PIL import Image, ImageDraw
from common.font import text, glyph, COLORS
from common.abi import FB, ROM
from common.sh4 import Code

ENTRY = 0x54000
ATLAS = ENTRY + 4096
PANEL = ATLAS + 95 * 1024
HEADER = 0xac001100
SIZE = 0x500
FIELDS = ('Publisher','Japan','USA','Export','Korea','Australia','Slot 6','Slot 7','Slot 8')
MESSAGES = ('Reading cartridge...', 'G1 not ready', 'G1 check failed',
            'No valid NAOMI header', 'Read mismatch', '2 reads match / RAW',
            '2 reads match / M4 view', '2 reads match / +8 MiB')

# Nine rows replace the publisher / region grid for a confirmed RAW M4.
M4_NOTICE = ("", "", "M4 cartridge detected", "", "Header text unavailable",
             "", "Start the dump to automatically", "identify the game.", "")


def heading(draw):
    text(draw,(16,10),'NAOMI ROM DUMPER',(16,32),1)
    text(draw,(528,22),"v0.9 @pomegd",fill=2)
    draw.line((16,54,623,54),2,2)


def background():
    image = Image.new('P',(640,480))
    draw = ImageDraw.Draw(image)
    heading(draw)
    for i,name in enumerate(FIELDS):
        text(draw,(16,78+38*i),name,fill=2)
    draw.line((16,417,623,417),2,2)
    pixels=image.tobytes()
    words=(COLORS[x] | COLORS[y]<<16 for x,y in zip(pixels[::2],pixels[1::2]))
    return b''.join(struct.pack('<II',len(list(g)),v) for v,g in groupby(words))


def atlas():
    return b''.join(struct.pack('<512H',*(COLORS[int(bool(pixel))]
                        for pixel in glyph(chr(ch),(16,32)).convert('L').tobytes()))
                    for ch in range(32,127))


def cart_stage(transfer=None, mode_address=None, *, base=ROM, auto=False):
    c=Code()
    def message(index):
        c.load(7,base+ENTRY+2048+32*index)
        c.load(8,FB+2*(432*640+16))
        c.branch(0xb000,'field')

    if transfer is not None:
        c.emit(0x6fc3)  # keep MIE port token in unused r15
    c.load(1,base+PANEL)
    c.load(2,FB)
    c.load(7,640*480//2)
    c.emit(0x6316,0x6416,0x2242,0x7204,0x4710,0x8903,
           0x4310,0x8bf9,0xaff6,9)
    message(0)
    c.load(1,0xa05f74ec)
    c.load(3,200000)
    c.mark('wait')
    c.emit(0x6012,0x8803)
    c.branch(0x8900,'open')
    c.emit(0x8802)
    c.branch(0x8900,'rejected')
    c.emit(0x4310)
    c.branch(0x8b00,'wait')
    message(1)
    c.branch(0xa000,'stop')
    c.mark('rejected')
    message(2)
    c.branch(0xa000,'stop')
    c.mark('open')
    # Only set board cycles. Preserve the IC27 timing and avoid G1 DMA.
    c.write(0xa05f74a0,0x1006)
    c.write(0xa05f74a4,0x1006)
    c.load(12,0xa000)
    if auto:
        c.emit(0xed00)  # r13 = 0 until the M4 ID is confirmed
    c.mark('attempt')
    c.branch(0xb000,'seek')
    c.mark('collect')
    c.emit(0x6031,0x2401,0x7402,0x4510)
    c.branch(0x8b00,'collect')
    c.load(4,HEADER)
    c.load(5,int.from_bytes(b'NAOM','little'))
    c.emit(0x6046,0x3050)
    c.branch(0x8b00,'fallback')
    c.emit(0x6040,0x8849)
    c.branch(0x8900,'repeat')
    c.mark('fallback')
    c.load(0,0xa000)
    c.emit(0x30c0)
    c.branch(0x8b00,'invalid')
    # Same M4 view selection as bios_display.py. Otherwise try the
    # alternate program socket found on some Namco ROM boards.
    c.load(1,0xa05f7034)
    c.emit(0x6011,0x600d,0x4019,0x8855)
    c.branch(0x8b00,'alt')
    if auto:
        # Preserve RAW bytes. Only show detection after the repeat read matches.
        c.emit(0xed01)
        c.branch(0xa000,'repeat')
    c.load(12,0xc000)
    c.branch(0xa000,'attempt')
    c.mark('alt')
    c.load(12,0xa080)
    c.branch(0xa000,'attempt')
    c.mark('invalid')
    message(3)
    c.branch(0xa000,'stop')

    c.mark('repeat')
    c.branch(0xb000,'seek')
    c.mark('compare')
    c.emit(0x6031,0x6645,0x3060)  # both 16-bit reads are sign extended
    c.branch(0x8b00,'mismatch')
    c.emit(0x4510)
    c.branch(0x8b00,'compare')
    if auto:
        c.emit(0x2dd8)  # tst r13,r13
        c.branch(0x8900,'draw_titles')
        c.load(7,base+ENTRY+2048+32*len(MESSAGES))
        c.load(10,FB+2*(70*640+16))
        c.branch(0xa000,'draw_rows')
        c.mark('draw_titles')
    c.load(7,HEADER+0x10)
    c.load(10,FB+2*(70*640+112))
    c.mark('draw_rows')
    c.load(11,38*1280)
    c.emit(0xed09)
    c.mark('rows')
    c.emit(0x68a3)
    c.branch(0xb000,'field')
    c.emit(0x3abc,0x4d10)
    c.branch(0x8b00,'rows')
    success = 'send' if transfer is not None else 'stop'
    for mode,index in ((0xa000,5),(0xc000,6)):
        c.load(0,mode)
        c.emit(0x30c0)
        c.branch(0x8b00,('next',index))
        message(index)
        c.branch(0xa000,success)
        c.mark(('next',index))
    message(7)
    if transfer is not None:
        c.mark('send')
        if mode_address is not None:
            c.load(1,mode_address)
            c.emit(0x21c2)
        c.load(3,1200000)
        c.emit(0x4310,0x8bfd)
        c.load(0, base+transfer)
        c.emit(0x402b,9)
    else:
        c.branch(0xa000,'stop')
    c.mark('mismatch')
    message(4)
    c.mark('stop')
    c.branch(0xa000,'stop')

    c.mark('seek')
    c.load(1,0xa05f7000)
    c.load(2,0xa05f7004)
    c.load(3,0xa05f7008)
    c.load(4,HEADER)
    c.load(5,SIZE//2)
    c.emit(0x21c1,0xe000,0x2201,0x000b,9)

    # r7 advances exactly 32 bytes even for NUL-terminated fields.
    # r8 is the first destination pixel. 16x32 RGB565, 1024 bytes/glyph.
    c.mark('field')
    c.emit(0xe920,0xee00)
    c.mark('character')
    c.emit(0x6074,0x2ee8)
    c.branch(0x8b00,'blank')
    c.emit(0x2008)
    c.branch(0x8b00,'printable')
    c.emit(0xee01)
    c.mark('blank')
    c.emit(0xe020)
    c.mark('printable')
    c.emit(0x70e0,0xe15e,0x3016)
    c.branch(0x8b00,'index')
    c.emit(0xe01f)
    c.mark('index')
    c.emit(0x4018,0x4008)
    c.load(1,base+ATLAS)
    c.emit(0x310c,0x6283,0xe420)
    c.load(5,1280-32)
    c.mark('row')
    c.emit(0xe308,0x6016,0x2202,0x7204,0x4310,0x8bfa,0x325c,0x4410)
    c.branch(0x8b00,'row')
    c.emit(0x7820,0x4910)
    c.branch(0x8b00,'character')
    c.emit(0x000b,9)
    raw=c.binary()
    assert len(raw)<=2048
    strings=MESSAGES+M4_NOTICE if auto else MESSAGES
    assert all(len(s)<=32 for s in strings)
    raw=raw.ljust(2048,b'\xff')+b''.join(s.encode('ascii').ljust(32) for s in strings)
    if transfer is not None:
        # Last word before the font is a pointer to the shared status renderer.
        raw=raw.ljust(4092,b'\xff')+struct.pack('<I',base+ENTRY+2*c.labels['field'])
    return raw.ljust(4096,b'\xff')+atlas()+background()
