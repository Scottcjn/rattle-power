#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""A ppc64le program that says where the kernel put its stack and an un-hinted mapping (round 8).

It writes 24 bytes to standard output, three little-endian numbers: register 1 at the first
instruction (the initial stack pointer), the result of mmap(0, 65536, read+write,
private+anonymous, -1, 0), and the result of a second such mmap with the hint 2^47; then it exits with
status 0. Words written by hand, as in callcost.py.

usage: addrprobe.py OUT.elf        addrprobe.py --read < the 24 bytes
"""
import struct, sys
sys.path.insert(0, __import__("os").path.dirname(__file__))
from callcost import addi, addis, ori, elf, SC


def std(rs, ds, ra): return (62 << 26) | (rs << 21) | (ra << 16) | (ds & 0xFFFC)
def mr(ra, rs): return (31 << 26) | (rs << 21) | (ra << 16) | (rs << 11) | (444 << 1)
def sldi(ra, rs, n): return (30 << 26) | (rs << 21) | (ra << 16) | ((n & 31) << 11) | (((63 - n) & 31) << 6) | (((63 - n) >> 5) << 5) | (1 << 2) | ((n >> 5) << 1)


def mmap(hint_register_set):
    return hint_register_set + [addi(0, 0, 90), addis(4, 0, 1), addi(5, 0, 3), addi(6, 0, 0x22),
                                addi(7, 0, -1), addi(8, 0, 0), SC]


words = ([mr(31, 1)]
         + mmap([addi(3, 0, 0)]) + [mr(30, 3)]
         + mmap([addi(3, 0, 1), sldi(3, 3, 47)]) + [mr(29, 3)]
         + [std(31, -24, 1), std(30, -16, 1), std(29, -8, 1),
            addi(0, 0, 4), addi(3, 0, 1), addi(4, 1, -24), addi(5, 0, 24), SC,
            addi(0, 0, 1), addi(3, 0, 0), SC])

if __name__ == "__main__":
    if sys.argv[1] == "--read":
        data = sys.stdin.buffer.read()
        for name, v in zip(("initial stack pointer", "mmap without a hint", "mmap with the hint 2^47"),
                           struct.unpack("<QQQ", data)):
            print("%-24s %#018x  below 2^47: %s" % (name, v, v < 2 ** 47))
    else:
        open(sys.argv[1], "wb").write(elf(words)); __import__("os").chmod(sys.argv[1], 0o755)
