#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
"""Checks that every word of code in an executable made for mips64 is a MIPS III instruction.

level.py EXECUTABLE...

Each different word of the section `.text` goes through LLVM's disassembler, held to `mips3`, and
must also be one of the forms in Encode.antt, which encoder.py has compared with LLVM's assembler held
to `mips3`. (The disassembler alone lets a few later ones by: `pref`, `rdhwr`, `bc1t $fcc1`.) Three
things in it are no instructions and are allowed, by their exact bytes: the runtime's 32 bytes of
`struct sigaction`, which upstream's linker puts among the code, the word 0xEC000000, which
`Machine.illegal` puts where nothing may go on, and the table of error numbers inside `Machine.answer`.
First a few instructions of later levels are tried, which must be refused.

It also looks for neighbours that MIPS III forbids and qemu doesn't mind: a float comparison right before a
branch on it, a move to or from a float register right before a use of what it moved, and a multiply or
divide within two instructions of a read of HI or LO.
"""
import os, re, struct, subprocess, sys

here = os.path.dirname(os.path.realpath(__file__))
machine = open(os.path.join(here, "../../targets/mips64/Machine.antt"), encoding="utf-8").read()
table = bytes(map(int, re.findall(r"\d+", re.search(r"error_numbers = \[(.*?)\]", machine, re.S)[1])))
ILLEGAL = 0xEC000000

encode = open(os.path.join(here, "../../targets/mips64/Encode.antt"), encoding="utf-8").read()
SPECIAL = {int(x, 16) for x in re.findall(r"= special (0x\w+)", encode)} | {0x0C, 0x0D, 0x0F}
IMMEDIATE = {int(x, 16) for x in re.findall(r"= immediate (0x\w+)", encode)} - {1}
ARITHMETIC = {int(x, 16) for x in re.findall(r"= float format .* (0x\w+)", encode)}

def is_ours(w):
    op, rs, rt, low = w >> 26, w >> 21 & 31, w >> 16 & 31, w & 63
    if op == 0:
        return low in SPECIAL and (low not in (0x0C, 0x0D, 0x0F) or w == low) and (rs == 0 or low not in SHIFTS)
    if op == 1:
        return rt in (1, 17)
    if op == 0x11:
        if rs in (0, 1, 4, 5):
            return w & 0x7FF == 0
        return rt in (0, 1) if rs == 8 else rs in (16, 17, 21) and low in ARITHMETIC and (low < 0x30 or w & 0x7C0 == 0)
    return op in IMMEDIATE

SHIFTS = (0x00, 0x38, 0x3A, 0x3C, 0x3E, 0x3F)  # bits 21 to 25 are 0; a later level has rotations there

def refused(words, level="mips3"):
    """Those words that aren't ours, or that LLVM can't disassemble at that level."""
    words, bad = sorted(words), {w for w in words if not is_ours(w)}
    for start in range(0, len(words), 20000):
        some = words[start:start + 20000]
        text = "".join(" ".join(f"0x{b:02x}" for b in struct.pack("<I", w)) + "\n" for w in some)
        out = subprocess.run(["llvm-mc-20", "-disassemble", "-triple=mips64el-linux-gnuabi64", f"-mcpu={level}"],
                             input=text, capture_output=True, text=True)
        lines = [int(n) for n in re.findall(r"<stdin>:(\d+):\d+: warning: (?:invalid|potentially undefined)", out.stderr)]
        if len(out.stdout.splitlines()) - out.stdout.count(".text") + len(lines) < len(some):
            sys.exit("llvm-mc said less than one thing for each word")
        bad |= {some[n - 1] for n in lines}
    return bad

