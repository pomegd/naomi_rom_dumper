# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 pomegd (original contributions)
"""Dumper entry point and Maple memory layout."""
LOAD = 0xac054000
LIMIT = 160 * 1024
FB = 0xa5300000
ROM = 0xa0000000
MAPLE = 0xa05f6c00
DESC = 0xac004000
RX = DESC + 0x200


def mie_token(port):
    if not 0 <= port < 4:
        raise ValueError("Maple port must be 0..3")
    return 0xa0029000 + port * 4096
