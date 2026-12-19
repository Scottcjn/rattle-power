#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""The Start sketch and the Overflow and Panic routines of src/Frame/Routines.antt, run for real.

usage: gen_start.py WORKDIR [--seed S] [--count N]
Each program is a whole ELF file with one segment and no data: `start`, a function (`opening`, `spills`, a
body, `returning`, `leaving`), the overflow routine, the panic routine. Nothing sets a register before
`start`: the X25 stack is the region that `start` maps. Three kinds of body:
  ret   stores a number in the frame; the program must exit with that number as its status
  deep  calls the function itself, for ever; the program must die of SIGTRAP (the opening's test against
        the limit sends it to the overflow routine)
  panic branches to the panic routine; the program must die of SIGILL
Every instruction word comes from AnTT (`antt nf` of the definitions in src). Variants: t00 is src as it is;
the others change one piece of the text of src/Frame/Routines.antt and must fail (vm_run_start.py counts).
"""
import json, os, random, shutil, struct, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gen_tests import parse_lists
HERE = os.path.dirname(os.path.abspath(__file__)); MODEL = os.path.dirname(HERE)
HEAD_WORDS = (64 + 56) // 4
START, CALLEE = 27, 27          # words in `start`; the function's first word, counted from start's first
VARIANTS = [
    ("t00", None, None, "no change"),
    ("t01", "enc_movz 2 3 0", "enc_movz 2 1 0", "the region is mapped for reading only"),
    ("t02", "enc_bin add 25 0 9", "enc_bin add 25 9 9", "X25 is twice the region's size, not its end"),
    ("t03", "overflow_routine = [ 0xd4200000 ]", "overflow_routine = [ 0 ]", "the overflow routine is the undefined word"),
    ("t04", "enc_addi 26 0 2056", "enc_movz 26 0 0", "the limit is 2056, not in the region"),
    ("t05", "panic_routine = [ 0 ]", "panic_routine = [ 0xd4200000 ]", "the panic routine is the breakpoint"),
]

def case(r, i):
    kind = ["ret", "deep", "panic"][i % 3]
    size = 8 * r.randint(11, 400)
    rdepth = 8 * r.randint(9, size // 8)
    return dict(i=i, kind=kind, size=size, rdepth=rdepth, v=r.randint(0, 255), region=r.choice([1, 2, 16, 128]))

def program(c):
    if c["kind"] == "ret": body, n = f"[ enc_movz 16 {c['v']} 0, enc_subi 17 29 {c['rdepth']}, enc_store Bits64 16 17 0 ]", 3
    elif c["kind"] == "deep": body, n = f"enc_adr_back 0 19 ∷ calling 0", 6
    else: body, n = None, 1
    end = CALLEE + 12 + 7 + n + 2 + 5              # the overflow routine's word
    if body is None: body = f"[ enc_b {end + 1 - (CALLEE + 19)} ]"
    return (f"start {c['region']} {CALLEE - 19} {end + 1 - 10} ++ (opening {c['size']} {HEAD_WORDS + CALLEE} {end - (CALLEE + 3)} ++ "
            f"(spills ++ ({body} ++ (returning {c['rdepth']} ++ (leaving ++ (overflow_routine ++ panic_routine))))))")

HEAD = ("from A64.Compile use enc_movz\nfrom A64.Frame.Open use opening\n"
        "from A64.Frame.Rest use calling, leaving, spills\nfrom A64.Frame.Routines use overflow_routine, panic_routine, start\n"
        "from A64.Frame.Whole use returning\nfrom A64.Up.Calls use enc_adr_back\nfrom A64.Up.Code use enc_b, enc_store, enc_subi\n"
        "from Prim.Native.Nat use ℕ\nfrom Rattle.assembler.specs.Instructions use Bits64\n"
        "from std.List use List, [], ◌++◌, ◌∷◌\n\n")

def elf(words):
    code = b"".join(struct.pack("<I", w) for w in words)
    eh = b"\x7fELF" + bytes([2, 1, 1, 0]) + bytes(8) + struct.pack("<HHIQQQIHHHHHH", 2, 183, 1, 0x400000 + 120, 64, 0, 0, 64, 56, 1, 0, 0, 0)
    ph = struct.pack("<IIQQQQQQ", 1, 5, 0, 0x400000, 0x400000, 120 + len(code), 120 + len(code), 0x10000)
    return eh + ph + code

def main():
    a = sys.argv[1:]; work = a[0]
    seed = int(a[a.index("--seed") + 1]) if "--seed" in a else 1
    count = int(a[a.index("--count") + 1]) if "--count" in a else 30
    r = random.Random(seed)
    os.makedirs(os.path.join(work, "elf"), exist_ok=True)
    cases = [case(r, i) for i in range(count)]
    proj = json.load(open(os.path.join(MODEL, "antt-project.json")))
    for name, old, new, what in VARIANTS:
        m = os.path.join(work, "models", name); shutil.rmtree(m, ignore_errors=True); os.makedirs(m)
        shutil.copytree(os.path.join(MODEL, "src"), os.path.join(m, "src"))
        open(os.path.join(m, "antt-project.json"), "w").write(json.dumps(proj))
        if old is not None:
            p = os.path.join(m, "src/Frame/Routines.antt"); s = open(p).read()
            assert s.count(old) == 1, name
            open(p, "w").write(s.replace(old, new))
        d = os.path.join(work, "antt-" + name); os.makedirs(os.path.join(d, "src"), exist_ok=True)
        mounts = dict(proj["mounts"]); mounts["A64"] = m
        json.dump({"name": "G", "mounts": mounts, "native-extensions": proj["native-extensions"]},
                  open(os.path.join(d, "antt-project.json"), "w"))
        open(os.path.join(d, "src/Lib.antt"), "w").write("pub mod T\n")
        with open(os.path.join(d, "src/T.antt"), "w") as f:
            f.write(HEAD)
            f.write("pub code : List (List ℕ)\ncode =\n    [ " + "\n    , ".join(program(c) for c in cases) + "\n    ]\n")
        p = subprocess.run(["antt", "nf", "--whole", os.path.join(d, "src/T.antt"), "code"], capture_output=True, text=True, cwd=d)
        if p.returncode != 0: raise SystemExit(p.stdout[-3000:] + p.stderr[-3000:])
        code = parse_lists("\n".join(l for l in p.stdout.splitlines() if "note:" not in l))
        assert len(code) == count
        with open(os.path.join(work, "elf/manifest.tsv"), "a") as mf:
            for c, ws in zip(cases, code):
                open(os.path.join(work, f"elf/{name}_{c['i']}"), "wb").write(elf(ws))
                want = {"ret": c["v"], "deep": -5, "panic": -4}[c["kind"]]
                mf.write(f"{name}_{c['i']}\t{want}\t{c['kind']}\n")
        print(f"{name}  {what}: {len(code)} programs")
    with open(os.path.join(work, "elf/mutants.tsv"), "w") as f:
        for name, old, new, what in VARIANTS: f.write(f"{name}\t{what}\n")

if __name__ == "__main__":
    main()
