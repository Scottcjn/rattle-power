#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""The whole function that `implements_a64` (slice/src/Simulates.antt) speaks about, run for real.

usage: gen_whole.py WORKDIR [--seed S] [--count N]
Each program is a whole ELF file with one segment and no data: `start` (src/Frame/Routines.antt), two words
that put the two arguments in X4 and X1 (upstream's first two argument registers, by the role table), and then
the function, in the order of the record `Laid`:
  opening size quads over        (Laid.at_opening)
  spills                         (Laid.at_spills, 48 bytes on)
  framed_code places receiving   (Laid.at_receiving, 76 bytes on; receiving = upstream's `receive_all plan 2`,
                                  computed by AnTT from a plan with three one-word homes)
  framed_code places doing       (Laid.at_statement; doing = store Bits64 (below d2) (binary OP (load .. d0) (load .. d1)),
                                  written here by hand in upstream's word language: it is NOT computed by
                                  upstream's `simple` from a MIR statement)
  returning d2 ++ leaving        (Laid.at_return)
and after it the overflow routine and the panic routine. The program must exit with OP of the two arguments
(its low 8 bits) as its status and write nothing. Every instruction word comes from AnTT (`antt nf`).
Variants: w00 is src as it is; the others change one piece of text of a copy of src and must fail.
"""
import json, os, random, shutil, struct, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gen_tests import parse_lists
HERE = os.path.dirname(os.path.abspath(__file__)); MODEL = os.path.dirname(HERE)
HEAD_WORDS = (64 + 56) // 4
START = 27                       # words in `start`
F = START + 2                    # the function's first word, counted from start's first
OPS = {"add": lambda a, b: a + b, "subtract": lambda a, b: a - b, "multiply": lambda a, b: a * b,
       "and": lambda a, b: a & b, "or": lambda a, b: a | b, "xor": lambda a, b: a ^ b}
VARIANTS = [
    ("w00", None, None, None, "no change"),
    ("w01", "src/Frame/Whole.antt", "enc_load Bits64 0 17 ]", "enc_load Bits64 1 17 ]", "returning: the result goes to X1, not X0"),
    ("w02", "src/Frame/Rest.antt", "enc_store Bits64 4 17 5 ]", "enc_store Bits64 4 17 4 ]", "spills: the first argument is stored in the second one's slot"),
    ("w03", "src/Frame/Open.antt", "enc_store Bits64 29 16 0, enc_addi 29 16 0", "enc_store Bits64 29 16 0, enc_addi 29 16 8", "opening: the frame pointer is 8 too high"),
    ("w04", "src/Up/Code.antt", "binary_code add r = [ enc_bin Expr.add r r (suc r) ]", "binary_code add r = [ enc_bin Expr.sub r r (suc r) ]", "the command compiler subtracts for add"),
    ("w05", "src/Frame/Rest.antt", "[ enc_addi 25 29 8, enc_load Bits64 29 29", "[ enc_addi 25 29 16, enc_load Bits64 29 29", "leaving: the return address is read 8 too high"),
    ("w06", "src/Up/Code.antt", "binary_code xor r = [ enc_bin Expr.xor r r (suc r) ]", "binary_code xor r = [ enc_bin Expr.or r r (suc r) ]", "the command compiler ors for xor"),
]

def case(r, i):
    op = sorted(OPS)[i % len(OPS)]
    d = sorted(r.sample(range(9, 60), 3)); r.shuffle(d)
    d = [8 * x for x in d]
    size = max(d) + 8 * r.randint(0, 300)
    return dict(i=i, op=op, d=d, size=size, a=r.randint(0, 65535), b=r.randint(0, 65535), region=r.choice([1, 2, 16, 128]))

def program(c):
    d0, d1, d2 = c["d"]
    return (f"whole {c['region']} {c['size']} {c['a']} {c['b']} {d0} {d1} {d2} "
            f"(store Bits64 (below {d2}) (binary {c['op']} (load Bits64 (below {d0})) (load Bits64 (below {d1}))))")

HEAD = f"""from A64.Compile use enc_movz
from A64.Frame.Open use opening
from A64.Frame.Rest use leaving, spills
from A64.Frame.Routines use overflow_routine, panic_routine, start
from A64.Frame.Whole use returning
from A64.Proc.Framed use framed_code
from A64.Theorem use len
from Prim.Native.Nat use ℕ, ◌+◌, ◌-◌
from Rattle.assembler.specs.Instructions use Bits64
from RattleLanguage.Syntax use Ty, u64
from RattleLanguage.Types use scalar
from RattleMini.Frames use Home, Plan
from RattleMini.Item use Places
from RattleMini.Statements.Calls use receive_all
from RattleMini.Words use
    Command, add, and, below, binary, load, multiply, or, skip, store, subtract, xor
from native.Bool use eqb
from std.Bool use cond
from std.List use List, [], ◌++◌, ◌∷◌
from std.Option use Option, none, some

places : Places
places _ = none

home_at : ℕ → Option Home
home_at depth = some (record {{ depth = depth; size = 8; type = scalar (Ty.int u64) }})

plan : (size d0 d1 d2 : ℕ) → Plan
plan size d0 d1 d2 = record {{
  home = λ local. cond (eqb local 0) (home_at d0) (cond (eqb local 1) (home_at d1) (cond (eqb local 2) (home_at d2) none));
  homes_end = size;
  limit = size;
  size = size;
}}

or_skip : Option Command → Command
or_skip (some c) = c
or_skip none = skip

pub whole : (region size a b d0 d1 d2 : ℕ) → Command → List ℕ
whole region size a b d0 d1 d2 doing =
    let receiving = or_skip (receive_all (plan size d0 d1 d2) 2) in
    let body = framed_code places receiving ++ framed_code places doing in
    let end = {F} + 12 + 7 + len body + 2 + 5 in
    start region 8 (end + 1 - 10)
    ++ ([ enc_movz 4 a 0, enc_movz 1 b 0 ]
      ++ (opening size {HEAD_WORDS + F} (end - {F + 3})
        ++ (spills ++ (body ++ (returning d2 ++ (leaving ++ (overflow_routine ++ panic_routine)))))))

"""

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
    shutil.rmtree(os.path.join(work, "elf"), ignore_errors=True); os.makedirs(os.path.join(work, "elf"))
    cases = [case(r, i) for i in range(count)]
    proj = json.load(open(os.path.join(MODEL, "antt-project.json")))
    table = []
    for name, path, old, new, what in VARIANTS:
        m = os.path.join(work, "models", name); shutil.rmtree(m, ignore_errors=True); os.makedirs(m)
        shutil.copytree(os.path.join(MODEL, "src"), os.path.join(m, "src"))
        open(os.path.join(m, "antt-project.json"), "w").write(json.dumps(proj))
        if old is not None:
            p = os.path.join(m, path); s = open(p).read()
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
                mf.write(f"{name}_{c['i']}\t{OPS[c['op']](c['a'], c['b']) & 255}\t{c['op']}\n")
                if name == "w00": table.append((c, ws))
        print(f"{name}  {what}: {len(code)} programs of {min(map(len, code))}..{max(map(len, code))} words")
    with open(os.path.join(work, "elf/mutants.tsv"), "w") as f:
        for name, path, old, new, what in VARIANTS: f.write(f"{name}\t{what}\n")
    c, ws = table[0]
    print(f"\nbyte table of w00_0 ({c}); file offset = 120 + 4 * index; address = 0x400078 + 4 * index")
    n = len(ws) - (START + 2 + 12 + 7 + 2 + 5 + 2)
    parts = [("start", START), ("arguments", 2), ("opening", 12), ("spills", 7), ("framed receiving ++ framed doing", n),
             ("returning", 2), ("leaving", 5), ("overflow routine", 1), ("panic routine", 1)]
    i = 0
    for what, k in parts:
        print(f"  {what} (words {i}..{i + k - 1})")
        for j in range(i, i + k): print(f"    {j:3d}  {ws[j]:08x}  bytes {struct.pack('<I', ws[j]).hex(' ')}")
        i += k

if __name__ == "__main__":
    main()
