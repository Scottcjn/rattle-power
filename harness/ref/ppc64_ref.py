#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""Small reference interpreter for the milestone-1 subset of 64-bit POWER
(user-mode fixed-point instructions without storage access or branches).

Written from the meaning of Power ISA 3.0C Book I (sections cited at each
group), in 64-bit mode.  It decodes the instruction WORD itself; it does
not use the harness's mnemonic or operand list, so that the two can be
compared.  It is a sanity check on the trace corpus, not a formal model.

step(word, state) returns (mnemonic, new_state, undef) where undef is
{"gpr": set of register numbers, "cr": mask, "xer": mask} naming result
bits the ISA leaves undefined.  Raises Undecodable for any word outside
the subset (including words with reserved bits set).
"""

M64 = (1 << 64) - 1
M32 = (1 << 32) - 1
MIN64 = 1 << 63

# XER bits as masks of the 64-bit register value (ISA bit n = 1 << (63-n)).
SO, OV, CA = 1 << 31, 1 << 30, 1 << 29          # ISA bits 32, 33, 34
OV32, CA32 = 1 << 19, 1 << 18                   # ISA bits 44, 45
# Bits that keep a written value in problem state (3.2.2 with 1.3.3):
# SO OV CA, OV32 CA32, bits 48:55, bits 57:63.  All others read as zero.
XER_KEEP = SO | OV | CA | OV32 | CA32 | 0xFF00 | 0x7F


class Undecodable(Exception):
    pass


class State:
    __slots__ = ("gpr", "cr", "xer", "lr", "ctr")

    def __init__(self, gpr, cr, xer, lr, ctr):
        self.gpr, self.cr, self.xer, self.lr, self.ctr = list(gpr), cr, xer, lr, ctr

    def copy(self):
        return State(self.gpr, self.cr, self.xer, self.lr, self.ctr)


def signed(v, bits=64):
    return v - (1 << bits) if v >> (bits - 1) & 1 else v


def sext(v, bits):
    return signed(v & ((1 << bits) - 1), bits) & M64


def add3(a, b, cin):
    """a + b + cin on 64 bits: (result, carry, carry32, overflow, overflow32).
    carry/overflow are those of the 64-bit sum, the *32 ones those of the
    sum of the low 32 bits (3.3.9 introduction, 3.2.2)."""
    full = a + b + cin
    res = full & M64
    ca = full >> 64
    a32, b32 = a & M32, b & M32
    full32 = a32 + b32 + cin
    r32 = full32 & M32
    ca32 = full32 >> 32
    ov = ((a ^ res) & (b ^ res)) >> 63 & 1
    ov32 = ((a32 ^ r32) & (b32 ^ r32)) >> 31 & 1
    return res, ca, ca32, ov, ov32


def set_bits(value, mask, on):
    return value | mask if on else value & ~mask


def set_carry(st, ca, ca32):
    st.xer = set_bits(set_bits(st.xer, CA, ca), CA32, ca32)


def set_overflow(st, ov, ov32):
    st.xer = set_bits(set_bits(st.xer, OV, ov), OV32, ov32)
    if ov:
        st.xer |= SO


def cr_field(st, n, lt, gt, eq):
    """Write CR field n (0 = most significant nibble); 4th bit copies SO."""
    v = (8 if lt else 0) | (4 if gt else 0) | (2 if eq else 0) | (1 if st.xer & SO else 0)
    shift = 4 * (7 - n)
    st.cr = (st.cr & ~(0xF << shift) | v << shift) & M32


def record(st, result):
    """Rc=1: CR field 0 from the 64-bit result compared with zero (3.3.8)."""
    s = signed(result)
    cr_field(st, 0, s < 0, s > 0, s == 0)


def rotl(v, n):
    n &= 63
    return (v << n | v >> (64 - n)) & M64 if n else v


def mask(mb, me):
    """Ones from ISA bit mb through ISA bit me inclusive, wrapping around
    when mb > me (3.3.14)."""
    def from_bit(b):            # ones at ISA bits b..63
        return M64 >> b
    if mb <= me:
        return from_bit(mb) & ~(from_bit(me) >> 1) & M64
    return (from_bit(mb) | ~(from_bit(me) >> 1)) & M64


# opcode 31, XO-form (9-bit extended opcode, OE bit above it)
XO = {266: "add", 40: "subf", 10: "addc", 8: "subfc", 138: "adde", 136: "subfe",
      234: "addme", 232: "subfme", 202: "addze", 200: "subfze", 104: "neg",
      233: "mulld", 73: "mulhd", 9: "mulhdu", 489: "divd", 457: "divdu"}
XO_NO_OE = {"mulhd", "mulhdu"}
XO_ONE_OPERAND = {"addme", "subfme", "addze", "subfze", "neg"}
# opcode 31, X-form (10-bit extended opcode)
X = {28: "and", 444: "or", 316: "xor", 476: "nand", 124: "nor", 60: "andc", 412: "orc", 284: "eqv",
     954: "extsb", 922: "extsh", 986: "extsw", 58: "cntlzd", 570: "cnttzd", 506: "popcntd",
     27: "sld", 539: "srd", 794: "srad", 0: "cmp", 32: "cmpl", 19: "mfcr", 144: "mtcrf",
     339: "mfspr", 467: "mtspr"}
X_ONE_SOURCE = {"extsb", "extsh", "extsw", "cntlzd", "cnttzd", "popcntd"}
SPR = {1: "xer", 8: "lr", 9: "ctr"}
assert all(k & 31 != 15 for k in X) and all(k & 31 != 15 for k in XO)      # isel's slot
assert not (set(X) & set(XO)) and not (set(X) & {k + 512 for k in XO})


def step(word, st0):
    st = st0.copy()
    g = st.gpr
    undef = {"gpr": set(), "cr": 0, "xer": 0}
    op = word >> 26
    f1, f2, f3 = word >> 21 & 31, word >> 16 & 31, word >> 11 & 31     # ISA bits 6:10, 11:15, 16:20
    imm = word & 0xFFFF
    si = sext(imm, 16)
    rc = word & 1

    # ---- D-form arithmetic (3.3.9) ----
    if op in (14, 15):
        base = g[f2] if f2 else 0
        g[f1] = (base + (si if op == 14 else si << 16)) & M64
        return ("addi" if op == 14 else "addis"), st, undef
    if op in (12, 13):
        g[f1], ca, ca32, _, _ = add3(g[f2], si, 0)
        set_carry(st, ca, ca32)
        if op == 13:
            record(st, g[f1])
        return ("addic" if op == 12 else "addic."), st, undef
    if op == 8:
        g[f1], ca, ca32, _, _ = add3(~g[f2] & M64, si, 1)
        set_carry(st, ca, ca32)
        return "subfic", st, undef
    if op == 7:
        g[f1] = (signed(g[f2]) * signed(si)) & M64
        return "mulli", st, undef

    # ---- D-form compare (3.3.10) ----
    if op in (11, 10):
        if word >> 22 & 1:
            raise Undecodable("reserved bit in compare")
        bf, l = f1 >> 2, f1 & 1
        a = g[f2]
        if op == 11:
            a, b = (signed(a), signed(si)) if l else (signed(a & M32, 32), signed(si))
        else:
            a, b = (a, imm) if l else (a & M32, imm)
        cr_field(st, bf, a < b, a > b, a == b)
        return ("cmpi" if op == 11 else "cmpli"), st, undef

    # ---- D-form logical (3.3.13); RS is field 1, RA field 2 ----
    if 24 <= op <= 29:
        name = {24: "ori", 25: "oris", 26: "xori", 27: "xoris", 28: "andi.", 29: "andis."}[op]
        v = imm << 16 if op in (25, 27, 29) else imm
        if op in (24, 25):
            g[f2] = g[f1] | v
        elif op in (26, 27):
            g[f2] = g[f1] ^ v
        else:
            g[f2] = g[f1] & v
            record(st, g[f2])
        return name, st, undef

    # ---- rotate doubleword (3.3.14.1.1) ----
    if op == 30:
        mbe = (word >> 6 & 31) | (word >> 5 & 1) << 5
        if word >> 4 & 1:                     # MDS-form: rldcl / rldcr
            xo4 = word >> 1 & 15
            if xo4 != 8:
                raise Undecodable("opcode 30 extended %d" % xo4)
            name = "rldcl"
            res = rotl(g[f1], g[f3] & 63) & mask(mbe, 63)
        else:
            xo3 = word >> 2 & 7
            sh = f3 | (word >> 1 & 1) << 5
            r = rotl(g[f1], sh)
            if xo3 == 0:
                name, res = "rldicl", r & mask(mbe, 63)
            elif xo3 == 1:
                name, res = "rldicr", r & mask(0, mbe)
            elif xo3 == 2:
                name, res = "rldic", r & mask(mbe, 63 - sh)
            else:
                m = mask(mbe, 63 - sh)
                name, res = "rldimi", (r & m) | (g[f2] & ~m & M64)
        g[f2] = res
        if rc:
            record(st, res)
        return name + ("." if rc else ""), st, undef

    if op != 31:
        raise Undecodable("primary opcode %d" % op)

    # ---- isel (3.3.12) ----
    if word >> 1 & 31 == 15:
        if rc:
            raise Undecodable("reserved bit in isel")
        bc = word >> 6 & 31
        g[f1] = (g[f2] if f2 else 0) if st.cr >> (31 - bc) & 1 else g[f3]
        return "isel", st, undef

    xo10 = word >> 1 & 0x3FF

    # ---- sradi (XS-form, 3.3.14.2.1) ----
    if xo10 >> 1 == 413:
        sh = f3 | (word >> 1 & 1) << 5
        s = signed(g[f1])
        g[f2] = (s >> sh) & M64
        ca = s < 0 and (g[f1] & ((1 << sh) - 1)) != 0
        set_carry(st, ca, ca)
        if rc:
            record(st, g[f2])
        return "sradi" + ("." if rc else ""), st, undef

    if xo10 in X:
        name = X[xo10]
        if name in ("cmp", "cmpl"):                                   # 3.3.10
            if rc or word >> 22 & 1:
                raise Undecodable("reserved bit in compare")
            bf, l = f1 >> 2, f1 & 1
            a, b = g[f2], g[f3]
            if not l:
                a, b = a & M32, b & M32
            if name == "cmp":
                bits = 64 if l else 32
                a, b = signed(a, bits), signed(b, bits)
            cr_field(st, bf, a < b, a > b, a == b)
            return name, st, undef
        if name == "mfcr":                                            # 3.3.17
            if rc or f2 or f3:
                raise Undecodable("mfcr with reserved bits (or mfocrf)")
            g[f1] = st.cr & M32
            return name, st, undef
        if name == "mtcrf":                                           # 3.3.17
            if rc or word >> 11 & 1:
                raise Undecodable("reserved bit in mtcrf")
            fxm = word >> 12 & 0xFF
            m = 0
            for i in range(8):
                if fxm >> (7 - i) & 1:
                    m |= 0xF << 4 * (7 - i)
            if word >> 20 & 1:                # mtocrf: exactly one field
                name = "mtocrf"
                if bin(fxm).count("1") != 1:
                    undef["cr"] = M32
            st.cr = (st.cr & ~m | g[f1] & m) & M32
            return name, st, undef
        if name in ("mfspr", "mtspr"):                                # 3.3.17
            if rc:
                raise Undecodable("reserved bit in mfspr/mtspr")
            n = f2 | f3 << 5
            if n not in SPR:
                raise Undecodable("SPR %d" % n)
            which = SPR[n]
            if name == "mfspr":
                g[f1] = getattr(st, which)
                return "mf" + which, st, undef
            v = g[f1]
            if which == "xer":
                v &= XER_KEEP
            setattr(st, which, v)
            return "mt" + which, st, undef
        # remaining X-form: RS = field 1, RA = field 2, RB = field 3
        a, b = g[f1], g[f3]
        if name in X_ONE_SOURCE:
            if f3 or (name == "popcntd" and rc):
                raise Undecodable("reserved bits in " + name)
            if name == "extsb":
                res = sext(a, 8)
            elif name == "extsh":
                res = sext(a, 16)
            elif name == "extsw":
                res = sext(a, 32)
            elif name == "cntlzd":
                res = 64 - a.bit_length()
            elif name == "cnttzd":
                res = 64 if a == 0 else (a & -a).bit_length() - 1
            else:
                res = bin(a).count("1")
        elif name == "and":
            res = a & b
        elif name == "or":
            res = a | b
        elif name == "xor":
            res = a ^ b
        elif name == "nand":
            res = ~(a & b) & M64
        elif name == "nor":
            res = ~(a | b) & M64
        elif name == "andc":
            res = a & ~b & M64
        elif name == "orc":
            res = (a | ~b) & M64
        elif name == "eqv":
            res = ~(a ^ b) & M64
        else:                                                         # shifts, 3.3.14.2.1
            n = b & 127
            if name == "sld":
                res = (a << n) & M64 if n < 64 else 0
            elif name == "srd":
                res = a >> n if n < 64 else 0
            else:
                s = signed(a)
                if n < 64:
                    res = (s >> n) & M64
                    ca = s < 0 and (a & ((1 << n) - 1)) != 0
                else:
                    res = M64 if s < 0 else 0
                    ca = s < 0
                set_carry(st, ca, ca)
        g[f2] = res
        if rc:
            record(st, res)
        return name + ("." if rc else ""), st, undef

    # ---- XO-form arithmetic (3.3.9, 3.3.9.1) ----
    xo9 = xo10 & 0x1FF
    oe = word >> 10 & 1
    if xo9 not in XO:
        raise Undecodable("opcode 31 extended %d" % xo10)
    name = XO[xo9]
    if oe and name in XO_NO_OE:
        raise Undecodable("reserved bit in " + name)
    if name in XO_ONE_OPERAND and f3:
        raise Undecodable("reserved bits in " + name)
    a, b = g[f2], g[f3]
    na = ~a & M64
    cin = 1 if st.xer & CA else 0
    carry = None
    result_undefined = False
    if name == "add":
        res, _, _, ov, ov32 = add3(a, b, 0)
    elif name == "subf":
        res, _, _, ov, ov32 = add3(na, b, 1)
    elif name == "neg":
        res, _, _, ov, ov32 = add3(na, 0, 1)
    else:
        if name == "addc":
            r = add3(a, b, 0)
        elif name == "subfc":
            r = add3(na, b, 1)
        elif name == "adde":
            r = add3(a, b, cin)
        elif name == "subfe":
            r = add3(na, b, cin)
        elif name == "addme":
            r = add3(a, M64, cin)
        elif name == "subfme":
            r = add3(na, M64, cin)
        elif name == "addze":
            r = add3(a, 0, cin)
        elif name == "subfze":
            r = add3(na, 0, cin)
        else:
            r = None
        if r is not None:
            res, ca, ca32, ov, ov32 = r
            carry = (ca, ca32)
        elif name == "mulld":
            p = signed(a) * signed(b)
            res = p & M64
            ov = ov32 = 0 if -(1 << 63) <= p < (1 << 63) else 1
        elif name == "mulhd":
            res = (signed(a) * signed(b)) >> 64 & M64
        elif name == "mulhdu":
            res = (a * b) >> 64
        elif name == "divd":
            if b == 0 or (a == MIN64 and b == M64):
                result_undefined, res, ov, ov32 = True, 0, 1, 1
            else:
                sa, sb = signed(a), signed(b)
                q = abs(sa) // abs(sb)
                res = (-q if (sa < 0) != (sb < 0) else q) & M64
                ov = ov32 = 0
        else:  # divdu
            if b == 0:
                result_undefined, res, ov, ov32 = True, 0, 1, 1
            else:
                res, ov, ov32 = a // b, 0, 0
    g[f1] = res
    if carry:
        set_carry(st, *carry)
    if oe:
        set_overflow(st, ov, ov32)
    if rc:
        record(st, res)
    if result_undefined:
        undef["gpr"].add(f1)
        if rc:
            undef["cr"] = 0xE0000000      # CR0 LT GT EQ; its SO bit is defined
    return name + ("o" if oe else "") + ("." if rc else ""), st, undef
