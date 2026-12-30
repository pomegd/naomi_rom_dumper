# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 pomegd (original contributions)
"""ROM page reads, CRC and streaming over Maple."""
import struct
from common.sh4 import Code
from common.abi import ROM, FB, MAPLE, DESC, RX
from common.crc32 import table_entry
from .transfer import ENTRY as LINK

ENTRY = 0x76000
BUFFER = 0xac100000
MODE = 0xac004800
LUT = ROM+ENTRY+0x800
RAM_CODE = 0xac104000
COPY_ENTRY = 0x7a000
COPY_SIZE = 0xc00  # position-independent code, literal pool and CRC table
LABELS = ROM+ENTRY+0x1000
SIZE = 0x400000
PAGE = 0x4000
END = ('4 MiB saved / Check PC results', 'No ACK / Restart PC transfer',
       'Maple DMA timeout', '4 MiB requires RAW at offset 0')


def stage(ram=False, *, base=ROM, pipeline=False, turbo=False, wide=False, maximum=False, full=False, auto=False):
    assert not auto or (maximum and not full)
    assert not full or maximum
    size = 9*SIZE if full else SIZE
    step = PAGE*8 if full else PAGE
    ends = ('36 MiB sent / Check PC results', *END[1:3], 'M1 requires RAW at offset 0') if full else END
    if auto:
        ends = ('Block sent / See PC for status', *END[1:])
    assert not maximum or wide
    assert not wide or turbo
    chunk = 512 if wide else 256
    reply = DESC+0x500 if maximum else DESC+0x400 if wide else RX
    # Register convention: r10 session, r12 port config, r13 draw,
    # r15 MIE. r11 absolute byte offset. r9 holds page CRC after drawing.
    label_addr = base + (LABELS-ROM)
    assert not turbo or pipeline
    attempts = 640 if turbo else 256 if pipeline else 64
    c=Code()
    def display():
        c.load(8,FB+2*(432*640+16))
        c.emit(0x4d0b,9)
    def result(i):
        c.load(7,label_addr+32*(size//step+i))
        display()
    def delay(count):
        c.load(3,count)
        c.emit(0x4310,0x8bfd)
    def bank():
        c.load(6,0xa000)
        if auto:
            # Session high byte selects a 4 MiB window. G1 high units are 64 KiB.
            c.emit(0x60a3,0x4029,0x4019,0x4008,0x4008,0x4008,0x360c)

    def seek():
        if full:
            # Packed stream 0..4 MiB then 16..48 MiB on the M1 bus.
            c.emit(0x6033)
            c.load(1,SIZE-1)
            c.emit(0x3016)
            c.branch(0x8b00,'mapped')
            c.load(1,12<<20)
            c.emit(0x331c)
            c.mark('mapped')
        c.load(1,0xa05f7000)
        c.load(2,0xa05f7004)
        bank()
        c.emit(0x6033,0x4029,0x206b,0x2101,0x2231)

    if pipeline:
        # The second page overlaps the legacy EPROM-to-RAM copy destination.
        assert not ram and base != ROM and BUFFER % (2*PAGE)==0

    c.load(1,MODE)
    c.load(2,0xa000)
    c.emit(0x6012,0x3020)
    c.branch(0x8900,'raw')
    result(3)
    c.branch(0xa000,'rearm')
    c.mark('raw')
    c.emit(0xeb00)
    c.mark('page')
    if pipeline:
        # r9 and r14 are scratch in the text renderer. Save the completed
        # CRC in r6 and redraw once every four pages (64 KiB).
        c.emit(0x6693)
        c.load(0,(8 if turbo else 4)*PAGE-1)
        c.emit(0x20b8)
        c.branch(0x8b00,'drawn')
    c.load(7,label_addr)
    if full:
        c.emit(0x60b3,0x4019,0x4009,0x4009,0x370c)  # 32 bytes per 128 KiB
    else:
        c.emit(0x60b3,0x4019,0x4001,0x370c)
    display()
    if pipeline:
        c.mark('drawn')
        c.emit(0x6963,0x2bb8)
        c.branch(0x8b00,'primed')
    # Explicit seek for every page. No cartridge DMA while executing from EPROM.
    c.load(1,0xa05f7000)
    c.load(2,0xa05f7004)
    c.load(3,0xa05f7008)
    c.load(4,BUFFER)
    c.load(5,PAGE//2)
    bank()
    c.emit(0x60b3,0x4029,0x206b,0x2101,0x22b1)
    c.mark('pio')
    c.emit(0x6031,0x2401,0x7402,0x4510)
    c.branch(0x8b00,'pio')

    # CRC-32/ISO-HDLC, as used by zlib.crc32 on the receiving PC.
    c.load(1,BUFFER)
    c.load(2,PAGE)
    c.load(5,RAM_CODE+0x800 if ram else base+(LUT-ROM))
    c.emit(0xe9ff)
    c.mark('crc')
    c.emit(0x6014,0x209a,0x600c,0x4008,0x005e,0x4919,0x290a,0x4210)
    c.branch(0x8b00,'crc')
    c.emit(0x6997)
    if pipeline:
        c.mark('primed')
        # r8 = active page, r7 = next write pointer, r14 = next CRC.
        c.load(1,PAGE)
        c.load(8,BUFFER)
        c.emit(0x21b9,0x381c,0x6783)
        c.load(0,PAGE)
        c.emit(0x270a,0xeeff,0x63b3,0x330c)
        c.load(0,size)
        c.emit(0x3030)
        c.branch(0x8900,'packet')
        seek()
    c.mark('packet')
    c.load(6,attempts)
    if not turbo:
        c.mark('retry')
    c.load(2,DESC)
    # E1 = session, offset, data, page CRC. Port table starts at 66 words.
    # Keep r4 (bytes) across DMA and retries. A 16 KiB page ends in 256 bytes.
    if maximum:
        c.load(1,PAGE-1)
        c.load(0,PAGE-256)
        c.emit(0x21b9,0x3010)
        c.branch(0x8900,'tail')
        c.load(4,1008)
        c.emit(0xe33f,0x50c5)
        c.load(1,255-66)
        c.emit(0x301c,0x2202)
        c.load(5,(255-66)<<24)
        c.branch(0xa000,'length')
        c.mark('tail')
        c.load(4,256)
        c.emit(0xe310,0x50c5,0x7001,0x2202)
        c.load(5,1<<24)
        c.mark('length')
    else:
        delta = chunk//4+3-66
        c.emit(0x50c5,0x7000|delta,0x2202)
    if wide:
        c.load(0,reply & 0x1fffffff)
    else:
        c.emit(0x50c2)
    c.emit(0x1201,0x50c6)
    if maximum:
        c.emit(0x6153)
    else:
        c.load(1,delta<<24)
    c.emit(0x301c,0x1202,0x12a3,0x12b4)
    c.load(1,PAGE-1)
    if pipeline:
        c.emit(0x6083)
    else:
        c.load(0,BUFFER)
    c.emit(0x21b9,0x310c,0x7214)
    if turbo:
        # 16-byte runs divide both 1008 and 256 exactly.
        stride = 16 if maximum else 64
        if not maximum:
            c.emit(0xe300 | (chunk//64))
        c.mark('copy_chunk')
        for i in range(stride//4):
            c.emit(0x6016,0x1200|i)
        c.emit(0x7200|stride,0x4310)
        c.branch(0x8b00,'copy_chunk')
        c.emit(0x2292)
        # DMA only reads DESC. RX is separate, so even a dropped reply
        # can be retried without rebuilding the packet or advancing G1.
        c.mark('retry')
    else:
        c.emit(0xe340,0x6016,0x2202,0x7204,0x4310,0x8bfa,0x2292)
    c.branch(0xb000,'dma')
    if maximum:
        c.emit(0x55c4,0x3050)
    else:
        c.emit(0x50c4,0x3040)
    c.branch(0x8b00,'bad')
    c.emit(0x5011,0x30a0)
    c.branch(0x8b00,'bad')
    if maximum:
        c.emit(0x6543)
    else:
        c.load(5,chunk)
    c.emit(0x35bc,0x5012,0x3050)
    c.branch(0x8900,'accepted')
    c.emit(0x30b0)
    c.branch(0x8b00,'bad')
    # Last packet may be held while USB is reading or the PC is saving.
    delay(4000 if turbo else 10000 if pipeline else 40000)
    c.branch(0xa000,'again')
    c.mark('bad')
    delay(4000)
    c.mark('again')
    c.emit(0x4610)
    c.branch(0x8b00,'retry')
    result(1)
    c.branch(0xa000,'rearm')
    c.mark('accepted')
    c.emit(0x6b53)
    c.load(0,PAGE-1)
    c.emit(0x20b8)
    c.branch(0x8b00,'packet')
    c.load(0,size)
    c.emit(0x30b0)
    if pipeline:
        c.branch(0x8900,'done')
        c.emit(0x69e7)
        c.branch(0xa000,'page')
        c.mark('done')
    else:
        c.branch(0x8b00,'page')
    result(0)
    c.mark('rearm')
    c.load(1,base+LINK+0x700)
    c.emit(0x6012,0x402b,9)

    c.mark('dma')
    c.write(MAPLE+20,0)
    c.write(reply,0xffffffff)
    c.write(reply+4,0)
    c.write(reply+8,0xffffffff)
    c.write(MAPLE+4,DESC&0x1fffffff)
    c.write(MAPLE+20,1)
    c.write(MAPLE+24,1)
    if pipeline:
        # On the first attempt only, use the DMA flight time for the
        # corresponding chunk of the next page. No G1 access on EOF.
        c.load(0,attempts)
        c.emit(0x3060)
        c.branch(0x8b00,'poll')
        c.load(1,size-PAGE-1)
        c.emit(0x60b3,0x3016)
        c.branch(0x8900,'poll')
        c.emit(0x6173)
        c.load(3,0xa05f7008)
        if maximum:
            c.emit(0x6243,0x4201)
        else:
            c.load(2,chunk//2)
        c.mark('read_next')
        c.emit(0x6031,0x2701,0x7702,0x4210)
        c.branch(0x8b00,'read_next')
        if maximum:
            c.emit(0x6243)
        else:
            c.load(2,chunk)
        c.load(5,base+(LUT-ROM))
        c.mark('crc_next')
        c.emit(0x6014,0x20ea,0x600c,0x4008,0x005e,0x4e19,0x2e0a,0x4210)
        c.branch(0x8b00,'crc_next')
        c.mark('poll')
    c.load(1,MAPLE+24)
    c.load(3,500000)
    c.mark('busy')
    c.emit(0x6012,0xc801)
    c.branch(0x8900,'reply')
    c.emit(0x4310)
    c.branch(0x8b00,'busy')
    c.write(MAPLE+20,0)
    result(2)
    c.mark('halt')
    c.branch(0xa000,'halt')
    c.mark('reply')
    delay(32 if turbo else 100 if pipeline else 500)
    c.load(1,reply)
    c.emit(0x6012 if maximum else 0x6412,0x000b,9)

    raw=c.binary()
    assert len(raw)<2048
    lut=struct.pack('<256I',*(table_entry(i) for i in range(256)))
    labels=[f'ROM  {off//1024:4} / {size//1024} KiB   {100*off//size:2}%' for off in range(0,size,step)]
    assert all(len(s)<=32 for s in labels+list(ends))
    return (raw.ljust(2048,b'\xff')+lut).ljust(4096,b'\xff')+b''.join(
        s.encode().ljust(32) for s in labels+list(ends))
