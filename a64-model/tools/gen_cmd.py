#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""Random commands of the word-language fragment (src/Lang) -> code and expected memory from AnTT -> ELF files.

usage: gen_cmd.py WORKDIR [--seed S] [--count N]
`antt nf` gives, for each command c: command_code c (the instruction words) and the 8-byte cells of
`after P c init` (the meaning of c on the initial data), where `init` is the data segment's content.
The ELF sets X29 = P, runs the code, and writes the data area to standard output.
Text at 0x400000 (R+X), data at 0x500000 (R+W, 2048 bytes from the file). Frame pointer P = 0x500400.
"""
import json, os, random, struct, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
MODEL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = "/path/to/build/rattle/src/antt/lib"
TEXT, DATA, P, AREA = 0x4000b0, 0x500000, 0x500400, 0x800
OPS = ["add", "sub", "mul", "and", "or", "xor"]
WIDTHS = ["Bits8", "Bits16", "Bits32", "Bits64"]

def addr(r, depth):
    """a word whose value is an address inside the data area (with room for 8 bytes)"""
    k = r.random()
    if k < 0.4: return f"below {r.randint(0, 0x400)}", 1
    if k < 0.8 or depth == 0: return f"above {r.randint(0, 0x3f8)}", 1
    w, h = word(r, depth - 1)          # data-dependent: P - 0x400 + (w and 0x7f8)
    return f"binary add (below 1024) (binary and ({w}) (number 2040))", max(1, 1 + max(h, 2))

def word(r, depth):
    k = r.random()
    if depth == 0 or k < 0.2:
        return f"number {r.choice([0, 1, (1 << 64) - 1, r.getrandbits(64), r.getrandbits(16), (1 << 64) + r.getrandbits(40)])}", 1
    if k < 0.5:
        a, h = addr(r, depth - 1)
        return f"load {r.choice(WIDTHS)} ({a})", h
    if k < 0.56:
        return addr(r, depth - 1)
    a, ha = word(r, depth - 1); b, hb = word(r, depth - 1)
    return f"binary {r.choice(OPS)} ({a}) ({b})", max(ha, 1 + hb)

def command(r):
    n = r.randint(1, 5)
    cs = []
    for _ in range(n):
        while True:
            (to, ht), (v, hv) = addr(r, 2), word(r, r.randint(1, 4))
            if ht <= 15 and hv <= 14: break
        cs.append(f"store {r.choice(WIDTHS)} ({to}) ({v})")
    if r.random() < 0.2: cs.insert(r.randrange(len(cs) + 1), "skip")
    t = cs[-1]
    for c in reversed(cs[:-1]):
        t = f"then ({c}) ({t})" if r.random() < 0.7 else f"then ({c}) ({t})"
    return t, n

def elf(words, data):
    pre = [0xd280801d, 0xf2a00a1d]                      # movz x29, #0x400; movk x29, #0x50, lsl #16
    post = [0xd2800020, 0xd2a00a01, 0xd2810002, 0xd2800808, 0xd4000001,   # write(1, 0x500000, 0x800)
            0xd2800000, 0xd2800ba8, 0xd4000001]                           # exit(0)
    code = b"".join(struct.pack("<I", w) for w in pre + words + post)
    off = 64 + 2 * 56
    eh = b"\x7fELF" + bytes([2, 1, 1, 0]) + bytes(8) + struct.pack("<HHIQQQIHHHHHH", 2, 183, 1, TEXT, 64, 0, 0, 64, 56, 2, 0, 0, 0)
    ph = struct.pack("<IIQQQQQQ", 1, 5, 0, 0x400000, 0x400000, off + len(code), off + len(code), 0x10000)
    ph += struct.pack("<IIQQQQQQ", 1, 6, 0x10000, DATA, DATA, AREA, AREA, 0x10000)
    body = eh + ph + code
    assert len(body) <= 0x10000
    return body + bytes(0x10000 - len(body)) + data

def nf(work, name):
    p = subprocess.run(["antt", "nf", "--whole", "--step-limit", "40000000000", os.path.join(work, "antt/src/T.antt"), name],
                       capture_output=True, text=True, cwd=os.path.join(work, "antt"))
    if p.returncode != 0:
        raise SystemExit(p.stdout[-3000:] + p.stderr[-3000:])
    return "\n".join(l for l in p.stdout.splitlines() if "note:" not in l)

def main():
    from gen_tests import parse_lists
    a = sys.argv[1:]
    work = a[0]
    seed = int(a[a.index("--seed") + 1]) if "--seed" in a else 1
    count = int(a[a.index("--count") + 1]) if "--count" in a else 300
    r = random.Random(seed)
    data = bytes(r.getrandbits(8) for _ in range(AREA))
    init = struct.unpack(f"<{AREA // 4}I", data)
    cmds = [command(r) for _ in range(count)]
    os.makedirs(os.path.join(work, "antt/src"), exist_ok=True)
    os.makedirs(os.path.join(work, "elf"), exist_ok=True)
    import project; project.write(os.path.join(work, "antt/antt-project.json"), "G")
    open(os.path.join(work, "antt/src/Lib.antt"), "w").write("pub mod T\n")
    with open(os.path.join(work, "antt/src/T.antt"), "w") as f:
        f.write("from A64.Expr use add, and, mul, or, sub, xor\nfrom A64.Harness use cells_of, image\n"
                "from A64.Lang.Code use command_code\n"
                "from A64.Lang.Words use Command, above, after, below, binary, load, number, skip, store, then\n"
                "from A64.Small.Instructions use Bits16, Bits32, Bits64, Bits8\n"
                "from Prim.Native.Nat use ℕ\nfrom std.List use List, [], ◌∷◌\n\n")
        f.write(f"init : ℕ → ℕ\ninit = image {DATA} [ {', '.join(map(str, init))} ]\n\n")
        for i, (c, _) in enumerate(cmds):
            f.write(f"c{i} : Command\nc{i} = {c}\n\n")
        f.write("pub code : List (List ℕ)\ncode =\n    [ " + "\n    , ".join(f"command_code c{i}" for i in range(count)) + "\n    ]\n\n")
        f.write("pub mems : List (List ℕ)\nmems =\n    [ " + "\n    , ".join(
            f"cells_of (after {P} c{i} init) {DATA} {AREA // 8}" for i in range(count)) + "\n    ]\n")
    code = parse_lists(nf(work, "code"))
    mems = parse_lists(nf(work, "mems"))
    assert len(code) == count and len(mems) == count, (len(code), len(mems))
    changed = 0
    with open(os.path.join(work, "elf/manifest.tsv"), "w") as mf:
        for i, (ws, m) in enumerate(zip(code, mems)):
            assert len(m) == AREA // 8
            want = b"".join(struct.pack("<Q", v) for v in m)
            changed += want != data
            open(os.path.join(work, f"elf/p{i}"), "wb").write(elf(ws, data))
            mf.write(f"p{i}\t{want.hex()}\n")
    print(f"commands: {count}  stores: {sum(n for _, n in cmds)}  instruction words emitted by AnTT: {sum(map(len, code))}  "
          f"commands whose meaning changes memory: {changed}")

if __name__ == "__main__":
    main()
