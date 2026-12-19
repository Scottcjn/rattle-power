#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""Negative control for the Up compiler test: compilers with one small change each must be caught on the machine.

usage: up_mutants.py WORKDIR [--seed S] [--count N] [--only NAME,NAME]
For each mutant: a copy of this folder's src and project file is made under WORKDIR/models/NAME, one piece of text
in its src/Up/Code.antt is changed, and gen_up.py generates the same commands with that compiler (expected memory
still from upstream's `after`). Mutant `m00` has no change and must pass everything. All programs go to
WORKDIR/elf with the mutant's name as prefix; vm_run_mut.py runs them and counts failures for each mutant.
"""
import os, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); MODEL = os.path.dirname(HERE)
MUTANTS = [
    ("m00", None, None, "no change"),
    ("m01", "binary_code subtract r = [ enc_bin Expr.sub r r (suc r) ]", "binary_code subtract r = [ enc_bin Expr.add r r (suc r) ]", "subtract compiled as add"),
    ("m02", "binary_code is_below r = [ enc_cmp r (suc r), enc_cset r 2 ]", "binary_code is_below r = [ enc_cmp r (suc r), enc_cset r 3 ]", "is_below with the inverse condition"),
    ("m03", "[ enc_load Bits8 16 2, enc_store Bits8 16 1 0, enc_addi 1 1 1, enc_addi 2 2 1, enc_subi 3 3 1 ]", "[ enc_load Bits8 16 2, enc_store Bits8 16 1 0, enc_addi 1 1 1, enc_addi 2 2 2, enc_subi 3 3 1 ]", "forward copy steps its source by two"),
    ("m04", "fork r first second = enc_cbz r (len first + 2)", "fork r first second = enc_cbz r (len first + 1)", "fork's jump is one instruction short"),
    ("m05", "enc_store Bits64 2 1 0, enc_store Bits64 3 1 1 ]", "enc_store Bits64 2 1 0, enc_store Bits64 3 1 0 ]", "store_long writes the high word over the low"),
    ("m06", "binary_code shift_right r = [ enc_two 9 r r (suc r) ]", "binary_code shift_right r = [ enc_two 10 r r (suc r) ]", "shift_right compiled as the signed shift"),
    ("m07", "(compile (const 63) (suc p)", "(compile (const 62) (suc p)", "compare_bytes takes bit 62 for the sign"),
    ("m08", "backward_part = enc_bin Expr.add 1 1 3 ∷ (enc_bin Expr.add 2 2 3 ∷ loop 3 backward_body)", "backward_part = enc_bin Expr.add 1 1 3 ∷ (enc_bin Expr.add 2 2 2 ∷ loop 3 backward_body)", "backward move starts from a wrong source end"),
    ("m09", "unary_code trailing_zeros r = [ enc_one 0 r r, enc_one 4 r r ]", "unary_code trailing_zeros r = [ enc_one 4 r r, enc_one 4 r r ]", "trailing_zeros without the bit reversal"),
    ("m10", "fill_body = [ enc_store Bits8 2 1 0,", "fill_body = [ enc_store Bits8 3 1 0,", "fill_bytes stores the count, not the byte"),
    ("m11", "compile (const offset) d ++ [ enc_bin Expr.sub (suc d) 29 (suc d) ]", "compile (const offset) d ++ [ enc_bin Expr.add (suc d) 29 (suc d) ]", "`below` adds the offset"),
    ("m12", "word_code places (number (size * (count - 1))) 2 ++ loop 3 forward_body", "word_code places (number (size * count)) 2 ++ loop 3 forward_body", "spread copies one element too many"),
    ("m13", "binary_code remainder r = [ enc_two 2 16 r (suc r), enc_msub r 16 (suc r) r ]", "binary_code remainder r = [ enc_two 2 16 r (suc r), enc_msub r 16 r r ]", "remainder multiplies by the dividend"),
    ("m14", "unary_code (sign_extend_from w) r = [ enc_sbfm r r 0 (bit_count w - 1) ]", "unary_code (sign_extend_from w) r = [ enc_ubfm r r 0 (bit_count w - 1) ]", "sign extension compiled as zero extension"),
    ("m15", "enc_csel (d + 6) 17 (d + 6) 2,", "enc_csel (d + 6) 17 (d + 6) 3,", "long division chooses the remainder's high word with the inverse condition"),
    ("m16", "(compile (const 128) (d + 6)", "(compile (const 127) (d + 6)", "long division runs 127 rounds"),
    ("m17", "remainder_at Words.high d = d + 6", "remainder_at Words.high d = d + 5", "the high half of the long remainder is taken from its low word"),
    ("m18", "enc_sbcs 17 (d + 6) (d + 4),", "enc_sbcs 17 (d + 6) (d + 3),", "long division subtracts the divisor's low word from the remainder's high word"),
    ("m19", "enc_adcs 16 (d + 2) (d + 2), enc_adcs (d + 5)", "enc_adcs 16 (d + 1) (d + 1), enc_adcs (d + 5)", "long division shifts in the top bit of the dividend's low word"),
]

def main():
    a = sys.argv[1:]; work = a[0]
    seed = a[a.index("--seed") + 1] if "--seed" in a else "1"
    count = a[a.index("--count") + 1] if "--count" in a else "150"
    os.makedirs(os.path.join(work, "models"), exist_ok=True)
    chosen = [m for m in MUTANTS if "--only" not in a or m[0] in a[a.index("--only") + 1].split(",")]
    for name, old, new, what in chosen:
        m = os.path.join(work, "models", name)
        shutil.rmtree(m, ignore_errors=True); os.makedirs(m)
        shutil.copytree(os.path.join(MODEL, "src"), os.path.join(m, "src"))
        shutil.copy(os.path.join(MODEL, "antt-project.json"), m)
        if old is not None:
            p = os.path.join(m, "src/Up/Code.antt"); s = open(p).read()
            assert s.count(old) == 1, (name, s.count(old))
            open(p, "w").write(s.replace(old, new))
        r = subprocess.run([sys.executable, os.path.join(HERE, "gen_up.py"), work, "--seed", seed, "--count", count, "--prefix", name + "_"],
                           env=dict(os.environ, A64_MODEL=m), capture_output=True, text=True)
        if r.returncode != 0:
            raise SystemExit(f"{name}: generation failed\n{r.stdout[-2000:]}{r.stderr[-2000:]}")
        print(f"{name}  {what}: {r.stdout.splitlines()[0]}")
    with open(os.path.join(work, "elf/mutants.tsv"), "w") as f:
        for name, old, new, what in chosen:
            f.write(f"{name}\t{what}\n")

if __name__ == "__main__":
    main()
