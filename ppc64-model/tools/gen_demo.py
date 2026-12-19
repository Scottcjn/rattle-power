#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""A static ppc64le ELF that runs one command of Rattle's word language and ends with
exit_group(status), the status computed by a word from the memory that the command leaves.

usage: gen_demo.py make WORKDIR [--antt ANTT]

The instruction words are `status_code places c w` of rattle64/src/Program.antt, evaluated by
`antt nf`: the code of c, the code of w into register 3, `li 0, 234`, `sc`. The status
expected is `value frame (after frame c memory) w` of upstream's Machine/Meaning.antt,
evaluated by `antt nf` too, for the 256 bytes of data that the file holds.

Written here by hand and not proved: the ELF header, the two program headers, and six
instruction words that set registers 31, 30 and 13 (frame, image, thread). The table of bytes
goes to WORKDIR/demo-table.txt and the file to WORKDIR/demo.elf; WORKDIR/demo-other.elf is the
same code over other data, with its own expected status.
"""
import argparse, json, os, re, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rattletest as R

C = ("(then (fill_bytes (above 16) (number 167) (number 24)) "
     "(then (copy 8 (below 32) (above 60)) "
     "(store Bits64 (below 8) (binary add "
     "(long_quotient low (load Bits64 (below 32)) (number 3) (number 1000003) (number 0)) "
     "(choose (compare_bytes (above 16) (below 32) (number 8)) (number 7) (number 100))))))")
W = "(binary remainder (load Bits64 (below 8)) (number 251))"
DATA = [(i * 37 + 11) % 256 for i in range(R.SIZE)]
# the same code over other data: a second file, to see that the status is computed
OTHER = [(i * 53 + 7) % 256 for i in range(R.SIZE)]


def make(a):
    src = os.path.join(a.workdir, "src")
    os.makedirs(src, exist_ok=True)
    home = os.path.join(R.ROOT, "rattle64")
    mounts = json.load(open(os.path.join(home, "antt-project.json")))["mounts"]
    mounts = {k: v if os.path.isabs(v) else os.path.join(home, v) for k, v in mounts.items()}
    mounts["PPC64Rattle"] = home
    json.dump({"name": "Demo", "mounts": mounts, "native-extensions": ["nat", "char", "string"]},
              open(os.path.join(a.workdir, "antt-project.json"), "w"))
    open(os.path.join(src, "Lib.antt"), "w").write("pub mod T\n")
    head = R.HEAD.replace("from PPC64Rattle.Program use exit_code\n",
                          "from PPC64Rattle.Program use status_code\n"
                          "from PPC64Rattle.R64 use height, registers\n"
                          "from RattleMiniProof.Machine.Meaning use value\n")
    memory = "(memory %d (%s[]))" % (R.D, "".join("%d ∷ " % b for b in DATA))
    def nf(name, term):
        open(os.path.join(src, "T.antt"), "w").write(head + "pub %s : List ℕ\n%s = %s\n" % (name, name, term))
        return [int(n) for n in re.findall(r"\d+", R.antt_nf(a.workdir, a.antt, name))]
    words = nf("words", "map encode (status_code places %s %s)" % (C, W))
    sizes = nf("sizes", "registers %s ∷ height %s ∷ []" % (C, W))
    status = nf("status", "value %s (after %s %s %s) %s ∷ []" % (R.FRAME_TERM, R.FRAME_TERM, C, memory, W))[0]
    after = nf("bytes", "dump (after %s %s %s) %d %d []" % (R.FRAME_TERM, C, memory, R.SIZE, R.D))[:-1]
    other_memory = "(memory %d (%s[]))" % (R.D, "".join("%d ∷ " % b for b in OTHER))
    other_status = nf("status", "value %s (after %s %s %s) %s ∷ []" % (R.FRAME_TERM, R.FRAME_TERM, C, other_memory, W))[0]
    other_path = os.path.join(a.workdir, "demo-other.elf")
    open(other_path, "wb").write(R.elf(words, OTHER, False))
    os.chmod(other_path, 0o755)
    body = R.elf(words, DATA, False)
    path = os.path.join(a.workdir, "demo.elf")
    open(path, "wb").write(body)
    os.chmod(path, 0o755)
    code_at, n = 176 + 24, 4 * len(words)
    rows = [
        (0, 64, "ELF header (class 64, little-endian, EXEC, machine 21, entry 0x%x)" % (R.BASE + 176), "by hand"),
        (64, 56, "program header: PT_LOAD, read and execute, file offset 0 at 0x%x, alignment 0x10000" % R.BASE, "by hand"),
        (120, 56, "program header: PT_LOAD, read and write, file offset 0 at 0x%x, alignment 0x10000" % R.DBASE, "by hand"),
        (176, 24, "six words: registers 31, 30, 13 := 0x%x, 0x%x, 0x%x" % R.FRAME, "by hand"),
        (code_at, n - 8, "the command's code and the word's code into register 3 (%d words)" % (len(words) - 2),
         "compiler; command_runs and word_runs"),
        (code_at + n - 8, 8, "li 0, 234 and sc", "compiler; program_exits_with"),
        (code_at + n, R.DOFF - code_at - n, "zero bytes", "by hand"),
        (R.DOFF, R.SIZE, "the 256 bytes of data, at 0x%x in the second mapping" % R.D, "by hand"),
    ]
    with open(os.path.join(a.workdir, "demo-table.txt"), "w") as f:
        f.write("command: %s\nword: %s\n" % (C, W))
        f.write("registers of the command: %d (the theorem asks at most 10); height of the word: %d (at most 10)\n" % tuple(sizes))
        f.write("status that AnTT computes from Rattle's `value` and `after`: %d (exit status %d)\n" % (status, status % 256))
        f.write("the same code over the other data (demo-other.elf): status %d (exit status %d)\n" % (other_status, other_status % 256))
        f.write("file: %d bytes; pages: both segments have alignment 0x10000 (64 KiB), and their addresses\n"
                "0x%x and 0x%x and file offset 0 are multiples of it\n\n" % (len(body), R.BASE, R.DBASE))
        f.write("%8s %8s  %-36s %s\n" % ("offset", "bytes", "from", "what"))
        for off, size, what, origin in rows:
            f.write("%8d %8d  %-36s %s\n" % (off, size, origin, what))
        proved = n
        f.write("\nbytes from the compiler whose run the theorems are about: %d of %d; by hand: %d "
                "(of which %d zero bytes and %d data)\n" % (proved, len(body), len(body) - proved,
                                                              R.DOFF - code_at - n, R.SIZE))
        f.write("\ninstruction words:\n")
        for k, w in enumerate(words):
            f.write("  0x%x: %08x  %s\n" % (R.BASE + code_at + 4 * k, w, R.mnemonic(w)))
    json.dump({"status": status, "after": after, "words": words}, open(os.path.join(a.workdir, "demo-expect.json"), "w"))
    print(open(os.path.join(a.workdir, "demo-table.txt")).read().split("\ninstruction words:")[0])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make"); m.add_argument("workdir"); m.add_argument("--antt", default=os.environ.get("ANTT", "antt"))
    make(ap.parse_args())
