#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""Probe programs for the stack-pointer alignment rule of AArch64 Linux user mode. Each is a few instructions
and exit(0); the runner prints how each ended (0, or minus the signal number: -7 SIGBUS, -11 SIGSEGV).
usage: gen_sp_probe.py OUTDIR      (writes OUTDIR/<name> and OUTDIR/probes.tsv: name, expected, what)
The kernel starts a program with SP a multiple of 16."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_prog
EXIT = [0xd2800000, 0xd2800ba8, 0xd4000001]
def sub_sp(n): return 0xd10003ff | n << 10
LDR, STR, LDR8 = 0xf94003e0, 0xf90003e0, 0xf94007e0          # ldr x0,[sp] ; str x0,[sp] ; ldr x0,[sp,#8]
P = [
 ("a01", 0,   [sub_sp(16), LDR],                     "SP = 0 mod 16: LDR X0,[SP]"),
 ("a02", -7,  [sub_sp(8), LDR],                      "SP = 8 mod 16: LDR X0,[SP]"),
 ("a03", -7,  [sub_sp(8), STR],                      "SP = 8 mod 16: STR X0,[SP]"),
 ("a04", -7,  [sub_sp(1), LDR],                      "SP = 15 mod 16: LDR X0,[SP]"),
 ("a05", -7,  [sub_sp(2), LDR],                      "SP = 14 mod 16: LDR X0,[SP]"),
 ("a06", -7,  [sub_sp(4), LDR],                      "SP = 12 mod 16: LDR X0,[SP]"),
 ("a07", 0,   [LDR8],                                "SP = 0 mod 16: LDR X0,[SP,#8] (the address is 8 mod 16)"),
 ("a08", -7,  [sub_sp(8), LDR8],                     "SP = 8 mod 16: LDR X0,[SP,#8] (the address is 0 mod 16)"),
 ("a09", -7,  [sub_sp(8), 0xb94003e0],               "SP = 8 mod 16: LDR W0,[SP]"),
 ("a10", -7,  [sub_sp(8), 0x394003e0],               "SP = 8 mod 16: LDRB W0,[SP]"),
 ("a11", 0,   [sub_sp(8), 0x910003e1, 0xf9400020],   "SP = 8 mod 16: MOV X1,SP ; LDR X0,[X1] (same address, base not SP)"),
 ("a12", 0,   [sub_sp(8), 0x910023e1, 0x910023ff, LDR], "SP = 8 mod 16: ADD X1,SP,#8 ; ADD SP,SP,#8 ; then LDR X0,[SP]"),
 ("a13", -7,  [0xd2800101, 0x9100003f, LDR],         "SP = 8 (unmapped, not aligned): LDR X0,[SP]"),
 ("a14", -11, [0xd2800201, 0x9100003f, LDR],         "SP = 16 (unmapped, aligned): LDR X0,[SP]"),
 ("a15", 0,   [0xf81f8fe0],                          "SP = 0 mod 16: STR X0,[SP,#-8]! (pre-index; the address is 8 mod 16)"),
 ("a16", -7,  [0xf81f8fe0, LDR],                     "the same, then LDR X0,[SP] (SP now 8 mod 16)"),
 ("a17", -7,  [sub_sp(8), 0xf81f8fe0],               "SP = 8 mod 16: STR X0,[SP,#-8]! (the address is 0 mod 16)"),
 ("a18", 0,   [0xf84087e0],                          "SP = 0 mod 16: LDR X0,[SP],#8 (post-index)"),
 ("a19", -7,  [0xf84087e0, LDR],                     "the same, then LDR X0,[SP]"),
 ("a20", -7,  [sub_sp(8), 0xd2800001, 0xf8616be0],   "SP = 8 mod 16: LDR X0,[SP,X1] with X1 = 0"),
 ("a21", -7,  [sub_sp(8), 0xf84003e0],               "SP = 8 mod 16: LDUR X0,[SP]"),
]
out = sys.argv[1]
with open(os.path.join(out, "probes.tsv"), "w") as t:
    for name, want, words, what in P:
        open(os.path.join(out, name), "wb").write(gen_prog.elf(words + EXIT))
        t.write(f"{name}\t{want}\t{what}\n")
