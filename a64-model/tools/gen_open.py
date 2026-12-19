#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""The opening of src/Frame/Open.antt (the first part of a prologue for upstream's frame plan, with X25 in the
place of upstream's stack pointer), run for real.

usage: gen_open.py WORKDIR [--seed S] [--count N]
Each program sets X25 = TOP inside the data area (TOP - 8 is 0 or 8 modulo 16, both occur), X26 = a limit,
X8 = a value, and runs `opening size quads over`. Where the theorem `opening_runs` applies (the limit is not
above TOP - (size + 8)) the next words store X29, X25, X8 and X26 at the thread pointer and skip the overflow
routine; where `opening_overflows` applies the routine at the CBZ's target stores X25 and X29 in two other
places. The expected data area is computed here from what the two theorems say (`opened`, `Opened`).
Every instruction word comes from AnTT (`antt nf`), none is written here by hand except the frame of gen_up.elf.
Variants: o00 is src as it is and must pass everything; o01.. each change one piece of text in a copy of
src/Frame/Open.antt and must fail (negative control). vm_run_mut.py counts.
"""
import json, os, random, shutil, struct, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_up
from gen_tests import parse_lists
HERE = os.path.dirname(os.path.abspath(__file__)); MODEL = os.path.dirname(HERE)
TEXT, IMAGE, DATA, P, THREAD, AREA = gen_up.TEXT, gen_up.IMAGE, gen_up.DATA, gen_up.P, gen_up.THREAD, gen_up.AREA
QUADS = (TEXT - IMAGE) // 4 + 5 + 3          # the frame's five words, then three of the caller
VARIANTS = [
    ("o00", None, None, "no change"),
    ("o01", "enc_cset 16 11", "enc_cset 16 10", "the stack check is inverted"),
    ("o02", "enc_store Bits64 0 17 1, enc_store Bits64 8 17 0", "enc_store Bits64 0 17 0, enc_store Bits64 8 17 1", "the image's address and the result's address in each other's place"),
    ("o03", "enc_adr_back 0 (quads + 8)", "enc_adr_back 0 (quads + 7)", "the ADR is one word off"),
    ("o04", "enc_addi 25 0 0", "enc_addi 25 16 0", "the stack pointer is not lowered by the frame's size"),
    ("o05", "enc_cmp 0 26", "enc_cmp 26 0", "the comparison is the other way round"),
    ("o06", "enc_subi 0 25 (size + 8), enc_cmp", "enc_subi 0 25 (size + 0), enc_cmp", "the new stack pointer is 8 too high"),
    ("o07", "enc_subi 16 25 8, enc_store Bits64 29 16 0", "enc_subi 16 25 8, enc_store Bits64 29 16 1", "the caller's frame pointer is saved 8 too high"),
]

def program(top, size, back):
    """back: X26 = X25 - back"""
    st = lambda rt, i: f"enc_store Bits64 {rt} 28 {i}"
    main = [f"enc_addi 25 29 {top - P}", f"enc_subi 26 25 {back}", "enc_addi 8 28 123"]
    passed = [st(29, 0), st(25, 1), st(8, 2), st(26, 3), "enc_b 3"]
    overflow = [st(25, 4), st(29, 5)]
    return f"[ {', '.join(main)} ] ++ (opening {size} {QUADS} {len(passed) + 12 - 3} ++ [ {', '.join(passed + overflow)} ])"

def expected(top, size, back, data):
    out = bytearray(data)
    def put(a, v): out[a - DATA:a - DATA + 8] = struct.pack("<Q", v)
    limit = top - back
    if limit <= top - (size + 8):                       # opening_runs
        put(top - 8, P); put(top - 16, IMAGE); put(top - 24, THREAD + 123)
        for i, v in enumerate([top - 8, top - 8 - size, THREAD + 123, limit]): put(THREAD + 8 * i, v)
        return bytes(out), True
    put(THREAD + 32, top); put(THREAD + 40, P)           # opening_overflows
    return bytes(out), False

def main():
    a = sys.argv[1:]; work = a[0]
    seed = int(a[a.index("--seed") + 1]) if "--seed" in a else 1
    count = int(a[a.index("--count") + 1]) if "--count" in a else 60
    r = random.Random(seed)
    os.makedirs(os.path.join(work, "elf"), exist_ok=True)
    data = bytes(r.getrandbits(8) for _ in range(AREA))
    cases = []
    for i in range(count):
        top = P + 8 * r.randint(1, 40)
        size = 8 * r.randint(0, (top - 8 - DATA) // 8 - 1)
        if size + 8 >= 4096: size = 0
        if i % 3 == 2: back = size + 8 - r.choice([1, 8, 16, size + 8])        # no room (the limit is above)
        else: back = size + 8 + r.choice([0, 0, 8, 200, 1000])                  # room (0: exactly at the limit)
        cases.append((top, size, max(back, 0)))
    proj = json.load(open(os.path.join(MODEL, "antt-project.json")))
    for name, old, new, what in VARIANTS:
        m = os.path.join(work, "models", name); shutil.rmtree(m, ignore_errors=True); os.makedirs(m)
        shutil.copytree(os.path.join(MODEL, "src"), os.path.join(m, "src"))
        if old is not None:
            p = os.path.join(m, "src/Frame/Open.antt"); s = open(p).read()
            i = s.index("opening size quads over = ["); j = s.index("]", i)      # only the code's own text
            assert s[i:j].count(old) == 1, name
            open(p, "w").write(s[:i] + s[i:j].replace(old, new) + s[j:])
        d = os.path.join(work, "antt-" + name); os.makedirs(os.path.join(d, "src"), exist_ok=True)
        mounts = dict(proj["mounts"]); mounts["A64"] = m
        json.dump({"name": "G", "mounts": mounts, "native-extensions": proj["native-extensions"]},
                  open(os.path.join(d, "antt-project.json"), "w"))
        open(os.path.join(m, "antt-project.json"), "w").write(json.dumps(proj))
        open(os.path.join(d, "src/Lib.antt"), "w").write("pub mod T\n")
        with open(os.path.join(d, "src/T.antt"), "w") as f:
            f.write("from A64.Frame.Open use opening\nfrom A64.Up.Code use enc_addi, enc_b, enc_store, enc_subi\n"
                    "from Prim.Native.Nat use ℕ\nfrom Rattle.assembler.specs.Instructions use Bits64\n"
                    "from std.List use List, [], ◌++◌, ◌∷◌\n\n")
            f.write("pub code : List (List ℕ)\ncode =\n    [ " + "\n    , ".join(program(*c) for c in cases) + "\n    ]\n")
        p = subprocess.run(["antt", "nf", "--whole", os.path.join(d, "src/T.antt"), "code"], capture_output=True, text=True, cwd=d)
        if p.returncode != 0: raise SystemExit(p.stdout[-3000:] + p.stderr[-3000:])
        code = parse_lists("\n".join(l for l in p.stdout.splitlines() if "note:" not in l))
        assert len(code) == len(cases) and all(len(c) == 22 for c in code)
        room = 0
        with open(os.path.join(work, "elf/manifest.tsv"), "a") as mf:
            for i, (ws, c) in enumerate(zip(code, cases)):
                want, ran = expected(*c, data); room += ran
                open(os.path.join(work, f"elf/{name}_{i}"), "wb").write(gen_up.elf(ws, data))
                mf.write(f"{name}_{i}\t{want.hex()}\n")
        odd = sum(1 for c in cases if (c[0] - 8) % 16)
        print(f"{name}  {what}: {len(code)} programs ({room} with room, {len(code) - room} without; the frame pointer is not a multiple of 16 in {odd}), sizes {min(c[1] for c in cases)}..{max(c[1] for c in cases)}")
    with open(os.path.join(work, "elf/mutants.tsv"), "w") as f:
        for name, old, new, what in VARIANTS: f.write(f"{name}\t{what}\n")

if __name__ == "__main__":
    main()
