#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""Small reference interpreter for the milestone-1 subset of A64 (AArch64
user-mode integer instructions without memory access or branches).

Written from the meaning of the architecture, in this project's own words
and code; see PROVENANCE.md for what was and was not consulted.  It decodes
the instruction WORD itself; it does not use the harness's row name or
operand list, so that the two can be compared.  It is a sanity check on
the trace corpus, not a formal model.

State: gpr[0..30] = X0..X30, gpr[31] = SP, nzcv = the flags in bits 31:28.

step(word, state, pc=0) returns (row_name, new_state, info) where info is
{"gpr": set(), "nzcv": 0, "pcrel": set of registers whose result is an
address relative to `pc`}.  Nothing in this subset is undefined, so "gpr"
and "nzcv" are always empty.  Raises Undecodable for any word outside the
subset (including unallocated encodings inside the groups it knows).
"""

M64 = (1 << 64) - 1
M32 = (1 << 32) - 1
SPECIALS = ("nzcv",)
N_FLAG, Z_FLAG, C_FLAG, V_FLAG = 8, 4, 2, 1     # as a 4-bit number, N first


class Undecodable(Exception):
    pass


class State:
    __slots__ = ("gpr", "nzcv")

    def __init__(self, gpr, nzcv):
        self.gpr, self.nzcv = list(gpr), nzcv

    def copy(self):
        return State(self.gpr, self.nzcv)


def gpr_name(i):
    return "sp" if i == 31 else "x%d" % i


def ones(n):
    return (1 << n) - 1


def signed(v, bits):
    return v - (1 << bits) if v >> (bits - 1) & 1 else v


def bits(word, hi, lo):
    return (word >> lo) & ones(hi - lo + 1)


# ---- register access: number 31 is the zero register or the stack pointer,
# ---- depending on the instruction; each access says which.

def read_zr(st, r, size):
    return 0 if r == 31 else st.gpr[r] & ones(size)


def read_sp(st, r, size):
    return st.gpr[r] & ones(size)               # gpr[31] is SP


def write_zr(st, r, value, size):
    if r != 31:
        st.gpr[r] = value & ones(size)          # a 32-bit write clears the upper half


def write_sp(st, r, value, size):
    st.gpr[r] = value & ones(size)


# ---- arithmetic helpers

def add_flags(x, y, carry_in, size):
    """x + y + carry_in on `size` bits: (result, flags nibble)."""
    total = x + y + carry_in
    res = total & ones(size)
    fl = 0
    if res >> (size - 1):
        fl |= N_FLAG
    if res == 0:
        fl |= Z_FLAG
    if total >> size:
        fl |= C_FLAG
    if signed(x, size) + signed(y, size) + carry_in != signed(res, size):
        fl |= V_FLAG
    return res, fl


def logic_flags(res, size):
    return (N_FLAG if res >> (size - 1) else 0) | (Z_FLAG if res == 0 else 0)


def shift_op(value, kind, amount, size):
    """kind 0: left, 1: logical right, 2: arithmetic right, 3: rotate right."""
    value &= ones(size)
    if kind == 0:
        return (value << amount) & ones(size)
    if kind == 1:
        return value >> amount
    if kind == 2:
        return (signed(value, size) >> amount) & ones(size)
    amount %= size
    return ((value >> amount) | (value << (size - amount))) & ones(size)


def extend_op(value, option, left, size):
    """Take the low 8/16/32/64 bits (never more than the operation size),
    zero- or sign-extend, then shift left."""
    width = min((8, 16, 32, 64)[option & 3], size)
    v = value & ones(width)
    if option & 4:
        v = signed(v, width)
    return (v << left) & ones(size)


def bitmask_immediate(n, immr, imms, size):
    """A run of ones inside an element, rotated right, the element repeated.
    Bit i of the value is set when its position inside the element, moved
    left by the rotation, falls inside the run."""
    if n:
        if size == 32:
            raise Undecodable("bitmask immediate with N=1 in a 32-bit instruction")
        esize = 64
    else:
        esize = None
        for log2, prefix in ((5, 0b0), (4, 0b10), (3, 0b110), (2, 0b1110), (1, 0b11110)):
            if imms >> log2 == prefix:
                esize = 1 << log2
        if esize is None:
            raise Undecodable("bitmask immediate: no element size")
    run = imms & (esize - 1)                    # run length - 1
    rot = immr & (esize - 1)
    if run == esize - 1:
        raise Undecodable("bitmask immediate: run fills the element")
    value = 0
    for i in range(size):
        if ((i % esize) + rot) % esize <= run:
            value |= 1 << i
    return value


def bitfield_move(src, old, immr, imms, size, mode):
    """mode 'u': rest zero; 's': bits above the field copy its top bit;
    'k': bits outside the field keep the old destination value."""
    if imms >= immr:                            # extract a field, put it at bit 0
        width, pos = imms - immr + 1, 0
        field = (src >> immr) & ones(width)
    else:                                       # take the low bits, put them higher up
        width, pos = imms + 1, size - immr
        field = src & ones(width)
    placed = field << pos
    if mode == "k":
        return (old & ~(ones(width) << pos) | placed) & ones(size)
    if mode == "s" and field >> (width - 1):
        placed |= ones(size) & ~ones(pos + width)
    return placed


def condition_holds(cond, nzcv):
    n, z, c, v = nzcv >> 3 & 1, nzcv >> 2 & 1, nzcv >> 1 & 1, nzcv & 1
    base = cond >> 1
    if base == 0:
        r = z == 1                              # equal
    elif base == 1:
        r = c == 1                              # carry set / unsigned higher or same
    elif base == 2:
        r = n == 1                              # negative
    elif base == 3:
        r = v == 1                              # overflow
    elif base == 4:
        r = c == 1 and z == 0                   # unsigned higher
    elif base == 5:
        r = n == v                              # signed greater or equal
    elif base == 6:
        r = n == v and z == 0                   # signed greater
    else:
        return True                             # 14 and 15 both mean "always"
    return r != bool(cond & 1)                  # odd codes are the opposites


def reverse_bits(v, size):
    out = 0
    for i in range(size):
        if v >> i & 1:
            out |= 1 << (size - 1 - i)
    return out


def reverse_bytes(v, size, group):
    """Reverse the byte order inside every `group`-bit piece."""
    out = 0
    for base in range(0, size, group):
        piece = (v >> base) & ones(group)
        nbytes = group // 8
        swapped = int.from_bytes(piece.to_bytes(nbytes, "little"), "big")
        out |= swapped << base
    return out


def leading_zeros(v, size):
    return size - v.bit_length()


def leading_sign_bits(v, size):
    top = v >> (size - 1)
    n = 0
    for i in range(size - 2, -1, -1):
        if v >> i & 1 != top:
            break
        n += 1
    return n


def step(word, st_in, pc=0):
    st = st_in.copy()
    info = {"gpr": set(), "nzcv": 0, "pcrel": set()}
    sf = word >> 31
    size = 64 if sf else 32
    sfx = "_x" if sf else "_w"
    rd, rn, rm = bits(word, 4, 0), bits(word, 9, 5), bits(word, 20, 16)
    flags_in = st.nzcv >> 28 & 15

    def set_flags(fl):
        st.nzcv = fl << 28

    # ---- the flags as a system register
    if word & ~31 == 0xd53b4200:
        write_zr(st, rd, st.nzcv & 0xf0000000, 64)
        return "mrs_nzcv", st, info
    if word & ~31 == 0xd51b4200:
        st.nzcv = read_zr(st, rd, 64) & 0xf0000000
        return "msr_nzcv", st, info

    group = bits(word, 28, 23)

    # ---- PC-relative address
    if word >> 31 == 0 and bits(word, 28, 24) == 0b10000:
        off = signed(bits(word, 23, 5) << 2 | bits(word, 30, 29), 21)
        write_zr(st, rd, pc + off, 64)
        if rd != 31:
            info["pcrel"].add(rd)
        return "adr", st, info

    # ---- add / subtract with a 12-bit immediate
    if group == 0b100010:
        sub, setf = word >> 30 & 1, word >> 29 & 1
        imm = bits(word, 21, 10) << (12 if word >> 22 & 1 else 0)
        a = read_sp(st, rn, size)
        res, fl = add_flags(a, ~imm & ones(size), 1, size) if sub else add_flags(a, imm, 0, size)
        if setf:
            write_zr(st, rd, res, size)
            set_flags(fl)
        else:
            write_sp(st, rd, res, size)
        return ("sub" if sub else "add") + ("s" if setf else "") + "_imm" + sfx, st, info

    # ---- logical with a bitmask immediate
    if group == 0b100100:
        opc = bits(word, 30, 29)
        imm = bitmask_immediate(word >> 22 & 1, bits(word, 21, 16), bits(word, 15, 10), size)
        a = read_zr(st, rn, size)
        res = a | imm if opc == 1 else a ^ imm if opc == 2 else a & imm
        if opc == 3:
            write_zr(st, rd, res, size)
            set_flags(logic_flags(res, size))
        else:
            write_sp(st, rd, res, size)
        return ("and", "orr", "eor", "ands")[opc] + "_imm" + sfx, st, info

    # ---- move wide
    if group == 0b100101:
        opc, hw, imm = bits(word, 30, 29), bits(word, 22, 21), bits(word, 20, 5)
        if opc == 1:
            raise Undecodable("move wide: unallocated opc")
        if not sf and hw > 1:
            raise Undecodable("move wide: quarter outside a 32-bit register")
        pos = 16 * hw
        if opc == 0:
            res = ~(imm << pos)
        elif opc == 2:
            res = imm << pos
        else:
            res = read_zr(st, rd, size) & ~(0xffff << pos) | imm << pos
        write_zr(st, rd, res, size)
        return ("movn", None, "movz", "movk")[opc] + sfx, st, info

    # ---- bitfield move
    if group == 0b100110:
        opc, nbit, immr, imms = bits(word, 30, 29), word >> 22 & 1, bits(word, 21, 16), bits(word, 15, 10)
        if opc == 3 or nbit != sf or (not sf and (immr > 31 or imms > 31)):
            raise Undecodable("bitfield: unallocated")
        src = read_zr(st, rn, size)
        res = bitfield_move(src, read_zr(st, rd, size), immr, imms, size, "sku"[opc])
        write_zr(st, rd, res, size)
        return ("sbfm", "bfm", "ubfm")[opc] + sfx, st, info

    # ---- extract from a pair of registers
    if group == 0b100111:
        nbit, lsb = word >> 22 & 1, bits(word, 15, 10)
        if bits(word, 30, 29) or word >> 21 & 1 or nbit != sf or (not sf and lsb > 31):
            raise Undecodable("extract: unallocated")
        pair = read_zr(st, rn, size) << size | read_zr(st, rm, size)
        write_zr(st, rd, pair >> lsb, size)
        return "extr" + sfx, st, info

    top5 = bits(word, 28, 24)

    # ---- logical with a shifted register
    if top5 == 0b01010:
        opc, invert, kind, amount = bits(word, 30, 29), word >> 21 & 1, bits(word, 23, 22), bits(word, 15, 10)
        if not sf and amount > 31:
            raise Undecodable("shift amount outside a 32-bit register")
        b = shift_op(read_zr(st, rm, size), kind, amount, size)
        if invert:
            b = ~b & ones(size)
        a = read_zr(st, rn, size)
        res = a | b if opc == 1 else a ^ b if opc == 2 else a & b
        write_zr(st, rd, res, size)
        if opc == 3:
            set_flags(logic_flags(res, size))
        name = (("and", "bic"), ("orr", "orn"), ("eor", "eon"), ("ands", "bics"))[opc][invert]
        return name + "_sh" + sfx, st, info

    # ---- add / subtract with a shifted or an extended register
    if top5 == 0b01011:
        sub, setf = word >> 30 & 1, word >> 29 & 1
        if word >> 21 & 1:
            if bits(word, 23, 22):
                raise Undecodable("add/sub extended: unallocated")
            option, left = bits(word, 15, 13), bits(word, 12, 10)
            if left > 4:
                raise Undecodable("add/sub extended: shift above 4")
            a = read_sp(st, rn, size)
            b = extend_op(read_zr(st, rm, 64), option, left, size)
            form = "_ext"
        else:
            kind, amount = bits(word, 23, 22), bits(word, 15, 10)
            if kind == 3 or (not sf and amount > 31):
                raise Undecodable("add/sub shifted: unallocated")
            a = read_zr(st, rn, size)
            b = shift_op(read_zr(st, rm, size), kind, amount, size)
            form = "_sh"
        res, fl = add_flags(a, ~b & ones(size), 1, size) if sub else add_flags(a, b, 0, size)
        if setf:
            set_flags(fl)
        if form == "_ext" and not setf:
            write_sp(st, rd, res, size)
        else:
            write_zr(st, rd, res, size)
        return ("sub" if sub else "add") + ("s" if setf else "") + form + sfx, st, info

    if top5 == 0b11010:
        sel = bits(word, 23, 21)
        op30, s29 = word >> 30 & 1, word >> 29 & 1

        # ---- add / subtract with carry
        if sel == 0:
            if bits(word, 15, 10):
                raise Undecodable("add with carry: unallocated")
            a, b = read_zr(st, rn, size), read_zr(st, rm, size)
            carry = flags_in >> 1 & 1
            res, fl = add_flags(a, ~b & ones(size) if op30 else b, carry, size)
            write_zr(st, rd, res, size)
            if s29:
                set_flags(fl)
            return ("sbc" if op30 else "adc") + ("s" if s29 else "") + sfx, st, info

        # ---- conditional compare
        if sel == 2:
            if not s29 or word >> 10 & 1 or word >> 4 & 1:
                raise Undecodable("conditional compare: unallocated")
            cond, immediate = bits(word, 15, 12), word >> 11 & 1
            a = read_zr(st, rn, size)
            b = rm if immediate else read_zr(st, rm, size)
            if condition_holds(cond, flags_in):
                _, fl = add_flags(a, ~b & ones(size), 1, size) if op30 else add_flags(a, b, 0, size)
            else:
                fl = word & 15
            set_flags(fl)
            return ("ccmp" if op30 else "ccmn") + ("_imm" if immediate else "_reg") + sfx, st, info

        # ---- conditional select
        if sel == 4:
            if s29 or word >> 11 & 1:
                raise Undecodable("conditional select: unallocated")
            cond, inc = bits(word, 15, 12), word >> 10 & 1
            if condition_holds(cond, flags_in):
                res = read_zr(st, rn, size)
            else:
                res = read_zr(st, rm, size)
                if op30:
                    res = ~res
                if inc:
                    res += 1                    # with op30 this makes the two's complement negation
            write_zr(st, rd, res, size)
            return (("csel", "csinc"), ("csinv", "csneg"))[op30][inc] + sfx, st, info

        # ---- two-source and one-source data processing
        if sel == 6 and not s29:
            opcode = bits(word, 15, 10)
            if not op30:
                a, b = read_zr(st, rn, size), read_zr(st, rm, size)
                if opcode == 2:
                    name, res = "udiv", a // b if b else 0
                elif opcode == 3:
                    sa, sb = signed(a, size), signed(b, size)
                    if sb == 0:
                        res = 0
                    else:
                        q = abs(sa) // abs(sb)              # rounds toward zero
                        res = -q if (sa < 0) != (sb < 0) else q
                    name = "sdiv"
                elif 8 <= opcode <= 11:
                    name = ("lslv", "lsrv", "asrv", "rorv")[opcode - 8]
                    res = shift_op(a, opcode - 8, b % size, size)
                else:
                    raise Undecodable("two-source: outside the subset")
                write_zr(st, rd, res, size)
                return name + sfx, st, info
            if rm:
                raise Undecodable("one-source: outside the subset")
            a = read_zr(st, rn, size)
            if opcode == 0:
                name, res = "rbit" + sfx, reverse_bits(a, size)
            elif opcode == 1:
                name, res = "rev16" + sfx, reverse_bytes(a, size, 16)
            elif opcode == 2:
                name, res = ("rev32_x", reverse_bytes(a, 64, 32)) if sf else ("rev_w", reverse_bytes(a, 32, 32))
            elif opcode == 3 and sf:
                name, res = "rev_x", reverse_bytes(a, 64, 64)
            elif opcode == 4:
                name, res = "clz" + sfx, leading_zeros(a, size)
            elif opcode == 5:
                name, res = "cls" + sfx, leading_sign_bits(a, size)
            else:
                raise Undecodable("one-source: outside the subset")
            write_zr(st, rd, res, size)
            return name, st, info

    # ---- multiply
    if top5 == 0b11011 and bits(word, 30, 29) == 0:
        kind, o0, ra = bits(word, 23, 21), word >> 15 & 1, bits(word, 14, 10)
        a, b = read_zr(st, rn, size), read_zr(st, rm, size)
        if kind == 0:
            c = read_zr(st, ra, size)
            write_zr(st, rd, c - a * b if o0 else c + a * b, size)
            return ("msub" if o0 else "madd") + sfx, st, info
        if sf and not o0 and ra == 31 and kind in (2, 6):
            if kind == 2:
                write_zr(st, rd, (signed(a, 64) * signed(b, 64)) >> 64, 64)
                return "smulh", st, info
            write_zr(st, rd, (a * b) >> 64, 64)
            return "umulh", st, info

    raise Undecodable("0x%08x is outside the subset" % word)
