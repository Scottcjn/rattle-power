#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""Test the code of the compiler for Rattle's own word language on a real machine.

  rattletest.py make WORKDIR [--count N] [--seed S]
      Draws N random commands of `RattleMini.Words` (Rattle's module, mounted as it stands).
      Has AnTT evaluate `compile places c` (the function that `command_runs` of ../rattle64
      is about), `exit_code places c status` (the one of `program_exits`) and the memory that
      Rattle's `after frame c` gives, for 256 bytes of memory drawn at random. Writes
      WORKDIR/bundle (programs c<k> and e<k>, run.sh) and WORKDIR/expect.json.
  rattletest.py check WORKDIR RESULTS
      Compares what run.sh wrote on the machine with AnTT's `after`, and with a separate
      evaluator written in Python below; and the exit status of each e<k> with the low eight
      digits of its status.

Each program maps its own file a second time, readable and writable, at 0x10020000; the 256
bytes lie there at file offset 0x8000. It puts the frame pointer (the address of byte 128) in
register 31, the image address (the address of byte 0) in register 30 and the thread pointer
(the address of byte 64) in register 13. c<k> then runs the command's code, writes the 256
bytes to standard output, and exits with status 0. e<k> runs the code of `exit_code`, which
ends the process by itself. Start-up code, the code that writes the bytes out, and the
kernel are outside the theorems.

`fill_bytes`, `copy`, `move_bytes` and `spread` are among the commands, and `compare_bytes`
`long_quotient` and `long_remainder` among the words; their blocks lie inside the 256 bytes. A command is drawn again if the Python evaluator finds that it divides
by zero, or stores or copies from outside the 256 bytes, or copies between blocks that
overlap without being the same: Rattle's `CanRun` does not hold of those, and the theorems say
nothing of them.
"""
import argparse, json, os, random, re, struct, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
M = (1 << 64) - 1
BASE, DBASE, SIZE, DOFF = 0x10000000, 0x10020000, 256, 0x8000
D = DBASE + DOFF
WIDTHS = {"Bits8": 1, "Bits16": 2, "Bits32": 4, "Bits64": 8}
OPS = ["add", "subtract", "multiply", "multiply_high", "divide", "remainder", "and", "or", "xor", "shift_left",
       "shift_right", "shift_right_signed", "is_equal", "is_below", "is_less"]
UNARY = [("zero_extend", w) for w in WIDTHS] + [("sign_extend_from", w) for w in WIDTHS] + [
    ("leading_zeros", None), ("trailing_zeros", None), ("count_ones", None)]
BINARY_HEIGHT = {"remainder": 3, "is_less": 3}
SEEN = {}
EDGE = [0, 1, 2, 0xFF, 0x7FFF, 0x8000, 0xFFFF, 0x10000, 0x7FFFFFFF, 0x80000000, 0xFFFFFFFF, 1 << 32,
        0x7FFFFFFFFFFFFFFF, 1 << 63, M, M - 1, 1 << 64, (1 << 64) + 5]


def rand_number(rng):
    k = rng.random()
    if k < 0.3:
        return rng.choice(EDGE)
    if k < 0.5:
        return 0
    return rng.getrandbits(rng.choice([4, 16, 32, 64]))


def rand_test(rng, depth):
    """a word to test: about half of them are zero"""
    k = rng.random()
    if k < 0.15:
        return ("number", rng.choice([0, 1 << 64]))
    if k < 0.3:
        w = rand_value(rng, depth)
        return ("binary", rng.choice(["xor", "subtract"]), w, w)
    if k < 0.45:
        return ("binary", rng.choice(["and", "multiply"]), rand_value(rng, depth), ("number", 0))
    return rand_value(rng, depth)


def rand_address(rng, depth):
    k = rng.random()
    if depth > 0 and k < 0.15:
        return ("choose", rand_test(rng, depth - 1), rand_address(rng, depth - 1), rand_address(rng, depth - 1))
    if k < 0.45:
        return ("above", rng.randrange(0, 121))
    if k < 0.7:
        return ("below", rng.randrange(0, 129))
    if k < 0.85:
        return ("address_of", "placed", rng.randrange(0, 249))
    return ("binary", "add", ("thread_pointer",), ("number", rng.randrange(0, 185)))


def rand_value(rng, depth):
    k = rng.random()
    if depth == 0 or k < 0.2:
        j = rng.random()
        if j < 0.6:
            return ("number", rand_number(rng))
        if j < 0.7:
            return ("thread_pointer",)
        if j < 0.75:
            return ("address_of", "unplaced")
        return rand_address(rng, 0)
    if k < 0.4:
        return ("load", rng.choice(list(WIDTHS)), rand_address(rng, depth - 1))
    if k < 0.55:
        op = rng.choice(UNARY)
        return ("unary", op[0], op[1], rand_value(rng, depth - 1))
    if k < 0.88:
        op = rng.choice(OPS)
        b = rand_value(rng, depth - 1)
        if op in ("divide", "remainder") and rng.random() < 0.7:
            b = ("binary", "or", b, ("number", rng.choice([1, 1, 2, 1 << 63])))
        if op.startswith("shift") and rng.random() < 0.6:
            b = ("number", rng.choice([0, 1, 31, 32, 63, 64, 65, 127, 128, rng.getrandbits(8), rng.getrandbits(64)]))
        if op.startswith("is_") and rng.random() < 0.3:
            a = rand_value(rng, depth - 1)
            return ("binary", op, a, rng.choice([a, b]))
        return ("binary", op, rand_value(rng, depth - 1), b)
    return ("choose", rand_test(rng, depth - 1), rand_value(rng, depth - 1), rand_value(rng, depth - 1))


def rand_place(rng, room):
    """an address with at least `room` bytes after it inside the 256"""
    o = rng.randrange(0, SIZE - room + 1)
    k = rng.random()
    if k < 0.5 or o < 0:
        return ("address_of", "placed", o), o
    if o >= 128:
        return ("above", o - 128), o
    return ("below", 128 - o), o


def rand_count(rng, n):
    return rng.choice([("number", n), ("binary", "add", ("number", n - n // 2), ("number", n // 2)),
                       ("unary", "zero_extend", "Bits16", ("number", n + (rng.getrandbits(8) << 16)))])


def rand_block(rng):
    """one of the commands that work on a block of bytes"""
    kind = rng.choice(["fill_bytes", "copy", "move_bytes", "spread"])
    if kind == "fill_bytes":
        n = rng.choice([0, 0, 1, 2, 7, 8, 9, rng.randrange(0, 80), rng.randrange(0, SIZE + 1)])
        to, _ = rand_place(rng, n)
        return ("fill_bytes", to, rand_value(rng, rng.choice([0, 1, 2])), rand_count(rng, n))
    if kind == "copy":
        n = rng.choice([0, 1, 2, 8, 16, rng.randrange(0, 60), rng.randrange(0, SIZE // 2 + 1)])
        while True:
            to, a = rand_place(rng, n)
            if rng.random() < 0.15:
                return ("copy", n, to, rng.choice([to, ("address_of", "placed", a)]))
            fr, b = rand_place(rng, n)
            if a + n <= b or b + n <= a:
                return ("copy", n, to, fr)
    if kind == "move_bytes":
        n = rng.choice([0, 1, 2, 8, 17, rng.randrange(0, 100), rng.randrange(0, SIZE + 1)])
        to, a = rand_place(rng, n)
        if rng.random() < 0.6 and n > 1:      # make them overlap
            d = rng.randrange(-min(n - 1, a), min(n - 1, SIZE - n - a) + 1)
            return ("move_bytes", to, ("address_of", "placed", a + d), rand_count(rng, n))
        fr, _ = rand_place(rng, n)
        return ("move_bytes", to, fr, rand_count(rng, n))
    size = rng.choice([1, 1, 2, 3, 4, 8, 13, rng.randrange(1, 40)])
    count = rng.choice([1, 1, 2, 3, rng.randrange(1, SIZE // size + 1)])
    to, _ = rand_place(rng, size * count)
    return ("spread", to, size, count)


def rand_half_word(rng, top):
    """one half of a 128-digit number"""
    k = rng.random()
    if top and k < 0.25:
        return ("number", 0)
    if k < 0.45:
        return ("number", rng.choice(EDGE))
    if k < 0.6:
        return ("number", rng.getrandbits(64) | (1 << 63))
    if k < 0.75:
        return ("load", rng.choice(list(WIDTHS)), rand_address(rng, 0))
    return ("number", rng.getrandbits(rng.choice([1, 8, 33, 64])))


def rand_long(rng):
    """a `long_quotient` or a `long_remainder`; the divisor is drawn again by `make` if it is zero"""
    a, b = rand_half_word(rng, False), rand_half_word(rng, True)
    c, d = rand_half_word(rng, False), rand_half_word(rng, True)
    k = rng.random()
    if k < 0.1:
        c, d = a, b
    elif k < 0.2:
        c, d = ("number", rng.choice([1, 2, 3, 10])), ("number", 0)
    elif k < 0.3:
        a, b = ("number", M), ("number", M)
    return (rng.choice(["long_quotient", "long_remainder"]), rng.choice(["low", "high"]), a, b, c, d)


def rand_long_command(rng):
    w = rand_long(rng)
    k = rng.random()
    if k < 0.7:
        return ("store", "Bits64", rand_address(rng, 0), w)
    if k < 0.85:
        return ("store", rng.choice(list(WIDTHS)), rand_address(rng, 0),
                ("binary", rng.choice(["add", "xor", "is_below"]), w, rand_value(rng, 1)))
    return ("branch", w, rand_command(rng, 0), rand_command(rng, 0))


def rand_compare(rng):
    """a `compare_bytes` of two runs inside the 256 bytes"""
    n = rng.choice([0, 1, 2, 3, 8, 9, rng.randrange(0, 40), rng.randrange(0, SIZE + 1)])
    left, a = rand_place(rng, n)
    if rng.random() < 0.2:
        return ("compare_bytes", left, rng.choice([left, ("address_of", "placed", a)]), rand_count(rng, n))
    right, _ = rand_place(rng, n)
    return ("compare_bytes", left, right, rand_count(rng, n))


def rand_compare_command(rng):
    """a command whose effect shows what a `compare_bytes` gave"""
    k = rng.random()
    if k < 0.45:      # a copy first, so that the runs are the same for a while
        n = rng.choice([1, 2, 5, 8, rng.randrange(0, 50)])
        m = rng.choice([n, n + 1, n + 2, max(n - 1, 0), n + rng.randrange(0, 30)])
        while True:
            to, a = rand_place(rng, max(n, m))
            fr, b = rand_place(rng, max(n, m))
            if a + n <= b or b + n <= a:
                break
        w = ("compare_bytes", to, fr, rand_count(rng, m)) if rng.random() < 0.5 else (
            "compare_bytes", fr, to, rand_count(rng, m))
        return ("then", ("copy", n, to, fr), ("store", "Bits64", rand_address(rng, 0), w))
    if k < 0.75:
        return ("store", rng.choice(list(WIDTHS)), rand_address(rng, 1), rand_compare(rng))
    if k < 0.9:
        return ("branch", rand_compare(rng), rand_command(rng, 0), rand_command(rng, 0))
    return ("store", "Bits64", rand_address(rng, 1),
            ("binary", rng.choice(["add", "is_less", "xor"]), rand_compare(rng), rand_value(rng, 1)))


def rand_command(rng, depth):
    k = rng.random()
    if depth == 0 or k < 0.45:
        if rng.random() < 0.05:
            return ("skip",)
        if rng.random() < COMPARES:
            return rand_compare_command(rng)
        if rng.random() < LONGS:
            return rand_long_command(rng)
        if rng.random() < BLOCKS:
            return rand_block(rng)
        if rng.random() < 0.25:
            return ("store_long", rand_address(rng, 2), rand_value(rng, rng.choice([0, 1, 2])),
                    rand_value(rng, rng.choice([0, 1, 2])))
        return ("store", rng.choice(list(WIDTHS)), rand_address(rng, 2), rand_value(rng, rng.choice([0, 1, 2, 3])))
    if k < 0.8:
        return ("then", rand_command(rng, depth - 1), rand_command(rng, depth - 1))
    return ("branch", rand_test(rng, 2), rand_command(rng, depth - 1), rand_command(rng, depth - 1))


def height(w):
    t = w[0]
    if t in ("number", "below", "above", "thread_pointer", "address_of"):
        return 1
    if t == "load":
        return height(w[2])
    if t == "unary":
        return height(w[3])
    if t == "binary":
        return max(height(w[2]), height(w[3]) + 1, BINARY_HEIGHT.get(w[1], 2))
    if t == "compare_bytes":
        return max(height(w[1]), height(w[2]) + 1, height(w[3]) + 2, 6)
    if t in ("long_quotient", "long_remainder"):
        return max(height(w[2]), height(w[3]) + 1, height(w[4]) + 2, height(w[5]) + 3, 9)
    return max(height(w[1]), height(w[2]), height(w[3]))


def registers(c):
    t = c[0]
    if t == "skip":
        return 0
    if t == "then":
        return max(registers(c[1]), registers(c[2]))
    if t == "branch":
        return max(height(c[1]), registers(c[2]), registers(c[3]))
    if t == "store_long":
        return max(height(c[1]), height(c[2]) + 1, height(c[3]) + 2)
    if t == "fill_bytes":
        return max(3, height(c[1]), height(c[2]) + 1, height(c[3]) + 2)
    if t == "copy":
        return max(4, height(c[2]), height(c[3]) + 1)
    if t == "move_bytes":
        return max(5, height(c[1]), height(c[2]) + 1, height(c[3]) + 2)
    if t == "spread":
        return max(4, height(c[1]))
    return max(height(c[2]), height(c[3]) + 1)


def show(x):
    t = x[0]
    if t in ("skip", "thread_pointer"):
        return t
    if t in ("number", "below", "above"):
        return "(%s %d)" % (t, x[1])
    if t == "address_of":
        return "(address_of (static_item %d))" % x[2] if x[1] == "placed" else "(address_of (local_item 0))"
    if t == "unary":
        return "(unary %s %s)" % (x[1] if x[2] is None else "(%s %s)" % (x[1], x[2]), show(x[3]))
    if t == "copy":
        return "(copy %d %s %s)" % (x[1], show(x[2]), show(x[3]))
    if t == "spread":
        return "(spread %s %d %d)" % (show(x[1]), x[2], x[3])
    if t in ("long_quotient", "long_remainder"):
        return "(%s %s %s)" % (t, x[1], " ".join(show(y) for y in x[2:]))
    if t in ("load", "binary", "store"):
        return "(%s %s %s)" % (t, x[1], " ".join(show(y) for y in x[2:]))
    return "(%s %s)" % (t, " ".join(show(y) for y in x[1:]))


# ---- the separate evaluator: memory is a dict from address to byte

COUNT = {"choose zero": 0, "choose nonzero": 0}
BLOCK = {}
BLOCKS = 0.4
COMPARES = 0.2
LONGS = 0.2

def read(mem, a, n):
    return sum((mem.get(a + i, 0) & 0xFF) << (8 * i) for i in range(n))


def value(frame, mem, w):
    t = w[0]
    if t == "number":
        return w[1] & M
    if t == "below":
        return frame[0] - w[1]
    if t == "above":
        return frame[0] + w[1]
    if t == "thread_pointer":
        return frame[1]
    if t == "address_of":
        SEEN[t + " " + w[1]] = SEEN.get(t + " " + w[1], 0) + 1
        return frame[2] + w[2] if w[1] == "placed" else 0
    if t == "load":
        return read(mem, value(frame, mem, w[2]), WIDTHS[w[1]])
    if t == "unary":
        a = value(frame, mem, w[3])
        name = w[1] + ("" if w[2] is None else " " + w[2])
        SEEN[name] = SEEN.get(name, 0) + 1
        if w[1] == "zero_extend":
            return a & ((1 << (8 * WIDTHS[w[2]])) - 1)
        if w[1] == "sign_extend_from":
            n = 8 * WIDTHS[w[2]]
            a &= (1 << n) - 1
            return (a - (1 << n) if a >> (n - 1) else a) & M
        if w[1] == "leading_zeros":
            return 64 - a.bit_length()
        if w[1] == "trailing_zeros":
            return 64 if a == 0 else (a & -a).bit_length() - 1
        return bin(a).count("1")
    if t == "binary":
        a, b = value(frame, mem, w[2]), value(frame, mem, w[3])
        op = w[1]
        SEEN[op] = SEEN.get(op, 0) + 1
        signed = lambda x: x - (1 << 64) if x >> 63 else x
        if op in ("divide", "remainder"):
            if b == 0:
                raise ZeroDivisionError
            return a // b if op == "divide" else a % b
        if op == "multiply_high":
            return (a * b) >> 64
        if op == "shift_left":
            return (a << (b % 64)) & M
        if op == "shift_right":
            return a >> (b % 64)
        if op == "shift_right_signed":
            return (signed(a) >> (b % 64)) & M
        if op == "is_equal":
            return int(a == b)
        if op == "is_below":
            return int(a < b)
        if op == "is_less":
            return int(signed(a) < signed(b))
        return {"add": a + b, "subtract": a - b, "multiply": a * b, "and": a & b, "or": a | b, "xor": a ^ b}[op] & M
    if t in ("long_quotient", "long_remainder"):
        n = value(frame, mem, w[2]) | (value(frame, mem, w[3]) << 64)
        d = value(frame, mem, w[4]) | (value(frame, mem, w[5]) << 64)
        if d == 0:
            raise ZeroDivisionError
        kind = "%s %s: divisor %s, %s" % (
            t, w[1], "at or above 2 ^ 127" if d >> 127 else "at or above 2 ^ 64" if d >> 64 else "below 2 ^ 64",
            "number below divisor" if n < d else "number at or above 2 ^ 127" if n >> 127 else "other number")
        BLOCK[kind] = BLOCK.get(kind, 0) + 1
        x = n // d if t == "long_quotient" else n % d
        return x & M if w[1] == "low" else x >> 64
    if t == "compare_bytes":
        x, y, n = value(frame, mem, w[1]), value(frame, mem, w[2]), value(frame, mem, w[3])
        assert D <= x and x + n <= D + SIZE and D <= y and y + n <= D + SIZE, "store outside the bytes"
        for i in range(n):
            if mem[x + i] != mem[y + i]:
                kind = "compare_bytes %s at the %s byte" % (
                    "below" if mem[x + i] < mem[y + i] else "above", "first" if i == 0 else "last" if i == n - 1 else "inner")
                BLOCK[kind] = BLOCK.get(kind, 0) + 1
                return M if mem[x + i] < mem[y + i] else 1
        kind = "compare_bytes of none" if n == 0 else "compare_bytes equal"
        BLOCK[kind] = BLOCK.get(kind, 0) + 1
        return 0
    zero = value(frame, mem, w[1]) == 0
    COUNT["choose zero" if zero else "choose nonzero"] += 1
    return value(frame, mem, w[3]) if zero else value(frame, mem, w[2])


def run(frame, mem, c, stats):
    t = c[0]
    if t == "then":
        run(frame, mem, c[1], stats); run(frame, mem, c[2], stats)
    elif t == "branch":
        zero = value(frame, mem, c[1]) == 0
        stats["zero" if zero else "nonzero"] += 1
        run(frame, mem, c[3] if zero else c[2], stats)
    elif t == "store_long":
        a, lo, hi = value(frame, mem, c[1]), value(frame, mem, c[2]), value(frame, mem, c[3])
        assert DBASE <= a and a + 16 <= stats["end"], "store outside the bytes"
        stats["long stores"] += 1
        for i in range(16):
            mem[a + i] = ((lo | (hi << 64)) >> (8 * i)) & 0xFF
    elif t in ("fill_bytes", "copy", "move_bytes", "spread"):
        inside = lambda a, n: D <= a and a + n <= stats["end"]
        if t == "fill_bytes":
            to, b, n = value(frame, mem, c[1]), value(frame, mem, c[2]), value(frame, mem, c[3])
            new = [b & 0xFF] * n
            kind = "fill_bytes of none" if n == 0 else "fill_bytes"
        elif t == "copy":
            n, to, fr = c[1], value(frame, mem, c[2]), value(frame, mem, c[3])
            assert inside(fr, n), "store outside the bytes"
            assert to == fr or to + n <= fr or fr + n <= to, "store outside the bytes"
            new = [mem[fr + i] for i in range(n)]
            kind = "copy of none" if n == 0 else "copy onto itself" if to == fr else "copy"
        elif t == "move_bytes":
            to, fr, n = value(frame, mem, c[1]), value(frame, mem, c[2]), value(frame, mem, c[3])
            assert inside(fr, n), "store outside the bytes"
            new = [mem[fr + i] for i in range(n)]
            over = n > 0 and to < fr + n and fr < to + n
            kind = ("move_bytes of none" if n == 0 else "move_bytes up, overlapping" if over and fr < to else
                    "move_bytes down, overlapping" if over and to < fr else "move_bytes onto itself" if over else
                    "move_bytes up, apart" if fr < to else "move_bytes down, apart")
        else:
            to, size, count = value(frame, mem, c[1]), c[2], c[3]
            n = size * count
            new = [mem.get(to + i % size, 0) for i in range(n)]
            kind = "spread once" if count == 1 else "spread"
        assert inside(to, n), "store outside the bytes"
        BLOCK[kind] = BLOCK.get(kind, 0) + 1
        for i in range(n):
            mem[to + i] = new[i]
    elif t == "store":
        a, v = value(frame, mem, c[2]), value(frame, mem, c[3])
        assert DBASE <= a and a + WIDTHS[c[1]] <= stats["end"], "store outside the bytes"
        stats["stores"] += 1
        for i in range(WIDTHS[c[1]]):
            mem[a + i] = (v >> (8 * i)) & 0xFF


# ---- the executable

def insn_li(r, v): return (14 << 26) | (r << 21) | (v & 0xFFFF)
def insn_lis(r, v): return (15 << 26) | (r << 21) | (v & 0xFFFF)
def insn_ori(r, v): return (24 << 26) | (r << 21) | (r << 16) | (v & 0xFFFF)
SC = 0x44000002


def elf(words, data, finish_too):
    assert len(words) < 7000, "command too long for the fixed layout"
    start = [insn_lis(31, (D + 128) >> 16), insn_ori(31, (D + 128) & 0xFFFF),
             insn_lis(30, D >> 16), insn_ori(30, D & 0xFFFF),
             insn_lis(13, (D + 64) >> 16), insn_ori(13, (D + 64) & 0xFFFF)]
    finish = [insn_li(0, 4), insn_li(3, 1), insn_lis(4, D >> 16), insn_ori(4, D & 0xFFFF), insn_li(5, SIZE), SC,
              insn_li(0, 1), insn_li(3, 0), SC] if finish_too else []
    code = b"".join(struct.pack("<I", w) for w in start + list(words) + finish)
    body = code + bytes(DOFF - 176 - len(code)) + bytes(data)
    size = 176 + len(body)
    ident = b"\x7fELF" + bytes([2, 1, 1, 0]) + bytes(8)
    header = ident + struct.pack("<HHIQQQIHHHHHH", 2, 21, 1, BASE + 176, 64, 0, 2, 64, 56, 2, 64, 0, 0)
    text = struct.pack("<IIQQQQQQ", 1, 5, 0, BASE, BASE, size, size, 0x10000)      # PT_LOAD, R+X
    again = struct.pack("<IIQQQQQQ", 1, 6, 0, DBASE, DBASE, size, size, 0x10000)   # PT_LOAD, R+W
    return header + text + again + body


FRAME = (D + 128, D + 64, D)
FRAME_TERM = "(record { pointer = %d; image = %d; thread = %d; places = places })" % (D + 128, D, D + 64)
HEAD = ("from PPC64Compiler.Encode use encode\nfrom PPC64Rattle.Program use exit_code\n"
        "from PPC64Rattle.R64 use compile\nfrom Prim.Native.Nat use suc, zero, ℕ, ◌+◌, ◌-◌\n"
        "from Rattle.assembler.specs.Instructions use Bits16, Bits32, Bits64, Bits8\n"
        "from RattleMini.Item use Item, local_item, static_item\n"
        "from RattleMini.Words use above, add, address_of, and, below, binary, branch, choose, count_ones, divide, "
        "is_below, is_equal, is_less, leading_zeros, load, multiply, multiply_high, number, or, remainder, "
        "shift_left, shift_right, shift_right_signed, sign_extend_from, skip, store, store_long, subtract, then, "
        "copy, fill_bytes, move_bytes, spread, compare_bytes, long_quotient, long_remainder, low, high, "
        "thread_pointer, trailing_zeros, unary, xor, zero_extend\n"
        "from RattleMiniProof.Machine.Meaning use Frame, after\nfrom native.Bool use leb\n"
        "from std.Bool use cond\nfrom std.List use List, [], map, ◌++◌, ◌∷◌\nfrom std.Option use Option, none, some\n\n"
        "-- a static item lies as far from the image's first byte as its number says; nothing else is placed\n"
        "places : Item → Option ℕ\nplaces (static_item id) = some id\nplaces _ = none\n\n"
        "nth : List ℕ → ℕ → ℕ\nnth [] i = 0\nnth (x ∷ xs) zero = x\nnth (x ∷ xs) (suc i) = nth xs i\n\n"
        "-- memory that holds the list from `start` on, and zero elsewhere\n"
        "memory : ℕ → List ℕ → ℕ → ℕ\n"
        "memory start xs a = cond (leb start a) (nth xs (a - start)) 0\n\n"
        "dump : (ℕ → ℕ) → ℕ → ℕ → List ℕ → List ℕ\ndump bytes zero a rest = 4294967296 ∷ rest\n"
        "dump bytes (suc n) a rest = bytes a ∷ dump bytes n (a + 1) rest\n\n")


def antt_nf(workdir, antt, name):
    p = subprocess.run([antt, "nf", "--step-limit", "400000000000", os.path.join(workdir, "src", "T.antt"), name],
                       capture_output=True, text=True, cwd=workdir)
    if p.returncode != 0:
        sys.exit("antt nf %s failed: %s" % (name, p.stderr[-3000:]))
    return p.stdout


def split_lists(out, count):
    lists, cur = [], []
    for n in (int(n) for n in re.findall(r"\d+", out)):
        if n == 1 << 32:
            lists.append(cur); cur = []
        else:
            cur.append(n)
    if len(lists) != count:
        sys.exit("expected %d lists, antt printed %d" % (count, len(lists)))
    return lists


def evaluate(workdir, antt, name, terms, batch=50):
    """the lists that AnTT gives for these terms, each of which ends its list with 2 ^ 32"""
    out = []
    for k in range(0, len(terms), batch):
        part = terms[k:k + batch]
        with open(os.path.join(workdir, "src", "T.antt"), "w") as f:
            f.write(HEAD + "pub %s : List ℕ\n%s =\n" % (name, name))
            for t in part:
                f.write("    " + t + "\n")
            f.write("    []" + ")" * sum(t.count("(") - t.count(")") for t in part) + "\n")
        out += split_lists(antt_nf(workdir, antt, name), len(part))
    return out


def make(a):
    rng = random.Random(a.seed)
    cmds, drawn_again = [], {"divides by zero": 0, "stores outside": 0}
    totals = {"stores": 0, "long stores": 0, "zero": 0, "nonzero": 0}
    while len(cmds) < a.count:
        c = rand_command(rng, rng.choice([0, 1, 2, 3, 4]))
        if registers(c) > 10:
            continue
        data = [rng.getrandbits(8) for _ in range(SIZE)]
        mem = {D + i: b for i, b in enumerate(data)}
        stats = {"stores": 0, "long stores": 0, "zero": 0, "nonzero": 0, "end": D + SIZE}
        seen, count, block = dict(SEEN), dict(COUNT), dict(BLOCK)
        try:
            run(FRAME, mem, c, stats)
        except (ZeroDivisionError, AssertionError) as e:
            drawn_again["divides by zero" if isinstance(e, ZeroDivisionError) else "stores outside"] += 1
            SEEN.clear(); SEEN.update(seen); COUNT.update(count); BLOCK.clear(); BLOCK.update(block)
            continue
        for k in totals:
            totals[k] += stats[k]
        cmds.append((c, data, [mem[D + i] for i in range(SIZE)], rng.choice([0, 1, 42, 255, 256, 300, 77777,
                                                                            (1 << 64) + 5, rng.getrandbits(64)])))
    src = os.path.join(a.workdir, "src")
    os.makedirs(src, exist_ok=True)
    home = os.path.join(ROOT, "rattle64")
    mounts = json.load(open(os.path.join(home, "antt-project.json")))["mounts"]
    mounts = {k: v if os.path.isabs(v) else os.path.join(home, v) for k, v in mounts.items()}
    mounts["PPC64Rattle"] = home
    json.dump({"name": "RattleTest", "mounts": mounts, "native-extensions": ["nat", "char", "string"]},
              open(os.path.join(a.workdir, "antt-project.json"), "w"))
    open(os.path.join(src, "Lib.antt"), "w").write("pub mod T\n")
    lists = evaluate(a.workdir, a.antt, "words",
                     ["compile places %s ++ (4294967296 ∷ (" % show(c) for c, _, _, _ in cmds])
    exits = evaluate(a.workdir, a.antt, "exits",
                     ["map encode (exit_code places %s %d) ++ (4294967296 ∷ (" % (show(c), st) for c, _, _, st in cmds])
    after = evaluate(a.workdir, a.antt, "bytes",
                     ["dump (after %s %s (memory %d (%s[]))) %d %d (" % (
                         FRAME_TERM, show(c), D, "".join("%d ∷ " % b for b in data), SIZE, D)
                      for c, data, _, _ in cmds])
    bundle = os.path.join(a.workdir, "bundle")
    os.makedirs(bundle, exist_ok=True)
    expect = []
    for n, ((c, data, py, st), ws, es, want) in enumerate(zip(cmds, lists, exits, after)):
        for name, body in (("c%d" % n, elf(ws, data, True)), ("e%d" % n, elf(es, data, False))):
            path = os.path.join(bundle, name)
            open(path, "wb").write(body)
            os.chmod(path, 0o755)
        expect.append({"command": show(c), "words": ws, "exit words": es, "status": st, "before": data,
                       "antt": want, "python": py})
    json.dump(expect, open(os.path.join(a.workdir, "expect.json"), "w"))
    with open(os.path.join(bundle, "run.sh"), "w") as f:
        f.write("#!/bin/sh\n# Runs every test program; one line per command: number, exit status of c, the bytes it wrote\n"
                "# (hex), exit status of e.\n"
                "cd \"$(dirname \"$0\")\" || exit 1\n: > results.txt\nn=0\nwhile [ $n -lt %d ]; do\n"
                "  out=$(./c$n | od -An -v -tx1 | tr -d ' \\n'); st=$(./c$n > /dev/null; echo $?)\n"
                "  ./e$n > /dev/null; se=$?\n"
                "  echo \"$n $st $out $se\" >> results.txt\n  n=$((n+1))\ndone\n"
                "uname -m >> results.txt; grep -m1 '^cpu' /proc/cpuinfo >> results.txt; grep -m1 '^revision' /proc/cpuinfo >> results.txt\n"
                % len(cmds))
    os.chmod(os.path.join(bundle, "run.sh"), 0o755)
    changed = sum(1 for x in expect if x["antt"] != x["before"])
    print("%d commands, %d to %d words; %d change memory; in all %d stores and %d long stores done; "
          "branch tests %d zero, %d not zero; choose tests %d zero, %d not zero" % (
        len(cmds), min(len(x["words"]) for x in expect), max(len(x["words"]) for x in expect), changed,
        totals["stores"], totals["long stores"], totals["zero"], totals["nonzero"],
        COUNT["choose zero"], COUNT["choose nonzero"]))
    print("drawn again: %d that divide by zero, %d that store outside the bytes" % (
        drawn_again["divides by zero"], drawn_again["stores outside"]))
    print("block commands done, by kind:")
    for k in sorted(BLOCK):
        print("  %-30s %d" % (k, BLOCK[k]))
    print("operations computed by the Python evaluator, by kind:")
    for k in sorted(SEEN):
        print("  %-24s %d" % (k, SEEN[k]))
    used = {}
    for x in expect:
        for w in x["words"]:
            used[mnemonic(w)] = used.get(mnemonic(w), 0) + 1
    print("instruction words in the commands' code, by form:")
    for k in sorted(used):
        print("  %-12s %d" % (k, used[k]))


X31 = {266: "add", 40: "subf", 8: "subfc", 136: "subfe", 138: "adde", 104: "neg", 233: "mulld", 9: "mulhdu",
       457: "divdu", 28: "and", 444: "or", 316: "xor", 27: "sld", 539: "srd", 794: "srad", 58: "cntlzd",
       570: "cnttzd", 506: "popcntd", 954: "extsb", 922: "extsh", 986: "extsw", 32: "cmpl", 15: "isel", 10: "addc"}
PRIMARY = {14: "addi", 15: "addis", 24: "ori", 25: "oris", 28: "andi.", 8: "subfic", 10: "cmpli", 16: "bc",
           18: "b", 34: "lbz", 40: "lhz", 32: "lwz", 38: "stb", 44: "sth", 36: "stw", 17: "sc"}

def mnemonic(w):
    """a name for the word's form, for the table only"""
    op = w >> 26
    if op == 31:
        x = (w >> 1) & 0x3FF
        return X31.get(x, X31.get(x & 0x1FF, X31.get(x & 0x1F, "31/%d" % x) if x & 0x1F == 15 else "31/%d" % x))
    if op == 30:
        return "rld*"
    if op == 58:
        return "ld"
    if op == 62:
        return "std"
    return PRIMARY.get(op, "op%d" % op)


def check(a):
    expect = json.load(open(os.path.join(a.workdir, "expect.json")))
    got, tail = {}, []
    for line in open(a.results):
        f = line.split()
        if len(f) == 4 and f[0].isdigit():
            got[int(f[0])] = (int(f[1]), f[2], int(f[3]))
        else:
            tail.append(line.strip())
    ok = ok_exit = bad_py = 0
    for n, x in enumerate(expect):
        if x["antt"] != x["python"]:
            bad_py += 1
        st, out, se = got.get(n, (None, "", None))
        if st == 0 and out == bytes(x["antt"]).hex():
            ok += 1
        else:
            print("MISMATCH c%d status %s: %s" % (n, st, x["command"]))
        if se == x["status"] % 256:
            ok_exit += 1
        else:
            print("MISMATCH e%d status %s, expected %d: %s" % (n, se, x["status"] % 256, x["command"]))
    print("machine: " + "; ".join(tail))
    print("commands: %d; machine's bytes equal AnTT's `after` and exit status 0: %d; differ: %d"
          % (len(expect), ok, len(expect) - ok))
    print("exit programs: %d; exit status is the low eight digits of the status: %d; differ: %d"
          % (len(expect), ok_exit, len(expect) - ok_exit))
    print("AnTT's `after` against the separate Python evaluator: %d differ of %d" % (bad_py, len(expect)))
    sys.exit(0 if ok == len(expect) and ok_exit == len(expect) and bad_py == 0 else 1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make"); m.add_argument("workdir"); m.add_argument("--count", type=int, default=300)
    m.add_argument("--seed", type=int, default=1); m.add_argument("--antt", default=os.environ.get("ANTT", "antt"))
    c = sub.add_parser("check"); c.add_argument("workdir"); c.add_argument("results")
    a = ap.parse_args()
    make(a) if a.cmd == "make" else check(a)
