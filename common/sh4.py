# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 pomegd (original contributions)
"""Minimal SH-4 instruction emitter and literal pool."""
import struct


class Code:
    def __init__(self):
        self.words, self.pool, self.labels, self.refs = [], [], {}, []

    def emit(self, *words):
        self.words.extend(words)

    def load(self, reg, value):
        self.pool.append((len(self.words), value))
        self.emit(0xd000 | reg << 8)

    def write(self, addr, value, size=4):
        self.load(1, addr)
        self.load(0, value)
        self.emit({1: 0x2100, 2: 0x2101, 4: 0x2102}[size])

    def mark(self, name):
        assert name not in self.labels
        self.labels[name] = len(self.words)

    def branch(self, op, name):
        self.refs.append((len(self.words), name))
        self.emit(op)
        if op in (0xa000, 0xb000):
            self.emit(9)

    def binary(self):
        if len(self.words) & 1:
            self.emit(9)
        for pc, name in self.refs:
            bits = 12 if self.words[pc] in (0xa000, 0xb000) else 8
            delta = self.labels[name] - pc - 2
            assert -(1 << (bits-1)) <= delta < (1 << (bits-1))
            self.words[pc] |= delta & ((1 << bits)-1)
        for i, (pc, _) in enumerate(self.pool):
            delta = (2*len(self.words) + 4*i - ((2*pc+4) & ~3)) // 4
            assert 0 <= delta <= 255
            self.words[pc] |= delta
        return struct.pack(f"<{len(self.words)}H", *self.words) + b"".join(
            struct.pack("<I", v) for _, v in self.pool)
