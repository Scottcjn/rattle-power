#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""A whole call under the slice's convention (X25 upstream's stack pointer), run for real: `calling`, then in
the callee `opening`, `spills`, `receiving` for one of the six arguments, a body, `leaving`, and back (src/Frame/Open.antt, src/Frame/Rest.antt).

usage: gen_conv.py WORKDIR [--seed S] [--count N]
The caller sets X25 = TOP in the data area, X26 = a limit with room, six argument registers, X0 = the callee's
address, and runs `calling depth`. The callee's body stores X29, X25, X8 and X16 at the thread pointer and then
changes X16 again (X16 held the return address at the call; `opening` and `receiving` overwrite it, so the
return address has to come from memory). After the return the caller stores X25 and X29.
The frame (return address, saved X29, image address, result address, six spilled registers) is in the data
area, which the program writes out. Expected: computed here from what `calling_runs`, `opening_runs`,
`spills_runs`, `receiving_runs` and `leaving_runs` say. Every instruction word comes from AnTT (`antt nf`) but the frame of
gen_up.elf. Variants: c00 is src as it is and must pass everything; c01.. change one piece of text in the code
definitions of a copy of src/Frame/Rest.antt and must fail (negative control). vm_run_mut.py counts.
"""
import json, os, random, shutil, struct, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_up
from gen_tests import parse_lists
HERE = os.path.dirname(os.path.abspath(__file__)); MODEL = os.path.dirname(HERE)
TEXT, IMAGE, DATA, P, THREAD, AREA = gen_up.TEXT, gen_up.IMAGE, gen_up.DATA, gen_up.P, gen_up.THREAD, gen_up.AREA
F = 17                                        # the callee's first word, counted from the caller's first
QUADS = (TEXT - IMAGE) // 4 + 5 + F
RETURN = TEXT + 4 * (5 + 14)
VARIANTS = [
    ("c00", None, None, None, "no change"),
    ("c01", "spills =", "enc_store Bits64 1 17 4, enc_store Bits64 4 17 5", "enc_store Bits64 4 17 4, enc_store Bits64 1 17 5", "two argument registers spilled in each other's place"),
    ("c02", "spills =", "enc_subi 17 29 64", "enc_subi 17 29 56", "the spills are 8 bytes too high"),
    ("c03", "leaving =", "enc_addi 25 29 8, enc_load", "enc_addi 25 29 0, enc_load", "the return address is taken from the saved frame pointer's place"),
    ("c04", "leaving =", "enc_addi 25 25 8, enc_br", "enc_addi 25 25 0, enc_br", "the return address is not popped"),
    ("c05", "leaving =", "enc_load Bits64 29 29", "enc_load Bits64 29 25", "the frame pointer is reloaded from the return address's place"),
    ("c06", "leaving =", "enc_load Bits64 16 25", "enc_load Bits64 17 25", "the return address is not loaded into X16"),
    ("c07", "calling depth =", "enc_adr 16 3", "enc_adr 16 4", "the return address is one word too far"),
    ("c08", "calling depth =", "enc_subi 25 25 8", "enc_subi 25 25 16", "the call lowers the stack pointer by 16"),
    ("c09", "calling depth =", "enc_subi 8 29 depth", "enc_addi 8 29 depth", "the result's address is above the frame pointer"),
    ("c10", "calling depth =", "enc_store Bits64 16 25 0", "enc_store Bits64 16 25 1", "the return address is stored 8 too high"),
    ("c11", "receiving index depth =", "enc_subi 17 29 (24 + 8 * index)", "enc_subi 17 29 (32 + 8 * index)", "the argument is taken from the next spare word"),
    ("c12", "receiving index depth =", "enc_store Bits64 16 17 0", "enc_store Bits64 16 17 1", "the argument is stored 8 above its home"),
]

def program(top, size, back, depth, index, home):
    st = lambda rt, i: f"enc_store Bits64 {rt} 28 {i}"
    main = ([f"enc_addi 25 29 {top - P}", f"enc_subi 26 25 {back}"] + [f"enc_addi {i} 28 {100 + i}" for i in range(1, 7)]
            + [f"enc_adr 0 {F - 8}"])
    after = [st(25, 8), st(29, 9), "enc_b 35"]
    body = [st(29, 0), st(25, 1), st(8, 2), st(16, 3), "enc_addi 16 29 0"]
    assert len(main) + 5 + len(after) == F
    return (f"[ {', '.join(main)} ] ++ (calling {depth} ++ ([ {', '.join(after)} ] ++ (opening {size} {QUADS} 30 ++ (spills ++ (receiving {index} {home} ++ "
            f"([ {', '.join(body)} ] ++ (leaving ++ [ {st(25, 11)} ])))))))")

def expected(top, size, back, depth, index, home, data):
    out = bytearray(data)
    def put(a, v): out[a - DATA:a - DATA + 8] = struct.pack("<Q", v)
    put(top - 8, RETURN)                                         # calling
    fp = top - 16
    put(fp, P); put(fp - 8, IMAGE); put(fp - 16, P - depth)      # opening
    for i, reg in enumerate([4, 1, 2, 3, 5, 6]): put(fp - 24 - 8 * i, THREAD + 100 + reg)   # spills
    put(fp - home, THREAD + 100 + [4, 1, 2, 3, 5, 6][index])                     # receiving
    for i, v in [(0, fp), (1, fp - size), (2, P - depth), (3, THREAD + 100 + [4, 1, 2, 3, 5, 6][index]), (8, top), (9, P)]: put(THREAD + 8 * i, v)
    return bytes(out)

def main():
    a = sys.argv[1:]; work = a[0]
    seed = int(a[a.index("--seed") + 1]) if "--seed" in a else 1
    count = int(a[a.index("--count") + 1]) if "--count" in a else 40
    r = random.Random(seed)
    os.makedirs(os.path.join(work, "elf"), exist_ok=True)
    data = bytes(r.getrandbits(8) for _ in range(AREA))
    cases = []
    for i in range(count):
        top = P + 8 * r.randint(2, 40)
        size = 8 * r.randint(11, (top - 16 - DATA) // 8 - 1)
        cases.append((top, size, size + 16 + r.choice([0, 8, 200]), 8 * r.randint(0, 120), r.randint(0, 5), 8 * r.randint(9, size // 8)))
    proj = json.load(open(os.path.join(MODEL, "antt-project.json")))
    for name, block, old, new, what in VARIANTS:
        m = os.path.join(work, "models", name); shutil.rmtree(m, ignore_errors=True); os.makedirs(m)
        shutil.copytree(os.path.join(MODEL, "src"), os.path.join(m, "src"))
        open(os.path.join(m, "antt-project.json"), "w").write(json.dumps(proj))
        if old is not None:
            p = os.path.join(m, "src/Frame/Rest.antt"); s = open(p).read()
            i = s.index("\n" + block); j = s.index("]", i)             # only the code's own text
            text = " ".join(s[i:j].split())                             # whatever the layout
            assert text.count(old) == 1, name
            open(p, "w").write(s[:i] + "\n" + text.replace(old, new) + " " + s[j:])
        d = os.path.join(work, "antt-" + name); os.makedirs(os.path.join(d, "src"), exist_ok=True)
        mounts = dict(proj["mounts"]); mounts["A64"] = m
        json.dump({"name": "G", "mounts": mounts, "native-extensions": proj["native-extensions"]},
                  open(os.path.join(d, "antt-project.json"), "w"))
        open(os.path.join(d, "src/Lib.antt"), "w").write("pub mod T\n")
        with open(os.path.join(d, "src/T.antt"), "w") as f:
            f.write("from A64.Frame.Open use opening\nfrom A64.Frame.Rest use calling, enc_adr, leaving, receiving, spills\n"
                    "from A64.Up.Code use enc_addi, enc_b, enc_store, enc_subi\n"
                    "from Prim.Native.Nat use ℕ\nfrom Rattle.assembler.specs.Instructions use Bits64\n"
                    "from std.List use List, [], ◌++◌, ◌∷◌\n\n")
            f.write("pub code : List (List ℕ)\ncode =\n    [ " + "\n    , ".join(program(*c) for c in cases) + "\n    ]\n")
        p = subprocess.run(["antt", "nf", "--whole", os.path.join(d, "src/T.antt"), "code"], capture_output=True, text=True, cwd=d)
        if p.returncode != 0: raise SystemExit(p.stdout[-3000:] + p.stderr[-3000:])
        code = parse_lists("\n".join(l for l in p.stdout.splitlines() if "note:" not in l))
        assert len(code) == len(cases) and all(len(c) == 51 for c in code), [len(c) for c in code][:3]
        with open(os.path.join(work, "elf/manifest.tsv"), "a") as mf:
            for i, (ws, c) in enumerate(zip(code, cases)):
                open(os.path.join(work, f"elf/{name}_{i}"), "wb").write(gen_up.elf(ws, data))
                mf.write(f"{name}_{i}\t{expected(*c, data).hex()}\n")
        odd = sum(1 for c in cases if (c[0] - 16) % 16)
        print(f"{name}  {what}: {len(code)} programs (the callee's frame pointer is not a multiple of 16 in {odd}), frame sizes {min(c[1] for c in cases)}..{max(c[1] for c in cases)}")
    with open(os.path.join(work, "elf/mutants.tsv"), "w") as f:
        for name, block, old, new, what in VARIANTS: f.write(f"{name}\t{what}\n")

if __name__ == "__main__":
    main()
