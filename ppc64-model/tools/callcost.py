#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""Small ppc64le programs that time ways of calling and returning (round 8, stage 5).

Each program runs a loop of N turns; a turn calls an empty routine from two places, by one of
the ways below, and the program exits with status 0. The words are written here by hand from
the instruction formats (no assembler, no linker); the file is a static ELFv2 executable with
one read+execute segment, and the "stack" that the ways push to is the kernel's own stack,
through register 25 (256 bytes below register 1 at the start).

  loop      the loop alone
  bl-blr    bl; the routine is one blr
  push-blr  bl; the routine saves LR at -8(r25) with update, loads it back, mtlr, blr
  push-bctr bl; the routine saves LR likewise, loads it back, mtctr, bctr
  far-bctr  no bl: the caller stores the return address at -8(r25) with update and branches;
            the routine loads it back, mtctr, bctr
  far-blr   as far-bctr, but the routine returns with mtlr, blr
  ctr-blr   the caller calls with mtctr, bctrl; the routine as in push-blr

usage: callcost.py OUTDIR [N]     writes OUTDIR/<way>.elf and OUTDIR/run.sh
"""
import os, struct, sys

BASE = 0x10000000
ENTRY = BASE + 120


def addi(rt, ra, si): return (14 << 26) | (rt << 21) | (ra << 16) | (si & 0xFFFF)
def addis(rt, ra, si): return (15 << 26) | (rt << 21) | (ra << 16) | (si & 0xFFFF)
def ori(ra, rs, ui): return (24 << 26) | (rs << 21) | (ra << 16) | (ui & 0xFFFF)
def ld(rt, ds, ra): return (58 << 26) | (rt << 21) | (ra << 16) | (ds & 0xFFFC)
def stdu(rs, ds, ra): return (62 << 26) | (rs << 21) | (ra << 16) | (ds & 0xFFFC) | 1
def spr(n): return ((n & 31) << 5) | (n >> 5)
def mfspr(rt, n): return (31 << 26) | (rt << 21) | (spr(n) << 11) | (339 << 1)
def mtspr(n, rs): return (31 << 26) | (rs << 21) | (spr(n) << 11) | (467 << 1)
def b(distance, lk=0): return (18 << 26) | (distance & 0x03FFFFFC) | lk
def bne(distance): return (16 << 26) | (4 << 21) | (2 << 16) | (distance & 0xFFFC)
def cmpdi(ra, si): return (11 << 26) | (1 << 21) | (ra << 16) | (si & 0xFFFF)
BLR, BCTR, BCTRL, SC = 0x4E800020, 0x4E800420, 0x4E800421, 0x44000002
LR, CTR = 8, 9


def constant(r, value):          # a number below 2^31
    return [addis(r, 0, value >> 16), ori(r, r, value & 0xFFFF)]


def program(way, n):
    saves = [mfspr(0, LR), stdu(0, -8, 25)]
    loads = [ld(0, 0, 25), addi(25, 25, 8)]
    routine = {
        "loop": [],
        "bl-blr": [BLR],
        "push-blr": saves + loads + [mtspr(LR, 0), BLR],
        "push-bctr": saves + loads + [mtspr(CTR, 0), BCTR],
        "far-bctr": loads + [mtspr(CTR, 0), BCTR],
        "far-blr": loads + [mtspr(LR, 0), BLR],
        "ctr-blr": saves + loads + [mtspr(LR, 0), BLR],
    }[way]
    head = [addi(25, 1, -256)] + constant(31, n)
    tail = [addi(31, 31, -1), cmpdi(31, 0)]
    site = {"loop": 0, "bl-blr": 1, "push-blr": 1, "push-bctr": 1, "far-bctr": 4, "far-blr": 4, "ctr-blr": 4}[way]
    loop_at = len(head)
    body = 2 * site + len(tail) + 1                     # words of one turn, with the bne
    end = [addi(0, 0, 1), addi(3, 0, 0), SC]
    routine_at = loop_at + body + len(end)
    words = list(head)
    for _ in range(2):
        here = len(words)
        if way in ("bl-blr", "push-blr", "push-bctr"):
            words.append(b(4 * (routine_at - here), 1))
        elif way in ("far-bctr", "far-blr"):
            words += constant(12, ENTRY + 4 * (here + 4)) + [stdu(12, -8, 25)]
            words.append(b(4 * (routine_at - (here + 3))))
        elif way == "ctr-blr":
            words += constant(12, ENTRY + 4 * routine_at) + [mtspr(CTR, 12), BCTRL]
    words += tail
    words.append(bne(4 * (loop_at - len(words))))
    words += end
    assert len(words) == routine_at
    return words + routine


def elf(words):
    code = b"".join(struct.pack("<I", w) for w in words)
    size = 64 + 56 + len(code)
    ident = b"\x7fELF" + bytes([2, 1, 1, 0]) + bytes(8)
    header = ident + struct.pack("<HHIQQQIHHHHHH", 2, 21, 1, ENTRY, 64, 0, 2, 64, 56, 1, 64, 0, 0)
    segment = struct.pack("<IIQQQQQQ", 1, 5, 0, BASE, BASE, size, size, 0x10000)
    return header + segment + code


WAYS = ["loop", "bl-blr", "push-blr", "push-bctr", "far-bctr", "far-blr", "ctr-blr"]

if __name__ == "__main__":
    out = sys.argv[1]
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 100_000_000
    os.makedirs(out, exist_ok=True)
    for way in WAYS:
        path = os.path.join(out, way + ".elf")
        open(path, "wb").write(elf(program(way, n)))
        os.chmod(path, 0o755)
    open(os.path.join(out, "run.sh"), "w").write(
        "#!/bin/bash\n# one program at a time, three times each; prints the status and the milliseconds\n"
        "cd \"$(dirname \"$0\")\"\n"
        "for w in " + " ".join(WAYS) + "; do for k in 1 2 3; do\n"
        "  a=$(date +%s%N); taskset -c 20 ./$w.elf; st=$?; z=$(date +%s%N)\n"
        "  echo \"$w status $st milliseconds $(( (z - a) / 1000000 ))\"\n"
        "done; done\n")
    print("wrote", len(WAYS), "programs of", n, "turns to", out)
