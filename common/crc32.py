# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 pomegd (original contributions)
def table_entry(value):
    for _ in range(8):
        value=(value>>1) ^ (0xedb88320 if value&1 else 0)
    return value
