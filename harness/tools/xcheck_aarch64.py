#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""Cross-check the aarch64 instruction table against GNU binutils.

Input: the TSV printed by `hx --list` (id, word, row name, text).

Check 1 (disassembly): every distinct word is written to a flat binary and
disassembled with `objdump -M no-aliases`; the result must equal the text
the harness rendered from its own table.
Check 2 (assembly): every distinct text is assembled with `as`; the word
must equal the harness's word.

Differences in how binutils prints or chooses, which are normalised or
counted separately rather than hidden:
  - objdump appends a comment to some condition codes ("// cs = hs,
    nlast"); the comment is dropped.
  - objdump prints the target of `adr` as an absolute address of the flat
    binary; it is converted back to an offset from the instruction and
    compared with the harness's ".+N" / ".-N".
  - A bitmask immediate whose element is smaller than the register ignores
    the high bits of its rotate field.  The corpus contains such encodings
    on purpose (class "bitmask-edge"); `as` always produces the encoding
    with those bits clear.  These are counted separately in check 2, after
    verifying that the two words differ only in the ignored bits.
"""
import os, re, struct, subprocess, sys

def tool(name):
    for prefix in ("", "aarch64-linux-gnu-"):
        try:
            subprocess.run([prefix + name, "--version"], capture_output=True, check=True)
            if prefix or os.uname().machine == "aarch64":
                return prefix + name
        except (OSError, subprocess.CalledProcessError):
            pass
    sys.exit("no usable %s" % name)

def norm_objdump(addr, text):
    text = text.split("//")[0].strip()
    mnem, _, ops = text.partition("\t")
    ops = ops.strip()
    if mnem == "adr":
        reg, target = [x.strip() for x in ops.split(",")]
        delta = (int(target.split()[0], 16) - addr) & (2 ** 64 - 1)
        if delta >= 2 ** 63:
            delta -= 2 ** 64
        ops = "%s, .%s%d" % (reg, "-" if delta < 0 else "+", abs(delta))
    return (mnem + " " + ops).strip()

def ignored_rotate_bits(word):
    """For a logical-immediate word: mask (in word position) of the rotate
    bits that do not affect the value, or 0."""
    if (word >> 23) & 0x3f != 0b100100:
        return 0
    n, imms = word >> 22 & 1, word >> 10 & 0x3f
    if n:
        return 0
    esize = 32
    while esize > 1 and imms & esize:
        esize >>= 1
    return (0x3f & ~(esize - 1)) << 16

def main():
    if len(sys.argv) != 3:
        sys.exit("usage: xcheck_aarch64.py LIST.tsv WORKDIR")
    rows = [l.rstrip("\n").split("\t") for l in open(sys.argv[1])]
    work = sys.argv[2]
    os.makedirs(work, exist_ok=True)
    objdump, as_, objcopy = tool("objdump"), tool("as"), tool("objcopy")
    ver = subprocess.run([as_, "--version"], capture_output=True, text=True).stdout.splitlines()[0]
    by_word = {}
    for _id, word, mnem, text in rows:
        prev = by_word.setdefault(word, (mnem, text))
        if prev != (mnem, text):
            print("INCONSISTENT: word %s rendered as %r and %r" % (word, prev, (mnem, text)))
    words = sorted(by_word)
    print("%s" % ver)
    print("%d list rows, %d distinct instruction words, %d table rows"
          % (len(rows), len(words), len({m for m, _ in by_word.values()})))

    # check 1
    binpath = os.path.join(work, "words.bin")
    with open(binpath, "wb") as f:
        for w in words:
            f.write(struct.pack("<I", int(w, 16)))
    out = subprocess.run([objdump, "-D", "-b", "binary", "-m", "aarch64", "-M", "no-aliases", binpath],
                         capture_output=True, text=True, check=True).stdout
    dis = []
    for line in out.splitlines():
        m = re.match(r"\s*([0-9a-f]+):\t([0-9a-f]{8})\s*\t(.*)$", line)
        if m:
            dis.append((m.group(2), norm_objdump(int(m.group(1), 16), m.group(3))))
    if len(dis) != len(words):
        sys.exit("objdump returned %d lines for %d words" % (len(dis), len(words)))
    bad1 = [(w, by_word[w][1], d) for w, (dw, d) in zip(words, dis) if d != by_word[w][1] or dw != w]
    print("check 1 (objdump -M no-aliases of the harness's words): %d mismatches" % len(bad1))
    for w, mine, theirs in bad1[:50]:
        print("  0x%s harness %-36r objdump %r" % (w, mine, theirs))

    # check 2
    spath, opath, bpath = (os.path.join(work, n) for n in ("texts.s", "texts.o", "texts.bin"))
    with open(spath, "w") as f:
        f.write("\t.text\n")
        for w in words:
            f.write("\t%s\n" % by_word[w][1])
    subprocess.run([as_, spath, "-o", opath], check=True)
    subprocess.run([objcopy, "-O", "binary", "-j", ".text", opath, bpath], check=True)
    data = open(bpath, "rb").read()
    if len(data) != 4 * len(words):
        sys.exit("assembler produced %d bytes for %d instructions" % (len(data), len(words)))
    bad2, noncanon = [], 0
    for i, w in enumerate(words):
        got = struct.unpack_from("<I", data, 4 * i)[0]
        mine = int(w, 16)
        if got == mine:
            continue
        ign = ignored_rotate_bits(mine)
        if ign and mine & ign and got == mine & ~ign:
            noncanon += 1
            continue
        bad2.append((w, by_word[w][1], "%08x" % got))
    print("check 2 (as of the harness's text): %d mismatches; plus %d bitmask immediates with ignored rotate "
          "bits set, which as encodes with those bits clear (expected, see docstring)" % (len(bad2), noncanon))
    for w, text, got in bad2[:50]:
        print("  %-36r harness 0x%s as 0x%s" % (text, w, got))
    sys.exit(1 if bad1 or bad2 else 0)

main()
