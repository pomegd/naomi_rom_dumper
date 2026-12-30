# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 pomegd (original contributions)
"""Header transfer and Maple bridge session control."""
import struct
from common.sh4 import Code
from common.abi import ROM, FB, MAPLE, DESC, RX, mie_token
from .cart import ATLAS, HEADER, SIZE

ENTRY = 0x75000
# Each E1 descriptor is 276 bytes. An RX buffer at DESC+256 overlaps it!
RESULT = DESC + 0x700
PORTS = ROM + ENTRY + 0x800
STRINGS = ROM + ENTRY + 0x900
DONE = 'RP2040 OK / CRC32 '
RESULTS = ('Dump complete', 'Partial dump / Check PC', 'Selected ranges saved', '4 MiB saved / Check PC')
MESSAGES = ['Waiting for RP2040', 'RP2040 ready / Start PC receive',
            'Restart PC receive', 'Maple DMA timeout', DONE,
            'No ACK / Restart PC receive'] + [
            f'Sending header   {n} / 5' for n in range(1,6)]


def port_config(port):
    host = port<<6
    ctrl = 0x80000000 | port<<16
    frame = (host|32)<<8 | host<<16
    ack = 2<<24 | (host|32)<<16 | host<<8 | 0xe2
    return struct.pack('<8I', mie_token(port), ctrl, RX&0x1fffffff,
                       frame|0xe0, ack, ctrl|66, frame|0x420000e1, 0)


