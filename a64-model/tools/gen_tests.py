#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""Random expressions -> an AnTT module that compiles and evaluates them -> static aarch64 ELF files.

usage: gen_tests.py WORKDIR [--seed S] [--count N]
1. writes WORKDIR/antt/src/T.antt with the expressions, `code` (compile_top of each) and `vals` (eval at each input)
2. runs `antt nf` on both: the instruction words and the expected values come from AnTT, not from this script
3. checks AnTT's values against this script's own evaluator (a cross-check of the evaluator's meaning)
4. writes WORKDIR/elf/t<i> (input: 8 bytes from standard input) and, for the first 100, t<i>a (input: argc),
   and WORKDIR/elf/manifest.tsv: name, kind, input, expected (hex)
The ELF bytes are written here by hand: one PT_LOAD segment, no sections, entry at the first instruction.
"""
import json, os, random, re, struct, subprocess, sys

MODEL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = "/path/to/build/rattle/src/antt/lib"
M = 1 << 64
OPS = ["add", "sub", "mul", "and", "or", "xor"]

def height(e):
    return 1 if e[0] in ("const", "var") else max(height(e[2]), 1 + height(e[3]))

def size(e):
    return 4 if e[0] == "const" else 1 if e[0] == "var" else 1 + size(e[2]) + size(e[3])

def ev(e, x):
    if e[0] == "const": return e[1] % M
    if e[0] == "var": return x % M
    a, b = ev(e[2], x), ev(e[3], x)
    return {"add": (a + b) % M, "sub": (a - b) % M, "mul": (a * b) % M, "and": a & b, "or": a | b, "xor": a ^ b}[e[1]]

def show(e):
    if e[0] == "const": return f"const {e[1]}"
    if e[0] == "var": return "var"
    return f"bin {e[1]} ({show(e[2])}) ({show(e[3])})"

EDGE = [0, 1, 2, 0xff, 0xffff, 0x10000, 0xffffffff, 0x100000000, 0x7fffffffffffffff, 0x8000000000000000,
        0xffffffffffffffff, 0xfffffffffffffffe, 0x0123456789abcdef, 0xffff0000ffff0000]

def rconst(r):
    k = r.random()
    if k < 0.3: return r.choice(EDGE)
    if k < 0.5: return r.getrandbits(r.choice([4, 8, 16, 17, 32, 33, 48]))
    if k < 0.53: return M + r.getrandbits(66)        # the evaluator and the compiler both reduce these
    return r.getrandbits(64)

def rexpr(r, depth):
    if depth == 0 or r.random() < 0.15:
        return ("var",) if r.random() < 0.45 else ("const", rconst(r))
    return ("bin", r.choice(OPS), rexpr(r, depth - 1), rexpr(r, depth - 1))

def chain(r, n, left):
    e = ("var",)
    for _ in range(n):
        leaf = ("var",) if r.random() < 0.5 else ("const", rconst(r))
        e = ("bin", r.choice(OPS), e, leaf) if left else ("bin", r.choice(OPS), leaf, e)
    return e

def elf(words, argc_input):
    pre = [0xf94003e0] if argc_input else [          # ldr x0, [sp]            (argc)
        0xd10043ff, 0xd2800000, 0x910003e1, 0xd2800102, 0xd28007e8, 0xd4000001,   # sub sp; read(0, sp, 8)
        0xf94003e0, 0x910043ff]                                                  # ldr x0, [sp]; add sp
    post = [0xf81f0fe0, 0xd2800020, 0x910003e1, 0xd2800102, 0xd2800808, 0xd4000001,  # push x0; write(1, sp, 8)
            0xf94003e0, 0xd2800ba8, 0xd4000001]                                      # ldr x0, [sp]; exit(x0)
    code = b"".join(struct.pack("<I", w) for w in pre + words + post)
    base, off = 0x400000, 64 + 56
    total = off + len(code)
    eh = b"\x7fELF" + bytes([2, 1, 1, 0]) + bytes(8) + struct.pack("<HHIQQQIHHHHHH", 2, 183, 1, base + off, 64, 0, 0, 64, 56, 1, 0, 0, 0)
    ph = struct.pack("<IIQQQQQQ", 1, 5, 0, base, base, total, total, 0x10000)
    return eh + ph + code

def nf(work, name):
    p = subprocess.run(["antt", "nf", "--whole", "--step-limit", "4000000000", os.path.join(work, "antt/src/T.antt"), name],
                       capture_output=True, text=True, cwd=os.path.join(work, "antt"))
    if p.returncode != 0:
        raise SystemExit(p.stdout[-3000:] + p.stderr[-3000:])
    body = "\n".join(l for l in p.stdout.splitlines() if "note:" not in l)
    return body

def parse_lists(body):
    """Normal form of a List (List ℕ): constructor applications; read numbers per inner list."""
    s = body.replace("std.List.", "").replace("Prim.Native.Nat.", "")
    toks = re.findall(r"\[\]|∷|\(|\)|\d+", s)
    # grammar: L ::= [] | item ∷ L ; item ::= ( inner ) | [] ; inner ::= [] | num ∷ inner
    pos = 0
    def inner():
        nonlocal pos
        xs = []
        while toks[pos] != "[]":
            xs.append(int(toks[pos])); pos += 1
            assert toks[pos] == "∷", toks[pos]; pos += 1
        pos += 1
        return xs
    res = []
    while pos < len(toks):
        if toks[pos] == "(":
            pos += 1; res.append(inner()); assert toks[pos] == ")"; pos += 1
        elif toks[pos] == "[]":
            pos += 1
            if pos >= len(toks): break
            res.append([])
        if pos < len(toks) and toks[pos] == "∷":
            pos += 1
    return res

def main():
    a = sys.argv[1:]
    work = a[0]
    seed = int(a[a.index("--seed") + 1]) if "--seed" in a else 1
    count = int(a[a.index("--count") + 1]) if "--count" in a else 1000
    r = random.Random(seed)
    exprs = [("var",), ("const", 0), ("const", M - 1), ("const", 0x0123456789abcdef)]
    for k in range(1, 60):
        exprs.append(chain(r, k * 4, True))             # long left chains: height 2
    for k in range(1, 15):
        exprs.append(chain(r, k, False))                # right chains up to height 15
    while len(exprs) < count:
        e = rexpr(r, r.randint(1, 7))
        if height(e) <= 15:
            exprs.append(e)
    inputs = [[r.choice(EDGE), r.getrandbits(64), r.getrandbits(64), r.getrandbits(r.choice([1, 8, 31, 32, 63]))] for _ in exprs]
    os.makedirs(os.path.join(work, "antt/src"), exist_ok=True)
    os.makedirs(os.path.join(work, "elf"), exist_ok=True)
    import project; project.write(os.path.join(work, "antt/antt-project.json"), "G")
    open(os.path.join(work, "antt/src/Lib.antt"), "w").write("pub mod T\n")
    with open(os.path.join(work, "antt/src/T.antt"), "w") as f:
        f.write("from A64.Compile use compile_top\nfrom A64.Expr use Expr, add, and, bin, const, eval, mul, or, sub, var, xor\n"
                "from Prim.Native.Nat use ℕ\nfrom std.List use List, [], ◌∷◌\n\n")
        f.write("pub code : List (List ℕ)\ncode =\n    [ " + "\n    , ".join(f"compile_top ({show(e)})" for e in exprs) + "\n    ]\n\n")
        f.write("pub vals : List (List ℕ)\nvals =\n    [ " + "\n    , ".join(
            "[ " + ", ".join(f"eval ({show(e)}) {x}" for x in xs) + " ]" for e, xs in zip(exprs, inputs)) + "\n    ]\n")
    code = parse_lists(nf(work, "code"))
    vals = parse_lists(nf(work, "vals"))
    assert len(code) == len(exprs) and len(vals) == len(exprs), (len(code), len(vals), len(exprs))
    words = 0
    with open(os.path.join(work, "elf/manifest.tsv"), "w") as mf:
        for i, (e, xs, ws, vs) in enumerate(zip(exprs, inputs, code, vals)):
            assert len(ws) == size(e) + 1, (i, len(ws), size(e))
            assert vs == [ev(e, x) for x in xs], f"expr {i}: AnTT eval {vs} differs from the script's evaluator"
            words += len(ws)
            open(os.path.join(work, f"elf/t{i}"), "wb").write(elf(ws, False))
            for x, v in zip(xs, vs):
                mf.write(f"t{i}\tstdin\t{x:016x}\t{v:016x}\n")
            if i < 100:
                open(os.path.join(work, f"elf/t{i}a"), "wb").write(elf(ws, True))
                for argc in (1, 2, 5):
                    mf.write(f"t{i}a\targc\t{argc:016x}\t{ev(e, argc):016x}\n")
    json.dump([show(e) for e in exprs], open(os.path.join(work, "exprs.json"), "w"))
    print(f"expressions: {len(exprs)}  instruction words emitted by AnTT: {words}  max height: {max(height(e) for e in exprs)}  "
          f"max size: {max(size(e) for e in exprs)}  AnTT eval == script eval on {4 * len(exprs)} (expr, input) pairs")

if __name__ == "__main__":
    main()
