#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""The chosen population count for general registers: a 9-instruction integer sequence (plus four constants),
all inside the model's subset. This script only TESTS it: for N values the model's result (antt nf of
Harness.outcome), Python's bit count and (on the ARM machine, with vm_run_prog.py) the hardware's must agree.
usage: popcount_check.py WORKDIR [--seed S] [--count N]"""
import json, os, random, struct, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_prog as g
from gen_tests import parse_lists

def lsr(base, rd, rn, rm, n): return base | 1 << 22 | rm << 16 | n << 10 | rn << 5 | rd
def reg(base, rd, rn, rm): return base | rm << 16 | rn << 5 | rd
AND, ORR, ADD, SUB = 0x8a000000, 0xaa000000, 0x8b000000, 0xcb000000
SEQ = (g.const(4, 0x5555555555555555) + g.const(5, 0x3333333333333333) + g.const(6, 0x0f0f0f0f0f0f0f0f)
       + g.const(7, 0x0101010101010101) + [
    lsr(AND, 2, 4, 1, 1),        # x2 = (x1 >> 1) & 0x55..
    reg(SUB, 1, 1, 2),           # x1 = x1 - x2
    reg(AND, 2, 1, 5),           # x2 = x1 & 0x33..
    lsr(AND, 3, 5, 1, 2),        # x3 = (x1 >> 2) & 0x33..
    reg(ADD, 1, 2, 3),           # x1 = x2 + x3
    lsr(ADD, 1, 1, 1, 4),        # x1 = x1 + (x1 >> 4)
    reg(AND, 1, 1, 6),           # x1 = x1 & 0x0f..
    reg(0x9b007c00, 1, 1, 7),    # x1 = x1 * 0x0101..
    lsr(ORR, 1, 31, 1, 56)])     # x1 = x1 >> 56

def main():
    a = sys.argv[1:]
    work = a[0]
    seed = int(a[a.index("--seed") + 1]) if "--seed" in a else 1
    count = int(a[a.index("--count") + 1]) if "--count" in a else 300
    r = random.Random(seed)
    vals = [0, 1, g.M - 1, 1 << 63, 0x5555555555555555, 0xaaaaaaaaaaaaaaaa] + [1 << k for k in range(64)] + [g.M - 1 - (1 << k) for k in range(64)]
    while len(vals) < count:
        vals.append(r.getrandbits(64) & r.getrandbits(64) if r.random() < 0.3 else r.getrandbits(r.randint(1, 64)))
    progs = [g.const(1, v) + [g.movz(9, g.DATA >> 16, 1)] + SEQ for v in vals]
    os.makedirs(os.path.join(work, "antt/src"), exist_ok=True)
    os.makedirs(os.path.join(work, "elf"), exist_ok=True)
    import project; project.write(os.path.join(work, "antt/antt-project.json"), "G")
    open(os.path.join(work, "antt/src/Lib.antt"), "w").write("pub mod T\n")
    with open(os.path.join(work, "antt/src/T.antt"), "w") as f:
        f.write("from A64.Harness use outcome\nfrom Prim.Native.Nat use ℕ\nfrom std.List use List, [], ◌∷◌\n\n")
        f.write("pub outs : List (List ℕ)\nouts =\n    [ " + "\n    , ".join(
            f"outcome {g.TEXT} [ {', '.join(map(str, ws))} ] {g.TEXT + 4 * len(ws)} {g.DATA} {g.CELLS}" for ws in progs) + "\n    ]\n")
    p = subprocess.run(["antt", "nf", "--whole", "--step-limit", "40000000000", os.path.join(work, "antt/src/T.antt"), "outs"],
                       capture_output=True, text=True, cwd=os.path.join(work, "antt"))
    if p.returncode != 0:
        raise SystemExit(p.stdout[-3000:] + p.stderr[-3000:])
    outs = parse_lists("\n".join(l for l in p.stdout.splitlines() if "note:" not in l))
    assert len(outs) == len(vals)
    with open(os.path.join(work, "elf/manifest.tsv"), "w") as mf:
        for i, (v, ws, o) in enumerate(zip(vals, progs, outs)):
            assert len(o) == 8 + g.CELLS and o[0] == bin(v).count("1"), (i, hex(v), o[:1])
            want = b"".join(struct.pack("<Q", x) for x in o[8:] + o[:8])
            open(os.path.join(work, f"elf/p{i}"), "wb").write(g.elf(ws + g.epilogue()))
            mf.write(f"p{i}\t{want.hex()}\n")
    print(f"values: {len(vals)}  the model's X1 after the sequence == Python's bit count on all of them; sequence: {len(SEQ)} words")

main()
