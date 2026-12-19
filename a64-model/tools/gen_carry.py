#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""Real-machine test of the ADCS / SBCS statements of src/Up/Carry.antt (step_adcs, step_sbcs, long_sum,
long_difference).

usage: gen_carry.py WORKDIR [--seed S] [--count N]
Each program loads four random words xl, xh, yl, yh, then
  CMP X1, X1 (sets the carry flag, as SBCS wants before a subtraction); SBCS X5, X1, X3; SBCS X6, X2, X4; CSET X7, CS
  CMP XZR, X1 or CMP X1, X1 (carry flag clear when xl is not 0, else set: the carry-in c); ADCS X8, X1, X3;
  ADCS X9, X2, X4; CSET X10, CS
and stores X5 .. X10 to the data area, which it writes to standard output. What is expected is computed here from
the statements of the lemmas, with Python integers: the difference and the sum at 128 bits and the carries out.
The instruction words for ADCS and SBCS are those of `enc_adcs` / `enc_sbcs` (the same formula, written again
here); the other words are assembled by hand here and are not part of any proof.
"""
import os, random, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_up

def enc_adcs(rd, rn, rm): return 0xba000000 + rm * 0x10000 + rn * 32 + rd
def enc_sbcs(rd, rn, rm): return 0xfa000000 + rm * 0x10000 + rn * 32 + rd
def mov64(rd, v):
    ws = [0xd2800000 + ((v & 0xffff) << 5) + rd]                       # MOVZ
    for k in (1, 2, 3):
        ws.append(0xf2800000 + (k << 21) + (((v >> (16 * k)) & 0xffff) << 5) + rd)   # MOVK
    return ws
def cmp(rn, rm): return 0xeb00001f + rm * 0x10000 + rn * 32            # SUBS XZR, Xrn, Xrm
def cset_cs(rd): return 0x9a9f37e0 + rd                               # CSINC Xrd, XZR, XZR, CC
def store(rt, index): return 0xf9000000 + index * 1024 + 20 * 32 + rt  # STR Xrt, [X20, #8*index]

def main():
    a = sys.argv[1:]; work = a[0]
    seed = int(a[a.index("--seed") + 1]) if "--seed" in a else 1
    count = int(a[a.index("--count") + 1]) if "--count" in a else 200
    r = random.Random(seed); os.makedirs(os.path.join(work, "elf"), exist_ok=True)
    M = 1 << 64
    with open(os.path.join(work, "elf/manifest.tsv"), "w") as mf:
        for i in range(count):
            pick = lambda: r.choice([0, 1, M - 1, 1 << 63, r.getrandbits(64), r.getrandbits(64), r.getrandbits(8)])
            xl, xh, yl, yh = pick(), pick(), pick(), pick()
            if r.random() < 0.2: yh, yl = xh, r.choice([xl, (xl + 1) % M, (xl - 1) % M])
            x, y = xl + M * xh, yl + M * yh
            c = 1 if xl == 0 else 0                     # carry of 0 - xl (no borrow only when xl is 0)
            ws = mov64(1, xl) + mov64(2, xh) + mov64(3, yl) + mov64(4, yh) + mov64(20, gen_up.DATA)
            ws += [cmp(1, 1), enc_sbcs(5, 1, 3), enc_sbcs(6, 2, 4), cset_cs(7)]
            ws += [cmp(31, 1), enc_adcs(8, 1, 3), enc_adcs(9, 2, 4), cset_cs(10)]
            ws += [store(5 + k, k) for k in range(6)]
            d = (x - y) % (1 << 128); s = (x + y + c) % (1 << 128)
            want = [d % M, d >> 64, 1 if y <= x else 0, s % M, s >> 64, (x + y + c) >> 128]
            data = bytearray(gen_up.AREA); data[:48] = struct.pack("<6Q", *want)
            open(os.path.join(work, f"elf/c{i}"), "wb").write(gen_up.elf(ws, bytes(gen_up.AREA)))
            mf.write(f"c{i}\t{bytes(data).hex()}\n")
    print(f"programs: {count}  seed: {seed}")

if __name__ == "__main__":
    main()