NEWER = """movz $1, $2, $3|movn $1, $2, $3|movt $1, $2, $fcc0|pref 0, 0($1)|madd.d $f0, $f2, $f4, $f6|ldxc1 $f0, $1($2)
mul $1, $2, $3|clz $1, $2|dclz $1, $2|madd $1, $2|rdhwr $1, $29|seb $1, $2|seh $1, $2|wsbh $1, $2|dsbh $1, $2
dext $1, $2, 3, 4|dins $1, $2, 3, 4|rotr $1, $2, 3|drotr $1, $2, 3|ext $1, $2, 3, 4|movz.d $f0, $f2, $3|bc1t $fcc1, 8"""
newer = []
for line in re.split(r"[|\n]", NEWER):
    out = subprocess.run(["llvm-mc-20", "-triple=mips64el-linux-gnuabi64", "-mcpu=mips64r2", "-show-encoding"],
                         input=line + "\n", capture_output=True, text=True).stdout
    newer.append(int.from_bytes(bytes(int(b, 16) for b in re.search(r"encoding: \[([^\]]*)\]", out)[1].split(",")), "little"))
let_by = set(newer) - refused(set(newer))
if let_by:
    sys.exit("the check let by: " + " ".join(f"{w:08x}" for w in let_by))

def close(words):
    """Neighbours that need an instruction between them, in the order of the code."""
    found = []
    for i, w in enumerate(words[:-2]):
        op, rs, rt, rd, low = w >> 26, w >> 21 & 31, w >> 16 & 31, w >> 11 & 31, w & 63
        v = words[i + 1]
        vop, vrs, vrt, vrd = v >> 26, v >> 21 & 31, v >> 16 & 31, v >> 11 & 31
        if op == 0x11 and rs >= 16 and low >= 0x30 and vop == 0x11 and vrs == 8:
            found.append("compare, branch")
        if op == 0x11 and rs in (4, 5) and vop == 0x11 and (
                vrs in (0, 1) and vrd == rd or vrs >= 16 and (vrd == rd or vrt == rd and v & 0x20 == 0 or vrt == rd and v & 63 >= 0x30)):
            found.append("move to a float register, use")
        if op == 0x11 and rs in (0, 1) and rt and (vrs == rt and vop not in (1, 0x11) or vrs == rt and vop == 1
                or vrt == rt and (vop in (0, 4, 5) or vop >= 0x28) or vop == 0x11 and vrs in (4, 5) and vrt == rt):
            found.append("move from a float register, use")
        if op == 0 and low in (0x10, 0x12) and any(x >> 26 == 0 and 0x18 <= x & 63 <= 0x1F for x in words[i + 1:i + 3]):
            found.append("HI or LO, multiply")
    return found

failed = False
for path in sys.argv[1:]:
    image = open(path, "rb").read()
    sections, names = struct.unpack_from("<Q", image, 40)[0], struct.unpack_from("<H", image, 62)[0]
    heads = [struct.unpack_from("<IIQQQQ", image, sections + 64 * i) for i in range(4)]
    _, _, _, _, at, size = next(h for h in heads if image[heads[names][4] + h[0]:].startswith(b".text\0"))
    code = image[at:at + size]
    tables = code.count(table)
    code = code.replace(table, b"")
    action = bytes(8) + b"\1" + bytes(23)
    if code.count(action) > 1:
        sys.exit(f"{path}: more than one place looks like the runtime's struct sigaction")
    code = code.replace(action, b"")
    if len(code) % 4:
        sys.exit(f"{path}: the code is no whole number of words")
    words = struct.unpack(f"<{len(code) // 4}I", code)
    bad = refused(set(words) - {ILLEGAL})
    near = close(words)
    failed |= bool(bad or near)
    print(f"{os.path.basename(path)}: {len(words)} words, {len(set(words))} different, {words.count(ILLEGAL)} illegal "
          f"on purpose, {tables} tables; {len(bad)} not MIPS III " + " ".join(f"{w:08x}" for w in sorted(bad)[:10])
          + "; too close: " + (", ".join(f"{near.count(k)} of {k!r}" for k in sorted(set(near))) or "none"))
sys.exit(1 if failed else 0)
