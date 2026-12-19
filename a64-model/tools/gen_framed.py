#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""The framed code of src/Proc/Framed.antt run for real, with a negative control.

usage: gen_framed.py WORKDIR [--seed S] [--count N]
The commands, probes and expected memory are gen_up.py's (expected memory from upstream's `after`); the code of
each command is `framed_code`: SUB X27, X29, #8 ; LDR X27, [X27] ; the command's code. The program starts with
X27 = 0x410000 (not the image) and the image's address in the 8 bytes below the frame pointer, so every use of an
item's place goes through the two new instructions.
Variants: f00 is src as it is and must pass everything; f01..f04 change one piece of text in a copy of
src/Proc/Framed.antt and must fail (vm_run_mut.py counts).
"""
import os, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); MODEL = os.path.dirname(HERE)
LINE = "framed_code places c = enc_subi 27 29 image_depth ∷ enc_load Bits64 27 27 ∷ command_code places c"
VARIANTS = [
    ("f00", None, "no change"),
    ("f01", "framed_code places c = command_code places c", "no prefix: X27 is not loaded"),
    ("f02", LINE.replace("enc_subi 27 29 image_depth", "enc_subi 27 29 16"), "the slot is taken 16 below the frame pointer"),
    ("f03", LINE.replace("enc_load Bits64 27 27", "enc_load Bits64 26 27"), "the image's address is loaded into X26"),
    ("f04", LINE.replace("enc_load Bits64 27 27", "enc_load Bits64 27 29"), "the word at the frame pointer is loaded, not the slot"),
]

def main():
    a = sys.argv[1:]; work = a[0]
    seed = a[a.index("--seed") + 1] if "--seed" in a else "1"
    count = a[a.index("--count") + 1] if "--count" in a else "100"
    os.makedirs(os.path.join(work, "models"), exist_ok=True)
    for name, new, what in VARIANTS:
        m = os.path.join(work, "models", name)
        shutil.rmtree(m, ignore_errors=True); os.makedirs(m)
        shutil.copytree(os.path.join(MODEL, "src"), os.path.join(m, "src"))
        shutil.copy(os.path.join(MODEL, "antt-project.json"), m)
        if new is not None:
            p = os.path.join(m, "src/Proc/Framed.antt"); s = open(p).read()
            assert s.count(LINE) == 1, name
            open(p, "w").write(s.replace(LINE, new))
        r = subprocess.run([sys.executable, os.path.join(HERE, "gen_up.py"), work, "--seed", seed, "--count", count, "--prefix", name + "_"],
                           env=dict(os.environ, A64_MODEL=m, A64_FRAMED="1"), capture_output=True, text=True)
        if r.returncode != 0:
            raise SystemExit(f"{name}: generation failed\n{r.stdout[-2000:]}{r.stderr[-2000:]}")
        print(f"{name}  {what}: {r.stdout.splitlines()[0]}")
    with open(os.path.join(work, "elf/mutants.tsv"), "w") as f:
        for name, new, what in VARIANTS:
            f.write(f"{name}\t{what}\n")

if __name__ == "__main__":
    main()
