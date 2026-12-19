#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""The closed example of slice/src/Example.antt, run for real.

usage: gen_example.py WORKDIR CODE.txt [--seed S] [--count N] [--answer]
--answer: CODE.txt is `answer_code` of slice/src/ExampleConstant.antt, the function that returns the constant ANSWER.
CODE.txt is what `antt nf src/Example.antt example_code` printed: the instruction words of the function that
`example_implements` speaks about. They are put, unchanged, where the example's seat says: the file is loaded at
0x400000 (example_base), the function is 4096 bytes in (example_start), the overflow routine 8192 (example_target).
Around it, and not part of the theorem: a start routine (much as src/Frame/Routines.antt `start`, written out here), a stub that puts two 64-bit arguments in X4 and X1, and a check after the return.
Exit status: 0 all right; 1 the 64-bit result is wrong; 2 X25 is not as before; 3 X29 is not as before;
4 X19..X21, X26 or X28 is not. `room` programs; `full` programs set the stack limit to the stack pointer and must reach the
overflow routine (BRK, SIGTRAP).
Variants: w00 the words as they are; m.. one word replaced (named below), each must fail somewhere;
n.. each word in turn replaced by NOP, for information: some words cannot matter to these programs.
"""
import os, random, re, shutil, struct, sys
M64 = 2**64 - 1
ANSWER = 0x1122334455667788
NOP = 0xd503201f
movz = lambda rd, v, h: 0xd2800000 + h * 0x200000 + v * 32 + rd
movk = lambda rd, v, h: 0xf2800000 + h * 0x200000 + v * 32 + rd
mov = lambda rd, rn: 0xaa0003e0 + rn * 65536 + rd
def const(rd, v): return [movz(rd, v & 65535, 0)] + [movk(rd, v >> 16 * h & 65535, h) for h in (1, 2, 3)]
addi = lambda rd, rn, i: 0x91000000 + i * 1024 + rn * 32 + rd
subi = lambda rd, rn, i: 0xd1000000 + i * 1024 + rn * 32 + rd
cmp = lambda rn, rm: 0xeb00001f + rm * 65536 + rn * 32
bcond = lambda c, over: 0x54000000 + over * 32 + c
b = lambda over: 0x14000000 + over
FUNC, OVER, HEAD = 4096 // 4, 8192 // 4, 120 // 4
SAVED = [(19, 0x1111), (20, 0x2222), (21, 0x3333)]

def words(code, a, bb, want, full):
    w = [movz(0, 16, 2), movz(1, 16, 1), movz(2, 3, 0), movz(3, 34, 0), 0x92800004, movz(5, 0, 0), movz(8, 222, 0),
         0xd4000001, addi(26, 0, 2056), addi(26, 26, 2056), movz(9, 16, 1), 0x8b090019, subi(28, 25, 2048),
         subi(28, 28, 2048), addi(25, 28, 0), movz(29, 0x7777, 0)]
    w += [movz(r, v, 0) for r, v in SAVED]
    if full: w += [addi(26, 25, 0)]
    w += [mov(22, 25), mov(23, 26), mov(24, 28)]          # X22..X24: the function's code does not name them
    w += const(4, a) + const(1, bb)
    w += [subi(25, 25, 8), 0x10000000 + 3 * 32 + 16, 0xf9000330]   # ADR X16, the word after the B; STR X16, [X25]
    w += [b(FUNC - (HEAD + len(w)))]                       # to the function
    tests = [(const(9, want) + [cmp(0, 9)], 1), ([cmp(25, 22)], 2), ([movz(9, 0x7777, 0), cmp(29, 9)], 3),
             ([cmp(26, 23)], 4), ([cmp(28, 24)], 4)] + [([movz(9, v, 0), cmp(r, 9)], 4) for r, v in SAVED]
    for t, status in tests:
        w += t + [bcond(0, 4), movz(0, status, 0), movz(8, 94, 0), 0xd4000001]
    w += [movz(0, 0, 0), movz(8, 94, 0), 0xd4000001]
    assert HEAD + len(w) <= FUNC and FUNC + len(code) <= OVER
    w += [0] * (FUNC - HEAD - len(w)) + code
    return w + [0] * (OVER - HEAD - len(w)) + [0xd4200000]

def elf(ws):
    code = b"".join(struct.pack("<I", x) for x in ws)
    eh = b"\x7fELF" + bytes([2, 1, 1, 0]) + bytes(8) + struct.pack("<HHIQQQIHHHHHH", 2, 183, 1, 0x400000 + 120, 64, 0, 0, 64, 56, 1, 0, 0, 0)
    ph = struct.pack("<IIQQQQQQ", 1, 5, 0, 0x400000, 0x400000, 120 + len(code), 120 + len(code), 0x10000)
    return eh + ph + code

def main():
    a = sys.argv[1:]; work = a[0]; text = open(a[1]).read()
    opt = lambda k, d: int(a[a.index(k) + 1]) if k in a else d
    line = [l for l in text.splitlines() if "∷" in l and "note" not in l]; assert len(line) == 1
    code = [int(x) for x in re.findall(r"\d+", line[0])]; assert line[0].strip().rstrip(")").endswith("[]")
    r = random.Random(opt("--seed", 1)); count = opt("--count", 40)
    pairs = [(0, 0), (M64, 1), (M64, M64), (1, 2**63), (2**63, 2**63)] + [(r.getrandbits(64), r.getrandbits(64)) for _ in range(count - 5)]
    # index of a word of the code, its new value, what it means
    at = {v: i for i, v in enumerate(code)}
    def one(old, new, what): assert code.count(old) == 1, what; return (code.index(old), new, what)
    answer = "--answer" in a; leave = len(code) - 5
    result = (lambda x, y: ANSWER) if answer else (lambda x, y: (x + y & M64) ^ x)
    ret = leave - 2
    own = [(leave - 4 + h, NOP, f"the constant: its quarter {h} is left out") for h in range(4)] if answer else [
           (ret + 1, code[ret + 1] + 1, "returning: the result goes to X1, not X0"),
           one(0x8b030042, 0xcb030042, "the first statement: SUB, not ADD"),
           one(0xca030042, 0xaa030042, "the second statement: ORR, not EOR"),
           one(0xf9001624, 0xf9001224, "spills: the first argument in the second one's slot")]
    mut = own + [
           (6, code[6] + 8 * 1024, "opening: the frame pointer is 8 too high"),
           (leave, code[leave] + 8 * 1024, "leaving: the return address is read 8 too high"),
           (leave + 1, NOP, "leaving: the caller's frame pointer is not restored"),
           (3, NOP, "opening: the stack check does not branch")]
    variants = [("w00", None, None, "no change")] + [(f"m{k:02d}", i, v, what) for k, (i, v, what) in enumerate(mut)]
    variants += [(f"n{i:02d}", i, NOP, f"word {i} ({x:08x}) is NOP") for i, x in enumerate(code)]
    shutil.rmtree(os.path.join(work, "elf"), ignore_errors=True); os.makedirs(os.path.join(work, "elf"))
    with open(os.path.join(work, "elf/manifest.tsv"), "w") as mf, open(os.path.join(work, "elf/mutants.tsv"), "w") as tf:
        for name, i, v, what in variants:
            tf.write(f"{name}\t{what}\n"); ws = list(code)
            if i is not None: ws[i] = v
            some = pairs if name[0] in "wm" else pairs[5:8]
            for k, (x, y) in enumerate(some):
                open(os.path.join(work, f"elf/{name}_{k}"), "wb").write(elf(words(ws, x, y, result(x, y), False)))
                mf.write(f"{name}_{k}\t0\troom\n")
            open(os.path.join(work, f"elf/{name}_full"), "wb").write(elf(words(ws, 1, 2, result(1, 2), True)))
            mf.write(f"{name}_full\t-5\tfull\n")
    print(f"{len(code)} words; {len(variants)} variants; {len(pairs)} pairs of arguments; code sha256", end=" ")
    import hashlib; print(hashlib.sha256(b"".join(struct.pack("<I", x) for x in code)).hexdigest())

if __name__ == "__main__":
    main()