def transfer_stage(rom_entry=None, *, base=ROM, auto=False):
    ports = base + (PORTS-ROM)
    strings = base + (STRINGS-ROM)
    c=Code()
    # r15: detected MIE token (skip it), r13: text routine, r12: port.
    # r10: session, r11: byte offset, r6: attempts. All survive text draws.
    messages = MESSAGES + list(RESULTS) if auto else MESSAGES
    def status(index):
        c.load(7, strings+32*index)
        draw()

    def draw():
        c.load(8, FB+2*(432*640+16))
        c.emit(0x4d0b,9)  # jsr @r13

    def delay(count):
        c.load(3,count)
        c.emit(0x4310,0x8bfd)

    c.load(1,base+ATLAS-4)
    c.emit(0x6d12)
    # MIE input transaction already completed. Confirm idle before reusing RAM.
    c.branch(0xb000,'idle')
    c.write(MAPLE+0x14,0)
    c.write(MAPLE+0x8c,0x61554040)
    c.write(MAPLE+0x10,0)
    c.write(MAPLE+0x80,0xc3500000)
    status(0)
    c.mark('scan')
    c.load(12,ports)
    c.mark('probe')
    c.emit(0x60c2,0x30f0)
    c.branch(0x8900,'next')
    c.load(2,DESC)
    c.emit(0x50c1,0x2202,0x50c2,0x1201,0x50c3,0x1202)
    c.branch(0xb000,'dma')
    c.emit(0x50c4,0x3040)  # exact E2 header including reply addresses
    c.branch(0x8900,'bridge')
    c.mark('next')
    c.emit(0x7c20)
    c.load(0,ports+128)
    c.emit(0x30c0)
    c.branch(0x8b00,'probe')
    delay(80000)
    c.branch(0xa000,'scan')
    c.mark('bridge')
    c.emit(0x5a11,0x2aa8)  # session zero until PC sends A
    c.branch(0x8b00,'armed')
    status(1)
    c.branch(0xa000,'wait')
    c.mark('armed')
    c.emit(0x5012,0x2008)  # reject stale/partial sessions, never mix cartridges
    c.branch(0x8900,'begin')
    status(2)
    c.mark('wait')
    delay(100000)
    c.branch(0xa000,'scan')

    c.mark('begin')
    if rom_entry is not None:
        # Odd session IDs keep header mode. B arms an even session.
        c.emit(0x60a3,0xc801)
        c.branch(0x8b00,'header')
        c.load(0,base+rom_entry)
        c.emit(0x402b,9)
        c.mark('header')
    c.emit(0xeb00)
    c.mark('block')
    c.load(7,strings+6*32)
    c.emit(0x60b3,0x4009,0x4001,0x370c)  # offset >> 3 = 32 * block
    draw()
    c.emit(0xe605)
    c.mark('retry')
    c.load(2,DESC)
    c.emit(0x50c5,0x2202,0x50c2,0x1201,0x50c6,0x1202,0x12a3,0x12b4)
    c.load(1,HEADER)
    c.emit(0x31bc,0x7214,0xe340)
    c.emit(0x6016,0x2202,0x7204,0x4310,0x8bfa)
    c.branch(0xb000,'dma')
    c.emit(0x50c4,0x3040)
    c.branch(0x8b00,'bad')
    c.emit(0x5011,0x30a0)
    c.branch(0x8b00,'bad')
    c.load(5,256)
    c.emit(0x35bc,0x5012,0x3050)
    c.branch(0x8900,'accepted')
    c.mark('bad')
    delay(15000)
    c.emit(0x4610)
    c.branch(0x8b00,'retry')
    status(5)
    c.branch(0xa000,'wait')
    c.mark('accepted')
    c.emit(0x6b53)
    c.load(0,SIZE)
    c.emit(0x30b0)
    c.branch(0x8b00,'block')

    # Reflected CRC32 of the original SH-4 buffer, independent of USB CRC.
    c.load(1,HEADER)
    c.load(2,SIZE)
    c.load(5,0xedb88320)
    c.emit(0xe4ff)
    c.mark('byte')
    c.emit(0x6014,0x600c,0x240a,0xe308)
    c.mark('bit')
    c.emit(0x4401,0x8b00,0x245a,0x4310)
    c.branch(0x8b00,'bit')
    c.emit(0x4210)
    c.branch(0x8b00,'byte')
    c.emit(0x6447)  # not r4,r4
    c.load(1,strings+4*32)
    c.load(2,RESULT)
    c.emit(0xe308,0x6016,0x2202,0x7204,0x4310,0x8bfa)
    c.load(1,strings+32*len(messages))
    c.load(2,RESULT+len(DONE)+8)
    c.emit(0xe308)
    c.mark('hex')
    c.emit(0x6043,0xc90f,0x001c,0x2204,0x4409,0x4409,0x4310)
    c.branch(0x8b00,'hex')
    c.load(7,RESULT)
    draw()
    if rom_entry is not None:
        c.branch(0xa000,'rearm')
    c.mark('stop')
    c.branch(0xa000,'stop')

    c.mark('dma')
    c.write(MAPLE+0x14,0)
    c.write(RX,0xffffffff)
    c.write(RX+4,0)
    c.write(RX+8,0xffffffff)
    c.write(MAPLE+4,DESC&0x1fffffff)
    c.write(MAPLE+0x14,1)
    c.write(MAPLE+0x18,1)
    c.mark('idle')
    c.load(1,MAPLE+0x18)
    c.load(3,500000)
    c.mark('busy')
    c.emit(0x6012,0xc801)
    c.branch(0x8900,'reply')
    c.emit(0x4310)
    c.branch(0x8b00,'busy')
    c.write(MAPLE+0x14,0)
    status(3)
    c.branch(0xa000,'stop')
    c.mark('reply')
    delay(5000)
    c.load(1,RX)
    c.emit(0x6412,0x000b,9)
    if rom_entry is not None:
        # Keep the result visible until the GUI starts another session.
        c.mark('rearm')
        delay(80000)
        c.load(2,DESC)
        c.emit(0x50c1,0x2202,0x50c2,0x1201,0x50c3,0x1202)
        c.branch(0xb000,'dma')
        c.emit(0x50c4,0x3040)
        c.branch(0x8b00,'rearm')
        c.emit(0x5011,0x2008)
        c.branch(0x8900,'rearm')
        c.emit(0x30a0)
        if auto:
            c.branch(0x8b00,'scan_next')
            c.emit(0x5012,0x30b0)  # E0 status, draw each result once
            c.branch(0x8900,'rearm')
            for i in range(len(RESULTS)):
                c.emit(0x88ff-i)
                c.branch(0x8b00,('skip',i))
                c.emit(0x6b03)
                status(len(MESSAGES)+i)
                c.branch(0xa000,'rearm')
                c.mark(('skip',i))
            c.branch(0xa000,'rearm')
            c.mark('scan_next')
        else:
            c.branch(0x8900,'rearm')
        c.branch(0xa000,'scan')
    raw=c.binary()
    if rom_entry is not None:
        assert len(raw)<0x700
        raw=raw.ljust(0x700,b'\xff')+struct.pack('<I',base+ENTRY+2*c.labels['rearm'])
    assert len(raw)<=2048 and all(len(msg)<=32 for msg in messages)
    raw=raw.ljust(2048,b'\xff')+b''.join(port_config(i) for i in range(4))
    return (raw.ljust(2304,b'\xff')+b''.join(msg.encode().ljust(32) for msg in messages)
            + b'0123456789ABCDEF')
