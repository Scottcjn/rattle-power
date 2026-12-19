#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""A static ppc64le ELF that calls, with `bl`, the code `function_code` of
rattle64/src/Function.antt (the start of Calls.antt, one command, one word into register 3,
the end of Calls.antt, which returns with `blr`), and ends with exit_group of what came back.

usage: gen_call.py make WORKDIR [--antt ANTT]

The function's instruction words are `function_code image places c w` evaluated by `antt nf`.
The value expected in register 3 is `value frame (after frame c memory) w` of upstream's
Machine/Meaning.antt, evaluated by `antt nf` for a memory whose frame holds the argument
in its first doubleword, as the function's first instructions leave it.

Written here by hand and not proved: the ELF header and program headers, the six words of
rattletest.elf that set registers 31, 30 and 13, and eleven words around the call:
    addi r1, r1, -64        a frame for the caller, so that 16(r1) is its own
    lis r3 ; ori r3         the argument
    li r30, 1000 ; li r31, 2000
    bl function
    add r3, r3, r30 ; add r3, r3, r31 ; addi r3, r3, -3000
    li r0, 234 ; sc         exit_group(r3)
The three instructions after the call make the status differ from the function's value unless
registers 30 and 31 came back as they were. One file is made for each argument in ARGS.
"""
import argparse, json, os, re, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rattletest as R

C = ("(then (store Bits64 (below 8) (binary multiply (load Bits64 (above 0)) (load Bits64 (above 0)))) "
     "(store Bits64 (below 16) (binary add (load Bits64 (below 8)) (number 7))))")
W = "(binary remainder (load Bits64 (below 16)) (number 251))"
ARGS = [12345, 777]
IMAGE = R.BASE


def add(rt, ra, rb): return (31 << 26) | (rt << 21) | (ra << 16) | (rb << 11) | (266 << 1)
def addi(rt, ra, v): return (14 << 26) | (rt << 21) | (ra << 16) | (v & 0xFFFF)


def make(a):
    src = os.path.join(a.workdir, "src")
    os.makedirs(src, exist_ok=True)
    home = os.path.join(R.ROOT, "rattle64")
    mounts = json.load(open(os.path.join(home, "antt-project.json")))["mounts"]
    mounts = {k: v if os.path.isabs(v) else os.path.join(home, v) for k, v in mounts.items()}
    mounts["PPC64Rattle"] = home
    json.dump({"name": "Call", "mounts": mounts, "native-extensions": ["nat", "char", "string"]},
              open(os.path.join(a.workdir, "antt-project.json"), "w"))
    open(os.path.join(src, "Lib.antt"), "w").write("pub mod T\n")
    head = R.HEAD.replace("from PPC64Rattle.Program use exit_code\n",
                          "from PPC64Rattle.Function use function_code\n"
                          "from PPC64Rattle.R64 use height, registers\n"
                          "from RattleMiniProof.Machine.Meaning use value\n")
    def nf(name, term):
        open(os.path.join(src, "T.antt"), "w").write(head + "pub %s : List ℕ\n%s = %s\n" % (name, name, term))
        return [int(n) for n in re.findall(r"\d+", R.antt_nf(a.workdir, a.antt, name))]
    words = nf("words", "map encode (function_code %d places %s %s)" % (IMAGE, C, W))
    sizes = nf("sizes", "registers %s ∷ height %s ∷ []" % (C, W))
    lines = ["command: %s" % C, "word: %s" % W,
             "registers of the command: %d (the theorem asks at most 10); height of the word: %d (at most 10)" % tuple(sizes),
             "function: %d instruction words from the compiler" % len(words)]
    expect = {}
    for x in ARGS:
        data = [0] * R.SIZE
        data[128:136] = list(struct.pack("<Q", x))
        memory = "(memory %d (%s[]))" % (R.D, "".join("%d ∷ " % b for b in data))
        v = nf("status", "value %s (after %s %s %s) %s ∷ []" % (R.FRAME_TERM, R.FRAME_TERM, C, memory, W))[0]
        start = [addi(1, 1, -64), R.insn_lis(3, x >> 16), R.insn_ori(3, x & 0xFFFF), R.insn_li(30, 1000),
                 R.insn_li(31, 2000), (18 << 26) | 24 | 1, add(3, 3, 30), add(3, 3, 31), addi(3, 3, -3000),
                 R.insn_li(0, 234), R.SC]
        name = "call-%d.elf" % x
        path = os.path.join(a.workdir, name)
        open(path, "wb").write(R.elf(start + words, [0] * R.SIZE, False))
        os.chmod(path, 0o755)
        expect[name] = v % 256
        lines.append("%s: argument %d; AnTT's value of the word after the command: %d (exit status %d); "
                     "Python (x * x + 7) %% 251 = %d" % (name, x, v, v % 256, (x * x + 7) % 251))
    lines.append("\ninstruction words of the function:")
    for k, w in enumerate(words):
        lines.append("  %3d: %08x  %s" % (k, w, R.mnemonic(w)))
    open(os.path.join(a.workdir, "call-table.txt"), "w").write("\n".join(lines) + "\n")
    json.dump(expect, open(os.path.join(a.workdir, "call-expect.json"), "w"))
    print("\n".join(lines[:6]))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make"); m.add_argument("workdir"); m.add_argument("--antt", default=os.environ.get("ANTT", "antt"))
    make(ap.parse_args())
