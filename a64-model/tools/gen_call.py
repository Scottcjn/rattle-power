#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""The whole call and return of src/Proc/Convention.antt (`runs_call`), run for real, with mutant controls.

usage: gen_call.py WORKDIR [--seed S] [--count N]
Each program: a caller that sets X25 (upstream's stack pointer) in the data area, X26 (the limit), six argument
registers and X0 = the callee's address, then `calling depth`, then `keeping kdepth` (the result word into the
caller's frame), then records X25, X29 and X0. The callee is `opening`, `spills`, `receiving index d`, the framed
code of a command c, `returning rdepth`, `leaving`. The command c computes the received argument plus a number
into the home at rdepth, and copies one spilled argument to a static item (so the image's address is used).
Expected memory: `after frame c (body_mem ...)`, the right side of `Returned.mem`, computed by `antt nf` from
upstream's own `after` and this folder's `body_mem`; then, in this script, the caller's `keeping` store and the
three recorded registers as `Returned` and `keeping_runs` say. Every instruction word but the ELF frame's comes
from AnTT. Variants: w00 is src as it is and must pass everything; the others change one piece of text in one
code definition of a copy of src and must fail (vm_run_mut.py counts). Expected memory is always computed from
the unchanged src.
"""
import json, os, random, shutil, struct, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_up
from gen_tests import parse_lists
gen_up.FRAMED = True                         # the ELF frame starts X27 as an address that is not the image
HERE = os.path.dirname(os.path.abspath(__file__)); MODEL = os.path.dirname(HERE)
TEXT, IMAGE, DATA, P, THREAD, AREA = gen_up.TEXT, gen_up.IMAGE, gen_up.DATA, gen_up.P, gen_up.THREAD, gen_up.AREA
F = 20                                        # the callee's first word, counted from the caller's first
QUADS = (TEXT - IMAGE) // 4 + 5 + F
RETURN = TEXT + 4 * (5 + 14)
ARGS = [4, 1, 2, 3, 5, 6]
R, W, FR = "src/Frame/Rest.antt", "src/Frame/Whole.antt", "src/Proc/Framed.antt"
VARIANTS = [
    ("w00", None, None, None, None, "no change"),
    ("w01", R, "spills =", "enc_store Bits64 1 17 4, enc_store Bits64 4 17 5", "enc_store Bits64 4 17 4, enc_store Bits64 1 17 5", "two argument registers spilled in each other's place"),
    ("w02", R, "leaving =", "enc_addi 25 29 8, enc_load", "enc_addi 25 29 0, enc_load", "the return address is taken from the saved frame pointer's place"),
    ("w03", R, "leaving =", "enc_addi 25 25 8, enc_br", "enc_addi 25 25 0, enc_br", "the return address is not popped"),
    ("w04", R, "leaving =", "enc_load Bits64 29 29", "enc_load Bits64 29 25", "the frame pointer is reloaded from the return address's place"),
    ("w05", R, "calling depth =", "enc_adr 16 3", "enc_adr 16 4", "the return address is one word too far"),
    ("w06", R, "calling depth =", "enc_subi 25 25 8", "enc_subi 25 25 16", "the call lowers the stack pointer by 16"),
    ("w07", R, "receiving index depth =", "enc_subi 17 29 (24 + 8 * index)", "enc_subi 17 29 (32 + 8 * index)", "the argument is taken from the next spare word"),
    ("w08", R, "receiving index depth =", "enc_store Bits64 16 17 0", "enc_store Bits64 16 17 1", "the argument is stored 8 above its home"),
    ("w09", W, "returning depth =", "enc_load Bits64 0 17", "enc_load Bits64 1 17", "the result word goes to X1"),
    ("w10", W, "returning depth =", "enc_subi 17 29 depth", "enc_subi 17 29 (depth + 8)", "the result word is taken 8 lower"),
    ("w11", W, "keeping depth =", "enc_store Bits64 0 17 0", "enc_store Bits64 0 17 1", "the caller keeps the result 8 too high"),
    ("w12", W, "keeping depth =", "enc_store Bits64 0 17 0", "enc_store Bits64 1 17 0", "the caller keeps X1"),
    ("w13", FR, "framed_code places c =", "enc_load Bits64 27 27", "enc_load Bits64 27 29", "the body loads the word at the frame pointer as the image"),
]

def case(r):
    top = P + 8 * r.randint(2, 40)                       # the caller's X25 at the call
    words = (top - 16 - DATA) // 8 - 1
    size = 8 * r.randint(11, words)
    d, rdepth = r.sample(range(9, size // 8 + 1), 2)
    return dict(top=top, size=size, back=size + 16 + r.choice([0, 8, 200]), depth=8 * r.randint(0, 120),
                index=r.randint(0, 5), d=8 * d, rdepth=8 * rdepth, kdepth=8 * r.randint(1, 100),
                v=r.getrandbits(64), spare=r.randint(0, 5), item=1700 + 8 * r.randint(0, 24))

def command(c):
    return (f"then (store Bits64 (below {c['rdepth']}) (binary add (load Bits64 (below {c['d']})) (number {c['v']}))) "
            f"(store Bits64 (address_of (static_item {c['item']})) (load Bits64 (below {24 + 8 * c['spare']})))")

def program(i, c):
    st = lambda rt, k: f"enc_store Bits64 {rt} 28 {k}"
    main = ([f"enc_addi 25 29 {c['top'] - P}", f"enc_subi 26 25 {c['back']}"] + [f"enc_addi {k} 28 {100 + k}" for k in range(1, 7)]
            + [f"enc_adr 0 {F - 8}"])
    assert len(main) + 5 + 2 + 4 == F
    callee = (f"opening {c['size']} {QUADS} 4 ++ (spills ++ (receiving {c['index']} {c['d']} ++ (framed_code places c{i} ++ "
              f"(returning {c['rdepth']} ++ leaving))))")
    return callee, (f"[ {', '.join(main)} ] ++ (calling {c['depth']} ++ (keeping {c['kdepth']} ++ "
                    f"([ {st(25, 8)}, {st(29, 9)}, {st(0, 10)}, enc_b (1 + len callee{i}) ] ++ callee{i})))")

def memory(c):
    a = ", ".join(str(THREAD + 100 + k) for k in ARGS)
    a = " ".join(str(THREAD + 100 + k) for k in ARGS)
    return (f"cells_of (after (frame {c['top'] - 16}) c{c['i']} (body_mem {c['top']} {RETURN} {P} {IMAGE} {P - c['depth']} {a} "
            f"{c['index']} {c['d']} init)) {DATA} {AREA // 8}")

HEAD = ("from A64.Frame.Open use opening\nfrom A64.Frame.Rest use calling, enc_adr, leaving, receiving, spills\n"
        "from A64.Frame.Whole use body_mem, keeping, returning\nfrom A64.Harness use cells_of, image\n"
        "from A64.Proc.Framed use framed_code\nfrom A64.Theorem use len\n"
        "from A64.Up.Code use enc_addi, enc_b, enc_store, enc_subi\n"
        "from Prim.Native.Nat use ℕ, ◌%◌, ◌+◌\nfrom Rattle.assembler.specs.Instructions use Bits64\n"
        "from RattleMini.Item use\n    Item, Places, descriptor_item, function_item, local_item, routine_item, static_item, table_item\n"
        "from RattleMini.Words use Command, add, address_of, below, binary, load, number, store, then\n"
        "from RattleMiniProof.Machine.Meaning use Frame, after\n"
        "from std.List use List, [], ◌++◌, ◌∷◌\nfrom std.Option use none, some\n\n"
        f"places : Places\nplaces (function_item c) = none\nplaces (descriptor_item c) = none\n"
        f"places (table_item c) = none\nplaces (static_item n) = some ({DATA - IMAGE} + n % {AREA - 16})\n"
        f"places (local_item n) = none\nplaces (routine_item c) = none\n\n"
        f"frame : ℕ → Frame\nframe pointer = record {{ pointer = pointer; image = {IMAGE}; thread = {THREAD}; places = places }}\n\n")

def run_nf(d, name):
    p = subprocess.run(["antt", "nf", "--whole", "--step-limit", "400000000000", os.path.join(d, "src/T.antt"), name],
                       capture_output=True, text=True, cwd=d)
    if p.returncode != 0: raise SystemExit(p.stdout[-3000:] + p.stderr[-3000:])
    return parse_lists("\n".join(l for l in p.stdout.splitlines() if "note:" not in l))

def main():
    a = sys.argv[1:]; work = a[0]
    seed = int(a[a.index("--seed") + 1]) if "--seed" in a else 1
    count = int(a[a.index("--count") + 1]) if "--count" in a else 40
    r = random.Random(seed)
    os.makedirs(os.path.join(work, "elf"), exist_ok=True)
    data = bytes(r.getrandbits(8) for _ in range(AREA))
    init = struct.unpack(f"<{AREA // 4}I", data)
    cases = [dict(case(r), i=i) for i in range(count)]
    proj = json.load(open(os.path.join(MODEL, "antt-project.json")))
    expected = None
    for name, file, block, old, new, what in VARIANTS:
        m = os.path.join(work, "models", name); shutil.rmtree(m, ignore_errors=True); os.makedirs(m)
        shutil.copytree(os.path.join(MODEL, "src"), os.path.join(m, "src"))
        open(os.path.join(m, "antt-project.json"), "w").write(json.dumps(proj))
        if old is not None:
            p = os.path.join(m, file); s = open(p).read()
            i = s.index("\n" + block); j = s.index("\n\n", i)          # only the definition's own text
            text = " ".join(s[i:j].split())
            assert text.count(old) == 1, name
            open(p, "w").write(s[:i] + "\n" + text.replace(old, new) + s[j:])
        d = os.path.join(work, "antt-" + name); os.makedirs(os.path.join(d, "src"), exist_ok=True)
        mounts = dict(proj["mounts"]); mounts["A64"] = m
        json.dump({"name": "G", "mounts": mounts, "native-extensions": proj["native-extensions"]},
                  open(os.path.join(d, "antt-project.json"), "w"))
        open(os.path.join(d, "src/Lib.antt"), "w").write("pub mod T\n")
        with open(os.path.join(d, "src/T.antt"), "w") as f:
            f.write(HEAD)
            f.write(f"init : ℕ → ℕ\ninit = image {DATA} [ {', '.join(map(str, init))} ]\n\n")
            for c in cases:
                callee, prog = program(c["i"], c)
                f.write(f"c{c['i']} : Command\nc{c['i']} = {command(c)}\n\ncallee{c['i']} : List ℕ\ncallee{c['i']} = {callee}\n\n"
                        f"prog{c['i']} : List ℕ\nprog{c['i']} = {prog}\n\n")
            f.write("pub code : List (List ℕ)\ncode =\n    [ " + "\n    , ".join(f"prog{c['i']}" for c in cases) + "\n    ]\n\n")
            f.write("pub mems : List (List ℕ)\nmems =\n    [ " + "\n    , ".join(memory(c) for c in cases) + "\n    ]\n")
        code = run_nf(d, "code")
        assert len(code) == count
        if expected is None:                   # from the unchanged src only
            mems = run_nf(d, "mems"); assert len(mems) == count and all(len(x) == AREA // 8 for x in mems)
            expected = []
            for c, cells in zip(cases, mems):
                out = bytearray(struct.pack(f"<{AREA // 8}Q", *cells))
                def put(at, v): out[at - DATA:at - DATA + 8] = struct.pack("<Q", v)
                x0 = cells[(c["top"] - 16 - c["rdepth"] - DATA) // 8]
                assert x0 == (THREAD + 100 + ARGS[c["index"]] + c["v"]) % 2 ** 64, "the result word is not the argument plus v"
                put(P - c["kdepth"], x0)                                   # keeping
                put(THREAD + 64, c["top"]); put(THREAD + 72, P); put(THREAD + 80, x0)
                expected.append(bytes(out))
        with open(os.path.join(work, "elf/manifest.tsv"), "a") as mf:
            for c, ws in zip(cases, code):
                open(os.path.join(work, f"elf/{name}_{c['i']}"), "wb").write(gen_up.elf(ws, data))
                mf.write(f"{name}_{c['i']}\t{expected[c['i']].hex()}\n")
        print(f"{name}  {what}: {len(code)} programs of {min(map(len, code))}..{max(map(len, code))} words")
    with open(os.path.join(work, "elf/mutants.tsv"), "w") as f:
        for name, file, block, old, new, what in VARIANTS: f.write(f"{name}\t{what}\n")

if __name__ == "__main__":
    main()
