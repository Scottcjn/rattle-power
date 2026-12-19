#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""Does the replay check actually bite?  Break the reference interpreter in
one place at a time and count the disagreements the corpus then produces.
A mutation that produces none means the corpus does not exercise that
behaviour (or the check is vacuous there).

The interpreter (and the list of mutations) is chosen by the "arch" member
of the corpus header: ppc64le or aarch64.

usage: mutation_check.py CORPUS
"""
import json, os, sys, types
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, "..", "ref"))
import check

MUTATIONS_PPC64LE = [
    ("CA32 computed as CA", "    ca32 = full32 >> 32\n", "    ca32 = ca\n"),
    ("OV32 computed as OV", "    ov32 = ((a32 ^ r32) & (b32 ^ r32)) >> 31 & 1\n", "    ov32 = ov\n"),
    ("overflow does not set SO", "    if ov:\n        st.xer |= SO\n", ""),
    ("CR0 SO bit not copied from XER", "(1 if st.xer & SO else 0)", "0"),
    ("Rc compares unsigned", "    s = signed(result)\n", "    s = result\n"),
    ("addi/addis: r0 not special", "        base = g[f2] if f2 else 0\n", "        base = g[f2]\n"),
    ("isel: r0 not special", "(g[f2] if f2 else 0) if st.cr", "g[f2] if st.cr"),
    ("shift count uses 6 bits not 7", "            n = b & 127\n", "            n = b & 63\n"),
    ("srad: CA ignores shifted-out bits", "                    ca = s < 0 and (a & ((1 << n) - 1)) != 0\n", "                    ca = s < 0\n"),
    ("sradi: CA32 not set with CA", "        ca = s < 0 and (g[f1] & ((1 << sh) - 1)) != 0\n        set_carry(st, ca, ca)", "        ca = s < 0 and (g[f1] & ((1 << sh) - 1)) != 0\n        set_carry(st, ca, st.xer & CA32)"),
    ("mask does not wrap", "    return (from_bit(mb) | ~(from_bit(me) >> 1)) & M64", "    return 0"),
    ("rldic mask end ignores shift", 'name, res = "rldic", r & mask(mbe, 63 - sh)', 'name, res = "rldic", r & mask(mbe, 63)'),
    ("cmp ignores L", "                bits = 64 if l else 32\n", "                bits = 64\n"),
    ("cmpli sign-extends immediate", "            a, b = (a, imm) if l else (a & M32, imm)", "            a, b = (a, si) if l else (a & M32, si & M32)"),
    ("mulld overflow from 32-bit range", "ov = ov32 = 0 if -(1 << 63) <= p < (1 << 63) else 1", "ov = ov32 = 0 if -(1 << 31) <= p < (1 << 31) else 1"),
    ("mulhd as unsigned", "            res = (signed(a) * signed(b)) >> 64 & M64", "            res = (a * b) >> 64 & M64"),
    ("divd rounds toward minus infinity", "                q = abs(sa) // abs(sb)\n                res = (-q if (sa < 0) != (sb < 0) else q) & M64", "                res = (sa // sb) & M64"),
    ("subfe uses RA not ~RA", "            r = add3(na, b, cin)\n        elif name == \"addme\"", "            r = add3(a, b, cin)\n        elif name == \"addme\""),
    ("mtcrf writes all fields", "            st.cr = (st.cr & ~m | g[f1] & m) & M32", "            st.cr = g[f1] & M32"),
    ("cnttzd of zero gives 63", "res = 64 if a == 0 else", "res = 63 if a == 0 else"),
    ("extsw as extsh", "                res = sext(a, 32)", "                res = sext(a, 16)"),
    ("andis. does not record", "            g[f2] = g[f1] & v\n            record(st, g[f2])", "            g[f2] = g[f1] & v\n            if op == 28:\n                record(st, g[f2])"),
]

MUTATIONS_AARCH64 = [
    ("32-bit write keeps the upper half", "        st.gpr[r] = value & ones(size)          # a 32-bit write clears the upper half",
     "        st.gpr[r] = st.gpr[r] & ~ones(size) | value & ones(size)"),
    ("register 31 read as SP where it is zero", "    return 0 if r == 31 else st.gpr[r] & ones(size)", "    return st.gpr[r] & ones(size)"),
    ("write to zero register lands in SP", "    if r != 31:\n        st.gpr[r] = value & ones(size)          #", "    if True:\n        st.gpr[r] = value & ones(size)          #"),
    ("add/sub imm: Rn=31 read as zero", "        a = read_sp(st, rn, size)\n        res, fl = add_flags(a, ~imm", "        a = read_zr(st, rn, size)\n        res, fl = add_flags(a, ~imm"),
    ("add/sub imm: 'lsl #12' ignored", "        imm = bits(word, 21, 10) << (12 if word >> 22 & 1 else 0)", "        imm = bits(word, 21, 10)"),
    ("add/sub ext: Rn=31 read as zero", "            a = read_sp(st, rn, size)\n            b = extend_op", "            a = read_zr(st, rn, size)\n            b = extend_op"),
    ("add/sub ext: Rd=31 always zero register", "        if form == \"_ext\" and not setf:", "        if False:"),
    ("adds/subs ext: Rd=31 is SP", "        if form == \"_ext\" and not setf:", "        if form == \"_ext\":"),
    ("logical imm: Rd=31 is zero register", "        else:\n            write_sp(st, rd, res, size)\n        return (\"and\", \"orr\", \"eor\", \"ands\")",
     "        else:\n            write_zr(st, rd, res, size)\n        return (\"and\", \"orr\", \"eor\", \"ands\")"),
    ("C flag taken from bit 64 in 32-bit sums", "    if total >> size:\n        fl |= C_FLAG", "    if total >> 64:\n        fl |= C_FLAG"),
    ("V flag ignores the carry-in", "    if signed(x, size) + signed(y, size) + carry_in != signed(res, size):", "    if signed(x, size) + signed(y, size) != signed(res - carry_in & ones(size), size):"),
    ("N flag taken from bit 63 in 32-bit logic", "    return (N_FLAG if res >> (size - 1) else 0) |", "    return (N_FLAG if res >> 63 else 0) |"),
    ("ands/bics leave C set", "| (Z_FLAG if res == 0 else 0)\n\n\ndef shift_op", "| (Z_FLAG if res == 0 else 0) | C_FLAG\n\n\ndef shift_op"),
    ("asr as lsr", "        return (signed(value, size) >> amount) & ones(size)", "        return value >> amount"),
    ("variable shift count taken mod 64 in 32-bit", "res = shift_op(a, opcode - 8, b % size, size)", "res = shift_op(a, opcode - 8, b % 64, size) if b % 64 < size or opcode == 11 else (ones(size) if opcode == 10 and a >> (size - 1) else 0)"),
    ("extend: signed kinds zero-extend", "    if option & 4:\n        v = signed(v, width)\n", ""),
    ("extend: uxtb takes 16 bits", "    width = min((8, 16, 32, 64)[option & 3], size)", "    width = min((16, 16, 32, 64)[option & 3], size)"),
    ("bitmask: rotates left", "        if ((i % esize) + rot) % esize <= run:", "        if ((i % esize) - rot) % esize <= run:"),
    ("bitmask: element size 16 read as 32", "((5, 0b0), (4, 0b10), (3, 0b110)", "((5, 0b0), (5, 0b1), (3, 0b110)"),
    ("bitmask: element size 2 read as 4", "(2, 0b1110), (1, 0b11110)", "(2, 0b1110), (2, 0b1111)"),
    ("sbfm does not sign-extend", "    if mode == \"s\" and field >> (width - 1):", "    if False:"),
    ("bfm clears outside the field", "        return (old & ~(ones(width) << pos) | placed) & ones(size)", "        return placed"),
    ("bitfield: wrapped field placed at bit 0", "        width, pos = imms + 1, size - immr", "        width, pos = imms + 1, 0"),
    ("bitfield: extract width off by one", "        width, pos = imms - immr + 1, 0", "        width, pos = imms - immr + 2, 0"),
    ("condition hi ignores Z", "        r = c == 1 and z == 0                   # unsigned higher", "        r = c == 1"),
    ("condition gt ignores Z", "        r = n == v and z == 0                   # signed greater", "        r = n == v"),
    ("condition 15 means never", "        return True                             # 14 and 15 both mean \"always\"", "        return not cond & 1"),
    ("ccmp: failed condition leaves flags", "                fl = word & 15\n", "                fl = flags_in\n"),
    ("ccmp imm: immediate read as register", "            b = rm if immediate else read_zr(st, rm, size)", "            b = read_zr(st, rm, size)"),
    ("csinc/csneg forget the increment", "                if inc:\n                    res += 1", "                if inc:\n                    res += 0"),
    ("csinv/csneg forget the inversion", "                if op30:\n                    res = ~res", "                if op30:\n                    res = res"),
    ("adc/sbc ignore the carry", "            carry = flags_in >> 1 & 1", "            carry = 0"),
    ("udiv by zero gives all ones", "name, res = \"udiv\", a // b if b else 0", "name, res = \"udiv\", a // b if b else ones(size)"),
    ("sdiv by zero gives -1", "                    if sb == 0:\n                        res = 0", "                    if sb == 0:\n                        res = -1"),
    ("sdiv rounds toward minus infinity", "                        res = -q if (sa < 0) != (sb < 0) else q", "                        res = sa // sb"),
    ("sdiv: most negative / -1 gives 0", "                        q = abs(sa) // abs(sb)              # rounds toward zero", "                        q = abs(sa) // abs(sb) if (sa, sb) != (-(1 << (size - 1)), -1) else 0"),
    ("smulh as umulh", "write_zr(st, rd, (signed(a, 64) * signed(b, 64)) >> 64, 64)", "write_zr(st, rd, (a * b) >> 64, 64)"),
    ("msub adds", "c - a * b if o0 else c + a * b", "c + a * b"),
    ("movk clears the other quarters", "            res = read_zr(st, rd, size) & ~(0xffff << pos) | imm << pos", "            res = imm << pos"),
    ("movn as movz", "            res = ~(imm << pos)", "            res = imm << pos"),
    ("extr pairs the registers the other way", "pair = read_zr(st, rn, size) << size | read_zr(st, rm, size)", "pair = read_zr(st, rm, size) << size | read_zr(st, rn, size)"),
    ("cls counts the sign bit itself", "    for i in range(size - 2, -1, -1):", "    n = 1\n    for i in range(size - 2, -1, -1):"),
    ("clz in 32-bit counts from bit 63", "    return size - v.bit_length()", "    return 64 - v.bit_length()"),
    ("rev16 reverses the whole register", "name, res = \"rev16\" + sfx, reverse_bytes(a, size, 16)", "name, res = \"rev16\" + sfx, reverse_bytes(a, size, size)"),
    ("rev32 reverses the whole register", "(\"rev32_x\", reverse_bytes(a, 64, 32))", "(\"rev32_x\", reverse_bytes(a, 64, 64))"),
    ("rbit as byte reversal", "name, res = \"rbit\" + sfx, reverse_bits(a, size)", "name, res = \"rbit\" + sfx, reverse_bytes(a, size, size)"),
    ("adr drops the low two offset bits", "off = signed(bits(word, 23, 5) << 2 | bits(word, 30, 29), 21)", "off = signed(bits(word, 23, 5) << 2, 21)"),
    ("adr offset not sign-extended", "off = signed(bits(word, 23, 5) << 2 | bits(word, 30, 29), 21)", "off = bits(word, 23, 5) << 2 | bits(word, 30, 29)"),
    ("msr nzcv keeps bit 27", "        st.nzcv = read_zr(st, rd, 64) & 0xf0000000", "        st.nzcv = read_zr(st, rd, 64) & 0xf8000000"),
    ("mrs nzcv returns the flags in bits 3:0", "        write_zr(st, rd, st.nzcv & 0xf0000000, 64)", "        write_zr(st, rd, st.nzcv >> 28, 64)"),
    ("bic/orn/eon do not invert", "        if invert:\n            b = ~b & ones(size)", "        if invert:\n            b = b & ones(size)"),
    ("ror by immediate rotates left", "    return ((value >> amount) | (value << (size - amount))) & ones(size)", "    return ((value << amount) | (value >> (size - amount))) & ones(size)"),
    ("eor imm as orr imm", "res = a | imm if opc == 1 else a ^ imm if opc == 2 else a & imm", "res = a | imm if opc in (1, 2) else a & imm"),
]
PER_ARCH = {
    "ppc64le": ("ppc64_ref.py", MUTATIONS_PPC64LE),
    "aarch64": ("aarch64_ref.py", MUTATIONS_AARCH64),
}

def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    with check.open_corpus(sys.argv[1]) as f:
        header = json.loads(f.readline())
    if header.get("type") != "header" or header.get("arch") not in PER_ARCH:
        sys.exit("cannot tell the architecture from the first record")
    ref_file, MUTATIONS = PER_ARCH[header["arch"]]
    SRC = open(os.path.join(here, "..", "ref", ref_file)).read()
    survivors = 0
    for name, old, new in MUTATIONS:
        if SRC.count(old) != 1:
            sys.exit("mutation %r: pattern occurs %d times" % (name, SRC.count(old)))
        mod = types.ModuleType("mutant")
        exec(compile(SRC.replace(old, new), "mutant", "exec"), mod.__dict__)
        _, problems, _ = check.run(sys.argv[1], max_show=0, step_fn=mod.step, quiet=True)
        n = sum(problems.values())
        survivors += n == 0
        print("%-40s %6d disagreements%s" % (name, n, "" if n else "   <-- NOT DETECTED"))
    print("%d mutations, %d not detected" % (len(MUTATIONS), survivors))
    sys.exit(1 if survivors else 0)

main()
