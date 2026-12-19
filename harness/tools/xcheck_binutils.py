#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""Cross-check the harness's instruction encodings against GNU binutils.

Input: the TSV printed by `hx --list` (id, word, mnemonic, text).

Check 1 (disassembly): every distinct word is written to a flat binary and
disassembled with `objdump -M raw`; the result must equal the text the
harness rendered from its own table.
Check 2 (assembly): every distinct text is assembled with `as -mpower9
-mregnames`; the word must equal the harness's word.

Two documented differences in how binutils prints or chooses, which are
normalised or reported rather than hidden:
  - objdump -M raw prints `mfcr rN,-1` for a plain mfcr; normalised to
    `mfcr rN`.
  - objdump prints isel's CR bit operand symbolically (`4*cr7+so`);
    normalised to the bit number.
  - as turns `mtcrf` with a one-bit mask into `mtocrf` (a different
    encoding of the same effect); counted separately in check 2.
"""
import os, re, struct, subprocess, sys, tempfile

def tool(name):
    for prefix in ("", "powerpc64le-linux-gnu-"):
        try:
            subprocess.run([prefix + name, "--version"], capture_output=True, check=True)
            if prefix or os.uname().machine == "ppc64le":
                return prefix + name
        except (OSError, subprocess.CalledProcessError):
            pass
    sys.exit("no usable %s" % name)

CRBITS = {"lt": 0, "gt": 1, "eq": 2, "so": 3}
def norm_objdump(text):
    mnem, _, ops = text.partition(" ")
    ops = ops.replace(" ", "")
    if mnem == "mfcr" and ops.endswith(",-1"):
        ops = ops[:-3]
    if mnem == "isel":
        parts = ops.split(",")
        m = re.fullmatch(r"(?:4\*cr(\d)\+)?(lt|gt|eq|so)", parts[-1])
        if m:
            parts[-1] = str(4 * int(m.group(1) or 0) + CRBITS[m.group(2)])
        ops = ",".join(parts)
    return (mnem + " " + ops).strip()

def main():
    if len(sys.argv) != 3:
        sys.exit("usage: xcheck_binutils.py LIST.tsv WORKDIR")
    rows = [l.rstrip("\n").split("\t") for l in open(sys.argv[1])]
    work = sys.argv[2]
    os.makedirs(work, exist_ok=True)
    objdump, as_, objcopy = tool("objdump"), tool("as"), tool("objcopy")
    by_word = {}
    for _id, word, mnem, text in rows:
        prev = by_word.setdefault(word, (mnem, text))
        if prev != (mnem, text):
            print("INCONSISTENT: word %s rendered as %r and %r" % (word, prev, (mnem, text)))
    words = sorted(by_word)
    print("%d list rows, %d distinct instruction words, %d table mnemonics"
          % (len(rows), len(words), len({m for m, _ in by_word.values()})))

    # check 1
    binpath = os.path.join(work, "words.bin")
    with open(binpath, "wb") as f:
        for w in words:
            f.write(struct.pack("<I", int(w, 16)))
    out = subprocess.run([objdump, "-D", "-b", "binary", "-m", "powerpc:common64", "-EL",
                          "-M", "raw,power9", binpath], capture_output=True, text=True, check=True).stdout
    dis = []
    for line in out.splitlines():
        m = re.match(r"\s*[0-9a-f]+:\t(?:[0-9a-f]{2} ){4}\t(.*)$", line)
        if m:
            dis.append(norm_objdump(" ".join(m.group(1).split("\t")).strip()))
    if len(dis) != len(words):
        sys.exit("objdump returned %d lines for %d words" % (len(dis), len(words)))
    bad1 = [(w, by_word[w][1], d) for w, d in zip(words, dis) if d != by_word[w][1]]
    print("check 1 (objdump -M raw of the harness's words): %d mismatches" % len(bad1))
    for w, mine, theirs in bad1[:50]:
        print("  0x%s harness %-28r objdump %r" % (w, mine, theirs))

    # check 2
    spath, opath, bpath = (os.path.join(work, n) for n in ("texts.s", "texts.o", "texts.bin"))
    with open(spath, "w") as f:
        f.write("\t.machine power9\n\t.text\n")
        for w in words:
            f.write("\t%s\n" % by_word[w][1])
    subprocess.run([as_, "-mpower9", "-mregnames", "-mlittle", "-a64", spath, "-o", opath], check=True)
    subprocess.run([objcopy, "-O", "binary", "-j", ".text", opath, bpath], check=True)
    data = open(bpath, "rb").read()
    if len(data) != 4 * len(words):
        sys.exit("assembler produced %d bytes for %d instructions" % (len(data), len(words)))
    bad2, mtocrf = [], 0
    for i, w in enumerate(words):
        got = "%08x" % struct.unpack_from("<I", data, 4 * i)[0]
        if got == w:
            continue
        if by_word[w][0] == "mtcrf" and int(got, 16) == int(w, 16) | 1 << 20:
            mtocrf += 1
            continue
        bad2.append((w, by_word[w][1], got))
    print("check 2 (as -mpower9 of the harness's text): %d mismatches; plus %d one-bit-mask "
          "`mtcrf` that as encodes as mtocrf (expected, see docstring)" % (len(bad2), mtocrf))
    for w, text, got in bad2[:50]:
        print("  %-28r harness 0x%s as 0x%s" % (text, w, got))
    sys.exit(1 if bad1 or bad2 else 0)

main()
