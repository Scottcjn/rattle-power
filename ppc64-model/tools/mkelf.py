#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""Wrap straight-line ppc64le code words into a static Linux executable (ELFv2, little-endian).

The file is written byte by byte here: ELF header, one program header, start-up code, the
given words, exit code. No assembler or linker is used.

What the program does:
  x = the 8 bytes read from standard input (little-endian) if exactly 8 arrive, else argc
  r3 = x; run the words; the result is r3
  write the 8 bytes of r3 to standard output; exit with status r3 mod 256

Only the given words are covered by the theorem in proof/src/Theorem.antt. The start-up
and exit code (loads, stores, a compare, a branch, three system calls) and the kernel are not.

usage as a module: elf(words) -> bytes;  as a program: mkelf.py OUT WORD...
"""
import struct, sys

BASE = 0x10000000

START = [
    0xEBE10000,  # ld    r31,0(r1)       argc
    0x38000003,  # li    r0,3            read
    0x38600000,  # li    r3,0
    0x3881FFF0,  # addi  r4,r1,-16
    0x38A00008,  # li    r5,8
    0x44000002,  # sc
    0x2C230008,  # cmpdi r3,8
    0x7FE3FB78,  # mr    r3,r31
    0x40820008,  # bne   +8
    0xE861FFF0,  # ld    r3,-16(r1)
]
FINISH = [
    0xF861FFF0,  # std   r3,-16(r1)
    0x38000004,  # li    r0,4            write
    0x38600001,  # li    r3,1
    0x3881FFF0,  # addi  r4,r1,-16
    0x38A00008,  # li    r5,8
    0x44000002,  # sc
    0xE861FFF0,  # ld    r3,-16(r1)
    0x38000001,  # li    r0,1            exit
    0x44000002,  # sc
]


def elf(words):
    code = b"".join(struct.pack("<I", w) for w in START + list(words) + FINISH)
    size = 64 + 56 + len(code)
    ident = b"\x7fELF" + bytes([2, 1, 1, 0]) + bytes(8)       # 64-bit, little-endian, version 1, SysV
    header = ident + struct.pack("<HHIQQQIHHHHHH", 2, 21, 1, BASE + 120, 64, 0, 2, 64, 56, 1, 64, 0, 0)
    #                             ET_EXEC, EM_PPC64, version, entry, phoff, shoff, flags = ELFv2, sizes
    segment = struct.pack("<IIQQQQQQ", 1, 5, 0, BASE, BASE, size, size, 0x10000)   # PT_LOAD, R+X
    assert len(header) == 64 and len(segment) == 56
    return header + segment + code


if __name__ == "__main__":
    open(sys.argv[1], "wb").write(elf(int(w, 0) for w in sys.argv[2:]))
