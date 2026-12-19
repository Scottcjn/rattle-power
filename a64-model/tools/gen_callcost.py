#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""Four loops of 2^27 calls of an empty function, to time the call sequence of the X25 convention against BL/RET.
usage: gen_callcost.py WORKDIR     (writes WORKDIR/elf/{a0,a1,b,c}; run with vm_run_callcost.py)
  a0  BL f ; f: RET                                              (a leaf call of the AAPCS64)
  a1  BL f ; f: STR X30,[SP,#-16]! ; LDR X30,[SP],#16 ; RET      (the callee saves and reloads its return address)
  b   SUB X25,X25,#8 ; ADR X30,after ; STR X30,[X25] ; B f ; f: LDR X30,[X25] ; ADD X25,X25,#8 ; RET
      (`calling` without the result address and with B for BR, and the end of `leaving`)
  c   as b, but the callee returns with LDR X16,[X25] ; ADD X25,X25,#8 ; BR X16
  a2, d, e: as a0, c, b with TWO call sites of the same function in each round (2^26 rounds)
The words are written by hand from encodings cited in PROVENANCE.md; this is a timing, not a proof."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_prog
SUBS, EXIT = 0xf1000529, [0xd2800000, 0xd2800ba8, 0xd4000001]
bne = lambda off: 0x54000001 | (off & 0x7ffff) << 5
b = lambda off: 0x14000000 | (off & 0x3ffffff)
bl = lambda off: 0x94000000 | (off & 0x3ffffff)
PRE = [gen_prog.movz(9, 0x800, 1)] + gen_prog.const(25, gen_prog.DATA + 0x800)
PROGS = {
  "a0": [bl(4), SUBS, bne(-2), b(2), 0xd65f03c0],
  "a1": [bl(4), SUBS, bne(-2), b(4), 0xf81f0ffe, 0xf84107fe, 0xd65f03c0],
  "b":  [0xd1002339, 0x10000000 | 3 << 5 | 30, 0xf900033e, b(4), SUBS, bne(-5), b(4), 0xf940033e, 0x91002339, 0xd65f03c0],
  "c":  [0xd1002339, 0x10000000 | 3 << 5 | 30, 0xf900033e, b(4), SUBS, bne(-5), b(4), 0xf9400330, 0x91002339, 0xd61f0200],
  # two call sites in each round of the loop (2^26 rounds, so 2^27 calls again)
  "a2": [bl(5), bl(4), SUBS, bne(-3), b(2), 0xd65f03c0],
  "d":  [0xd1002339, 0x10000000 | 3 << 5 | 30, 0xf900033e, b(8),
         0xd1002339, 0x10000000 | 3 << 5 | 30, 0xf900033e, b(4),
         SUBS, bne(-9), b(4), 0xf9400330, 0x91002339, 0xd61f0200],
  "e":  [0xd1002339, 0x10000000 | 3 << 5 | 30, 0xf900033e, b(8),
         0xd1002339, 0x10000000 | 3 << 5 | 30, 0xf900033e, b(4),
         SUBS, bne(-9), b(4), 0xf940033e, 0x91002339, 0xd65f03c0],
}
TWO = ("a2", "d", "e")
work = sys.argv[1]; os.makedirs(os.path.join(work, "elf"), exist_ok=True)
for name, ws in PROGS.items():
    pre = [gen_prog.movz(9, 0x400 if name in TWO else 0x800, 1)] + PRE[1:]
    open(os.path.join(work, "elf", name), "wb").write(gen_prog.elf(pre + ws + EXIT))
