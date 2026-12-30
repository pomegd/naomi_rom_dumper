# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 pomegd (original contributions)
# Modified by pomegd on 2026-12-30. NaomiDIAG references and changes: licenses/NaomiDIAG.txt
"""Identify the MIE before starting the Dumper."""
import struct
from common.abi import DESC, MAPLE, ROM, mie_token
from common.sh4 import Code

# Hardware references: Guimli/NaomiDIAG src/maple.c and src/mie_prog.z80.
# SH-4 uses physical DMA addresses, P2 CPU aliases and a 64 KiB buffer.
ENTRY = 0x28000
RX = DESC + 0x100
TABLE = ENTRY + 0x1000
assert all(ROM + TABLE + 4096*i == mie_token(i) for i in range(4))
def mie_program():
    # Z80 @8010, no stack. E6 -> E7 with [GPIO5, 'V','1','0'].
    # Keep GPIO5 input. The other direction bits match the board firmware.
    z = bytearray.fromhex('f3 3e77 d308')
    loop = len(z)
    def again():
        z.extend((0x20, (loop-len(z)-2)&255))  # JR NZ
    z.extend(bytes.fromhex('3a0170 e620 28f9'))  # wait for RFB
    z.extend(bytes.fromhex('3a0570 fe20'))       # primary device
    again()
    z.extend(bytes.fromhex('3a0470 fee6'))
    again()
    # Write header and signature using 16-bit stores; sample GPIO last.
    z.extend(bytes.fromhex('21e700 220470 212001 220670 7c 320370'))
    z.extend(bytes.fromhex('213130 220a70 db05 6f 2656 220870'))
    z.extend(bytes.fromhex('210070 cbd6 cbc6 23 cb76 28fc'))  # ENDP, TXB, TFB
    z.extend((0xc3, 0x10+loop, 0x80))
    return bytes(z)


def packets():
    z = mie_program()
    result = [(0x82, b'')]
    for i in range(0, len(z), 24):
        result.append((0x80, struct.pack('>I', 0x8010+i) + z[i:i+24].ljust(24,b'\0')))
    result.extend([(0x80, b'\xff\xff'+bytes(26)), (0xe6, bytes(4))])
    return result


def descriptors(port):
    buf = bytearray()
    for cmd, data in packets():
        n = len(data)//4
        host = port << 6
        frame = struct.pack('<IIBBBB', 0x80000000 | port<<16 | n, RX & 0x1fffffff,
                            cmd, host|32, host, n) + data
        buf.extend(frame.ljust(64,b'\0'))
    assert len(buf) <= 4096
    return buf.ljust(4096,b'\0')


def stage(cart_entry, errors):
    c = Code()
    def fail(index):
        c.load(0, ROM+errors[index])
        c.emit(0x402b,9)

    def send(index):
        c.load(7, index*64)
        c.emit(0x37cc)  # add r12,r7 (port-specific ROM descriptor table)
        c.branch(0xb000,'send')

    def require(cmd, failure):
        c.emit(0x8800 | cmd)  # cmp/eq #imm,r0 (sign-extended mov.b)
        label = ('ack', len(c.words))
        c.branch(0x8900, label)
        c.branch(0xa000,failure)
        c.mark(label)

    c.write(0xffa00040,0x8201)
    c.write(MAPLE+0x14,0)
    c.write(MAPLE+0x8c,0x61554040)
    c.write(MAPLE+0x10,0)
    c.write(MAPLE+0x80,0xc3500000)
    for port in range(4):
        c.load(12,ROM+TABLE+port*4096)
        send(0)
        c.emit(0x8883)
        c.branch(0x8b00,('next',port))
        c.emit(0x6040)  # r4 = RX+3, length in words
        c.emit(0x4015)  # cmp/pl r0
        c.branch(0x8b00,('next',port))
        c.emit(0xe13f,0x3016)  # reject >63
        c.branch(0x8900,('next',port))
        c.branch(0xa000,'found')
        c.mark(('next',port))
    fail(1)
    c.branch(0xa000,'stop')
    c.mark('found')
    frames=packets()
    for i,(_,data) in enumerate(frames[1:-2],1):
        send(i)
        require(0x81,'upload_fail')
        c.emit(0x7401,0x6040)
        require(sum(data)&255,'upload_fail')
    send(len(frames)-2)  # launch, no acknowledgement expected
    c.load(3,300000)
    c.emit(0x4310,0x8bfd)
    c.emit(0xeb08)  # eight startup attempts
    c.mark('poll')
    send(len(frames)-1)
    c.emit(0x88e7)
    c.branch(0x8b00,'retry')
    c.emit(0x6040,0x8801)
    c.branch(0x8b00,'retry')
    c.emit(0x7401,0x6942,0x6093,0x4019)  # r9=reply, shlr8 r0
    c.load(1,0x303156)
    c.emit(0x3010)
    c.branch(0x8b00,'retry')
    # Keep the MIE port token in r12 for the Dumper.
    c.write(MAPLE+0x14,0)
    c.load(0, ROM+cart_entry)
    c.emit(0x402b,9)
    c.mark('delay')
    c.load(3,30000)
    c.emit(0x4310,0x8bfd)
    c.branch(0xa000,'poll')
    c.mark('retry')
    c.emit(0x4b10)
    c.branch(0x8b00,'delay')
    fail(3)
    c.branch(0xa000,'clear')
    c.mark('upload_fail')
    fail(2)
    c.branch(0xa000,'stop')
    c.mark('timeout')
    c.write(MAPLE+0x14,0)
    fail(0)
    c.mark('clear')
    c.mark('stop')
    c.branch(0xa000,'stop')

    # No nested calls: PR is the only return storage. Preserve r8..r12.
    c.mark('send')
    for start in (False, True):
        if start:
            c.write(MAPLE+0x14,0)
            c.load(2,DESC)
            c.emit(0xe30a,0x6076,0x2202,0x7204,0x4310,0x8bfa)
            c.write(RX,0xffffffff)
            c.write(RX+4,0)
            c.write(MAPLE+4,DESC&0x1fffffff)
            c.write(MAPLE+0x14,1)
            c.write(MAPLE+0x18,1)
        c.load(1,MAPLE+0x18)
        c.load(3,500000)
        c.mark(('busy',start))
        c.emit(0x6012,0xc801)
        c.branch(0x8900,('idle',start))
        c.emit(0x4310)
        c.branch(0x8b00,('busy',start))
        c.branch(0xa000,'timeout')
        c.mark(('idle',start))
    c.load(3,5000)
    c.emit(0x4310,0x8bfd)
    c.load(4,RX)
    c.emit(0x6040,0x7403,0x000b,9)
    raw = c.binary()
    assert len(raw)<=4096
    data = raw.ljust(4096,b'\xff') + b''.join(descriptors(i) for i in range(4))
    return data
