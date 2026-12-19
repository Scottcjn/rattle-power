#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""A call (BL), the prologue and the epilogue of src/Frame/Code.antt, and the return (RET), run for real.

usage: gen_frame.py WORKDIR
For each of 40 sizes of locals (multiples of 16 below 4096) and each compiler variant, one ELF: the caller notes
SP, changes X27, calls a function made of `prologue locals quads`, a body, and `epilogue`; the body and the
caller store what they see (X27, X29, SP as distances from the caller's SP, the three saved words) in the data
area, and the body changes X27 and X30 before the epilogue. The expected data area is computed here from what
the theorems `prologue_runs`, `epilogue_runs` and `restored` say. Every instruction word comes from AnTT
(`antt nf` of the list below), none is written here by hand except the frame of gen_up.elf.
Variants: f00 is src as it is and must pass everything; f01..f04 each change one piece of text in a copy of
src/Frame/Code.antt and must fail (negative control). vm_run_mut.py counts.
"""
import json, os, shutil, struct, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_up
from gen_tests import parse_lists
HERE = os.path.dirname(os.path.abspath(__file__)); MODEL = os.path.dirname(HERE)
TEXT, DATA, AREA, BASE = gen_up.TEXT, gen_up.DATA, gen_up.AREA, gen_up.THREAD
QUADS = (TEXT - 0x400000) // 4 + 5 + 9
VARIANTS = [
    ("f00", None, None, "no change"),
    ("f01", "enc_store Bits64 30 31 1,\n    enc_store Bits64 27 31 2", "enc_store Bits64 30 31 2,\n    enc_store Bits64 27 31 1", "the prologue saves X30 and X27 in each other's place"),
    ("f02", "enc_ldr 29 31 0, enc_addi 31 31 32,", "enc_ldr 29 31 0, enc_addi 31 31 16,", "the epilogue gives back 16 bytes of the save area only"),
    ("f03", "enc_adr_back 27 (quads + 6) ]", "enc_adr_back 27 (quads + 5) ]", "the prologue's ADR is one word off"),
    ("f04", "enc_ldr 30 31 1, enc_ldr 29 31 0,", "enc_ldr 30 31 1, enc_ldr 29 31 1,", "the epilogue reloads X29 from the return address's place"),
]

def program(locals_):
    st = lambda rt, i: f"enc_store Bits64 {rt} 28 {i}"
    main = ["enc_addi 12 31 0", "enc_subi 27 27 16", "enc_bl 7", st(29, 0), st(27, 1), "enc_addi 10 31 0",
            "enc_bin sub 10 12 10", st(10, 2), "enc_b 28"]
    body = [st(27, 3), "enc_bin sub 10 12 29", st(10, 4), "enc_addi 10 31 0", "enc_bin sub 10 12 10", st(10, 5),
            "enc_ldr 10 29 1", st(10, 6), "enc_ldr 10 29 0", st(10, 7), "enc_ldr 10 29 2", st(10, 8),
            "enc_addi 27 27 8", "enc_addi 30 30 4"]
    assert len(main) == 9 and len(body) == 14
    return f"[ {', '.join(main)} ] ++ (prologue {locals_} {QUADS} ++ ([ {', '.join(body)} ] ++ epilogue))"

def expected(locals_, data):
    words = [gen_up.P, 0x400000 - 16, 0, 0x400000, 32, 32 + locals_, TEXT + 4 * (5 + 3), gen_up.P, 0x400000 - 16]
    out = bytearray(data); o = BASE - DATA
    out[o:o + 8 * len(words)] = b"".join(struct.pack("<Q", w) for w in words)
    return bytes(out)

def main():
    work = sys.argv[1]
    os.makedirs(os.path.join(work, "elf"), exist_ok=True)
    data = bytes((7 * i + 3) % 256 for i in range(AREA))
    sizes = [16 * ((i * 6 + (i * i) % 5) % 255) for i in range(40)]
    proj = json.load(open(os.path.join(MODEL, "antt-project.json")))
    for name, old, new, what in VARIANTS:
        m = os.path.join(work, "models", name); shutil.rmtree(m, ignore_errors=True); os.makedirs(m)
        shutil.copytree(os.path.join(MODEL, "src"), os.path.join(m, "src"))
        shutil.copy(os.path.join(MODEL, "antt-project.json"), m)
        if old is not None:
            p = os.path.join(m, "src/Frame/Code.antt"); s = open(p).read()
            assert s.count(old) == 1, name
            open(p, "w").write(s.replace(old, new))
        a = os.path.join(work, "antt-" + name); os.makedirs(os.path.join(a, "src"), exist_ok=True)
        mounts = dict(proj["mounts"]); mounts["A64"] = m
        json.dump({"name": "G", "mounts": mounts, "native-extensions": proj["native-extensions"]},
                  open(os.path.join(a, "antt-project.json"), "w"))
        open(os.path.join(a, "src/Lib.antt"), "w").write("pub mod T\n")
        with open(os.path.join(a, "src/T.antt"), "w") as f:
            f.write("from A64.Compile use enc_bin\nfrom A64.Expr use sub\nfrom A64.Frame.Code use epilogue, prologue\n"
                    "from A64.Up.Calls use enc_bl, enc_ldr\nfrom A64.Up.Code use enc_addi, enc_b, enc_store, enc_subi\n"
                    "from Prim.Native.Nat use ℕ\nfrom Rattle.assembler.specs.Instructions use Bits64\n"
                    "from std.List use List, [], ◌++◌, ◌∷◌\n\n")
            f.write("pub code : List (List ℕ)\ncode =\n    [ " + "\n    , ".join(program(n) for n in sizes) + "\n    ]\n")
        p = subprocess.run(["antt", "nf", "--whole", os.path.join(a, "src/T.antt"), "code"], capture_output=True, text=True, cwd=a)
        if p.returncode != 0: raise SystemExit(p.stdout[-3000:] + p.stderr[-3000:])
        code = parse_lists("\n".join(l for l in p.stdout.splitlines() if "note:" not in l))
        assert len(code) == len(sizes) and all(len(c) == 36 for c in code)
        with open(os.path.join(work, "elf/manifest.tsv"), "a") as mf:
            for i, (ws, n) in enumerate(zip(code, sizes)):
                open(os.path.join(work, f"elf/{name}_{i}"), "wb").write(gen_up.elf(ws, data))
                mf.write(f"{name}_{i}\t{expected(n, data).hex()}\n")
        print(f"{name}  {what}: {len(code)} programs, locals {min(sizes)}..{max(sizes)}")
    with open(os.path.join(work, "elf/mutants.tsv"), "w") as f:
        for name, old, new, what in VARIANTS: f.write(f"{name}\t{what}\n")

if __name__ == "__main__":
    main()
