# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 pomegd (original contributions)
"""Generate the direct-boot NAOMI ROM Dumper BIOS."""
from pathlib import Path
from apps.rom_dumper.__main__ import build as dumper
from loader import startup
from common.abi import LOAD, ROM
from common.font import text
from common.sh4 import Code

OUT = Path("build/rom_dumper")
ENTRY = 0x30000
APP = ENTRY + 256


def screen(draw, index):
    text(draw, (16,10), "NAOMI ROM DUMPER", (16,32), 1)
    text(draw, (528,22), "v0.9 @pomegd", fill=2)
    text(draw, (32,224), startup.MESSAGES[index], (16,32), 3 if index else 2)


def build():
    app = dumper()
    assert len(app) % 4 == 0 and APP + len(app) <= 524288
    prefix = startup.startup_image(ENTRY, screen)
    c = Code()
    c.write(0xa05f8044,0x00800005)
    c.load(1,ROM+APP)
    c.load(2,LOAD)
    c.load(3,len(app)//4)
    c.mark("copy")
    c.emit(0x6016,0x2202,0x7204,0x4310)
    c.branch(0x8b00,"copy")
    c.load(0,LOAD)
    c.emit(0x402b,9)
    raw = c.binary()
    assert len(raw) <= APP-ENTRY
    return (prefix[:ENTRY]+raw.ljust(APP-ENTRY,b"\xff")+app).ljust(2<<20,b"\xff")


if __name__ == "__main__":
    startup.write_image(build(), OUT)
