#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""Static ppc64le programs around the code words of patches/neutral-follows/PowerExample.antt.

usage: gen_example.py OUTDIR WORD...      (the 13 words: `antt nf src/PowerExample.antt example_words`)

The words lie at 0x401000 and the frame pointer is 0x407fffe0, as in the closed example. Start-up
code (hand-written, at 0x420000) sets registers 31, 25, 29 and 13 as the example has them and puts the
image's address in its slot of the frame. After the words, hand-written code writes the 80 bytes
from frame pointer - 64 to standard output and exits with the byte at frame pointer - 24. The
example's theorem speaks of the 13 words only.
  example.elf          expected: status 42, the doubleword 42 at offset 40 of the output
  example-mutant.elf   the constant's last instruction says 43: expected to differ
"""
import struct, sys

BASE, CODE, STARTUP, FRAME, DATA = 0x400000, 0x401000, 0x420000, 0x407FFFE0, 0x407F0000


def addis(r, a, v): return 15 << 26 | r << 21 | a << 16 | (v & 0xFFFF)
def addi(r, a, v): return 14 << 26 | r << 21 | a << 16 | (v & 0xFFFF)
def ori(r, v): return 24 << 26 | r << 21 | r << 16 | (v & 0xFFFF)
def li32(r, v): return [addis(r, 0, v >> 16), ori(r, v)]
def std(r, a, d): return 62 << 26 | r << 21 | a << 16 | (d & 0xFFFC)
def lbz(r, a, d): return 34 << 26 | r << 21 | a << 16 | (d & 0xFFFF)
SC = 0x44000002


def elf(words):
    start = li32(31, FRAME) + li32(25, FRAME - 64) + li32(29, 1073745936) + li32(13, 1090519040)
    start += li32(3, BASE) + [std(3, 31, -8)]
    here = STARTUP + 4 * len(start)
    start += [18 << 26 | ((CODE - here) & 0x3FFFFFC)]                     # b CODE
    finish = [addi(0, 0, 4), addi(3, 0, 1), addi(4, 31, -64), addi(5, 0, 80), SC,
              lbz(3, 31, -24), addi(0, 0, 234), SC]
    pack = lambda ws: b"".join(struct.pack("<I", w) for w in ws)
    text, begin = pack(list(words) + finish), pack(start)
    ident = b"\x7fELF" + bytes([2, 1, 1, 0]) + bytes(8)
    head = ident + struct.pack("<HHIQQQIHHHHHH", 2, 21, 1, STARTUP, 64, 0, 2, 64, 56, 3, 64, 0, 0)
    size = 0x1000 + len(text)
    off = 0x10000
    seg = lambda fl, o, v, f, m: struct.pack("<IIQQQQQQ", 1, fl, o, v, v, f, m, 0x10000)
    head += seg(5, 0, BASE, size, size) + seg(5, off, STARTUP, len(begin), len(begin))
    head += seg(6, 0, DATA, 0, 0x10000)
    return (head.ljust(0x1000, b"\0") + text).ljust(off, b"\0") + begin


if __name__ == "__main__":
    out, words = sys.argv[1], [int(w, 0) for w in sys.argv[2:]]
    assert len(words) == 13
    open(out + "/example.elf", "wb").write(elf(words))
    assert words[11] & 0xFFFF == 42
    open(out + "/example-mutant.elf", "wb").write(elf(words[:11] + [words[11] + 1] + words[12:]))
