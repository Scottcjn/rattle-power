#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs each operation of targets/mips64/Machine.antt under qemu and compares it with a model.

operators.py WORK [SEED [QEMU OPTION...]]

antt gives the bytes of each operation. A small program (assembled by llvm-mc, linked by ld.lld) calls
them one by one on edge cases and random values, and writes out what they leave in a register and in
16 bytes of memory. Needs qemu-mips64el. See operators.sh.
"""
import math, os, random, re, struct, subprocess, sys
from fractions import Fraction

work = sys.argv[1]
seed = int(sys.argv[2]) if len(sys.argv) > 2 else 1
options = sys.argv[3:]
rng = random.Random(seed)
M64 = 2 ** 64 - 1

def signed(n, bits=64):
    n &= 2 ** bits - 1
    return n - 2 ** bits if n >> (bits - 1) else n

EDGES = [0, 1, 2, 3, 7, 8, 63, 64, 65, 127, 128, 255, 256, 0x7fff, 0x8000, 0xffff, 0x10000,
         2 ** 31 - 1, 2 ** 31, 2 ** 32 - 1, 2 ** 32, 2 ** 53, 2 ** 53 + 1, 2 ** 63 - 1, 2 ** 63, 2 ** 63 + 1,
         M64 - 1, M64, 0x0123456789abcdef, 0xfedcba9876543210, 0x80808080, 0xffffffff80000000]

def word():
    return rng.getrandbits(64) >> rng.choice([0, 0, 0, 8, 24, 32, 40, 56])

tests = []  # (operation, its index in codes, a, b, c, memory, register wanted or None, memory wanted)
codes = []  # (antt, register that has the answer)

def code(text, answer=4):
    codes.append((text, answer))
    return len(codes) - 1

def case(op, a, b=0, c=0, memory=b"\0" * 16, want=None, after=None):
    tests.append((op, a & M64, b & M64, c & M64, memory, want, memory if after is None else after))

# ---- Whole numbers
BINARY = {
    "add": lambda x, y: x + y, "subtract": lambda x, y: x - y, "multiply": lambda x, y: x * y,
    "multiply_high": lambda x, y: x * y >> 64, "divide": lambda x, y: x // y,
    "remainder": lambda x, y: x % y, "and": lambda x, y: x & y, "or": lambda x, y: x | y,
    "xor": lambda x, y: x ^ y, "shift_left": lambda x, y: x << y % 64,
    "shift_right": lambda x, y: x >> y % 64,
    "shift_right_signed": lambda x, y: signed(x) >> y % 64,
    "is_equal": lambda x, y: int(x == y), "is_below": lambda x, y: int(x < y),
    "is_less": lambda x, y: int(signed(x) < signed(y)),
}
pairs = [(x, y) for x in EDGES for y in EDGES] + [(word(), word()) for _ in range(300)]
pairs += [(x, x) for x in (word() for _ in range(20))]
for name, f in BINARY.items():
    op = code(f"M.binary_op Words.{name} 4")
    for x, y in pairs:
        if y or name not in ("divide", "remainder"):
            case(op, x, y, want=f(x, y) & M64)

UNARY = {"Words.leading_zeros": lambda x: 64 - x.bit_length(),
         "Words.trailing_zeros": lambda x: (x & -x).bit_length() - 1 if x else 64,
         "Words.count_ones": lambda x: bin(x).count("1")}
for bits in (8, 16, 32, 64):
    UNARY[f"(Words.zero_extend Bits{bits})"] = lambda x, b=bits: x & 2 ** b - 1
    UNARY[f"(Words.sign_extend_from Bits{bits})"] = lambda x, b=bits: signed(x, b) & M64
singles = EDGES + [2 ** k for k in range(64)] + [2 ** k - 1 for k in range(65)] + [word() for _ in range(300)]
for name, f in UNARY.items():
    op = code(f"M.unary_op {name} 4")
    for x in singles:
        case(op, x, want=f(x))

for n in EDGES + [2 ** 64 - 32768, 2 ** 64 - 32769, 0x12340000, 0x56780000ffff] + [word() for _ in range(60)]:
    case(code(f"M.constant 4 {n}"), 0, want=n)
for n in (0, 1, 65535, 65536, 2 ** 31 - 1, 0x12345678):
    case(code(f"M.late_constant 4 {n}"), 0, want=n)
for n in (0, 1, 4095):
    case(code(f"M.add_small 4 4 {n}"), 2 ** 63 - 1, want=2 ** 63 - 1 + n)
    case(code(f"M.sub_small 4 4 {n}"), 5, want=(5 - n) & M64)

# ---- Memory. $5 has an address inside the 16 bytes, at every distance from a multiple of 8.
BASE = "BASE"
for bits in (8, 16, 32, 64):
    size = bits // 8
    for same in (False, True):
        load = [code(f"M.move 4 5 ++ M.load_at Bits{bits} 4 4 {k}" if same else f"M.load_at Bits{bits} 4 5 {k}")
                for k in (0, 3)]
        for at in range(8):
            for extra, op in zip((0, 3), load):
                if at + extra + size <= 16:
                    memory = rng.randbytes(16)
                    tests.append((op, word(), (BASE, at), 0, memory,
                                  int.from_bytes(memory[at + extra:at + extra + size], "little"), memory))
    for extra in (0, 3):
        op = code(f"M.store_at Bits{bits} 4 5 {extra}")
        for at in range(8):
            if at + extra + size <= 16:
                memory, x, to = rng.randbytes(16), rng.getrandbits(64), at + extra
                new = (x & 2 ** bits - 1).to_bytes(size, "little")
                tests.append((op, x, (BASE, at), 0, memory, x, memory[:to] + new + memory[to + size:]))

# ---- Atomics: the address in $5, operands in $6 and $8, the old value in $9. No second thread.
for bits in (8, 16, 32, 64):
    size, cut = bits // 8, 2 ** bits - 1
    load = code(f"M.atomic_load Bits{bits} 9 5", 9)
    swap = code(f"M.atomic_swap Bits{bits} 9 5 6", 9)
    add = code(f"M.atomic_add Bits{bits} 9 5 6", 9)
    compare = code(f"M.move 8 4 ++ M.atomic_compare Bits{bits} 9 5 8 6", 9)
    for at in range(0, 8, size):
        for _ in range(12):
            memory, x = rng.randbytes(16), rng.choice([rng.getrandbits(64), M64, 2 ** (bits - 1), 1])
            old = int.from_bytes(memory[at:at + size], "little")
            put = lambda n: memory[:at] + (n & cut).to_bytes(size, "little") + memory[at + size:]
            tests.append((load, 0, (BASE, at), x, memory, old, memory))
            tests.append((swap, 0, (BASE, at), x, memory, old, put(x)))
            tests.append((add, 0, (BASE, at), x, memory, old, put(old + x)))
            tests.append((compare, old, (BASE, at), x, memory, old, put(x)))
            wrong = old ^ 1 << rng.randrange(bits)
            tests.append((compare, wrong, (BASE, at), x, memory, old, memory))

# ---- Floats, as bit patterns
class Kind:
    def __init__(self, bits, fraction):
        self.bits, self.fraction = bits, fraction
        self.exponents = bits - fraction - 1
        self.bias = 2 ** (self.exponents - 1) - 1
        self.infinite = (2 ** self.exponents - 1) << fraction
        self.sign = 1 << (bits - 1)
        self.nan = self.infinite | 1 << (fraction - 1)

    def value(self, p):
        """None for a NaN, an infinity as a float, anything else exactly."""
        size = p & self.sign - 1
        if size > self.infinite:
            return None
        if size == self.infinite:
            return -math.inf if p & self.sign else math.inf
        e, f = size >> self.fraction, size & 2 ** self.fraction - 1
        n = Fraction(f if e == 0 else f | 1 << self.fraction)
        n *= Fraction(2) ** (max(e, 1) - self.bias - self.fraction)
        return -n if p & self.sign else n

    def nearest(self, n, negative_zero=False):
        """The bits of the closest number, ties to even."""
        if isinstance(n, float):
            return self.infinite | (self.sign if n < 0 else 0)
        if n == 0:
            return self.sign if negative_zero else 0
        sign, n = (self.sign, -n) if n < 0 else (0, n)
        e = n.numerator.bit_length() - n.denominator.bit_length()
        if Fraction(2) ** e > n:
            e -= 1
        e = max(e, 1 - self.bias)
        units = round(n / Fraction(2) ** (e - self.fraction))  # Python's `round` of a Fraction: ties to even
        p = units + (e + self.bias - 1 << self.fraction)
        return sign | min(p, self.infinite)

    def pick(self):
        how = rng.randrange(6)
        if how == 0:
            return rng.choice(self.edges())
        if how == 1:
            return self.nearest(Fraction(rng.randrange(-2 ** 20, 2 ** 20), 8))
        if how == 2:
            return self.nearest(Fraction(rng.randrange(-2 ** 66, 2 ** 66)) / 2 ** rng.randrange(66))
        return rng.getrandbits(self.bits)

    def edges(self):
        one = self.bias << self.fraction
        half = one - (1 << self.fraction)
        whole = self.bias + self.fraction << self.fraction
        some = [0, 1, 2 ** self.fraction - 1, 2 ** self.fraction, one, one - 1, one + 1, half, half - 1, half + 1,
                whole, whole - 1, whole + 1, whole - (1 << self.fraction), whole - (1 << self.fraction) + 1,
                self.infinite, self.infinite - 1, self.nan, self.infinite + 1]
        for k in (1, 3, 5, 7):
            some.append(self.nearest(Fraction(k, 2)))
        for k in (7, 8, 15, 16, 31, 32, 63, 64):
            p = self.nearest(Fraction(2 ** k))
            some += [p - 1, p, p + 1]
        return some + [p | self.sign for p in some]

KINDS = {"true": Kind(32, 23), "false": Kind(64, 52)}

def arithmetic(kind, op, p, q):
    x, y = kind.value(p), kind.value(q)
    sx, sy = p & kind.sign, q & kind.sign
    if x is None or y is None:
        return kind.nan
    if op == 1:
        y, sy, op = -y, sy ^ kind.sign, 0
    sign = sx ^ sy
    endless = isinstance(x, float), isinstance(y, float)
    if op == 0:
        if any(endless):
            if all(endless) and x != y:
                return kind.nan
            return kind.nearest(x if endless[0] else y)
        return kind.nearest(x + y, negative_zero=bool(sx and sy))
    if op == 2:
        if any(endless):
            return kind.nan if x == 0 or y == 0 else kind.infinite | sign
        return kind.nearest(x * y, negative_zero=bool(sign))
    if all(endless) or x == y == 0:
        return kind.nan
    if endless[0] or (y == 0):
        return kind.infinite | sign
    if endless[1]:
        return sign
    return kind.nearest(x / y, negative_zero=bool(sign))

def root(kind, p):
    x = kind.value(p)
    if x is None or (x < 0):
        return kind.nan
    if x == 0 or isinstance(x, float):
        return p
    scale = 200
    whole = math.isqrt(int(x * 4 ** 1200))  # exact: every number here is a multiple of 2^-1074
    exact = whole * whole == x * 4 ** 1200
    return kind.nearest(Fraction(2 * whole + (not exact), 2 ** 1201))

def whole(kind, op, p):
    x = kind.value(p)
    if x is None or isinstance(x, float):
        return p
    if op == 1: n = math.trunc(x)
    elif op == 2: n = math.floor(x)
    elif op == 3: n = math.ceil(x)
    elif op == 4: n = math.floor(abs(x) + Fraction(1, 2)) * (-1 if x < 0 else 1)
    else: n = round(x)
    return kind.nearest(Fraction(n)) & kind.sign - 1 | p & kind.sign

def to_integer(kind, has_sign, bits, p):
    x = kind.value(p)
    low, high = (-2 ** (bits - 1), 2 ** (bits - 1) - 1) if has_sign else (0, 2 ** bits - 1)
    if x is None:
        return 0
    n = (high if x > 0 else low) if isinstance(x, float) else min(max(math.trunc(x), low), high)
    return n & M64

for single, kind in KINDS.items():
    edge = kind.edges()
    two = [(p, q) for p in edge for q in rng.sample(edge, 24)] + [(kind.pick(), kind.pick()) for _ in range(800)]
    # What lies above a single in its register doesn't count.
    high = lambda: rng.getrandbits(32) << 32 if single == "true" else 0
    for op in range(4):
        it = code(f"insns (M.float_binary {op} {single})", 2)
        for p, q in two:
            case(it, p | high(), q | high(), want=arithmetic(kind, op, p, q))
    for op in range(6):
        it = code(f"insns (M.float_compare {op} {single})", 2)
        for p, q in two + [(p, p) for p in edge]:
            x, y = kind.value(p), kind.value(q)
            answer = op == 1 if x is None or y is None else [x == y, x != y, x > y, x >= y, x < y, x <= y][op]
            case(it, p | high(), q | high(), want=int(answer))
    ones = edge + [kind.pick() for _ in range(800)]
    for op in range(6):
        it = code(f"insns (M.float_unary {op} {single})", 2)
        for p in ones:
            case(it, p | high(), want=root(kind, p) if op == 0 else whole(kind, op, p))
    for has_sign in ("true", "false"):
        for bits in (8, 16, 32, 64):
            it = code(f"insns (M.float_to_integer {single} {has_sign} {bits})", 2)
            for p in ones:
                case(it, p | high(), want=to_integer(kind, has_sign == "true", bits, p))
        it = code(f"insns (M.float_from_integer {has_sign} {single})", 2)
        for x in singles + [rng.getrandbits(64) for _ in range(300)] + [2 ** 63 + 1025, 2 ** 63 + 1024, 2 ** 64 - 1024, 2 ** 63 + 2 ** 39, 2 ** 63 + 2 ** 39 + 1]:
            case(it, x, want=kind.nearest(Fraction(signed(x) if has_sign == "true" else x)))
    for other, new in KINDS.items():
        it = code(f"insns (M.float_convert {single} {other})", 2)
        for p in ones:
            x = kind.value(p)
            want = p if new is kind else new.nan if x is None else new.nearest(x, negative_zero=bool(p & kind.sign))
            case(it, p | high(), want=want)

# ---- The errors' numbers: some from Linux's headers, and what isn't an error
it = code("M.move 2 4 ++ M.answer", 2)
for mips, other in {1: 1, 2: 2, 4: 4, 9: 9, 11: 11, 22: 22, 32: 32, 45: 35, 46: 37, 78: 36, 89: 38, 90: 40, 93: 39,
                    122: 95, 125: 98, 145: 110, 146: 111, 168: 133, 1133: 122}.items():
    case(it, -mips, want=-other & M64)
for x in (0, 1, 89, 2 ** 40, 2 ** 63 - 1):
    case(it, x, want=x)

# ---- Make it, run it
os.makedirs(work + "/src", exist_ok=True)
with open(work + "/src/Operators.antt", "w", encoding="utf-8") as f:
    f.write("""from Prim.Native.Nat use ℕ
from Rattle.assembler.specs.Instructions use Bits16, Bits32, Bits64, Bits8
from RattleMini.Code use Code, bytes_of, ◌++◌, is_valid
use RattleMini.Words as Words
from RattleNative.Base use words as insns
use RattleNative.Machine as M
from std.Bool use false, true
from std.List use List, [], ◌++◌ as append, ◌∷◌

pub laid : List Code → List ℕ
laid [] = []
laid (first ∷ rest) =
    elim (is_valid first) [ true ↦ append (bytes_of first) (256 ∷ laid rest) | false ↦ 257 ∷ laid rest ]

abbrev pub value : List ℕ
value = laid [
  """ + ",\n  ".join(c[0] for c in codes) + "\n]\n")
answer = subprocess.run([os.environ["ANTT"], "nf", "--whole", "--step-limit", "40000000000", "src/Operators.antt", "value"],
                        cwd=work, capture_output=True, text=True)
if answer.returncode:
    sys.exit(answer.stdout[-3000:] + answer.stderr[-5000:])
blobs, now = [], []
for n in map(int, re.findall(r"\d+", answer.stdout)):
    if n == 256:
        blobs.append(now); now = []
    elif n == 257:
        sys.exit(f"invalid code: {codes[len(blobs)][0]}")
    else:
        now.append(n)
assert len(blobs) == len(codes) and not now

with open(work + "/cases.bin", "wb") as f:
    for op, a, b, c, memory, want, after in tests:
        based, b = (1, b[1]) if isinstance(b, tuple) else (0, b)
        f.write(struct.pack("<QQQQQQ", op, based, a, b, c, 0) + memory)
text = [""".set noreorder
.set noat
.text
.globl __start
__start:
  bal 1f
  nop
1: lui $16, %hi(cases)
  daddiu $16, $16, %lo(cases)
  lui $17, %hi(cases_end)
  daddiu $17, $17, %lo(cases_end)
  lui $18, %hi(out)
  daddiu $18, $18, %lo(out)
2: ld $8, 0($16)
  ld $9, 8($16)
  ld $4, 16($16)
  ld $5, 24($16)
  ld $6, 32($16)
  daddiu $19, $16, 48
  beq $9, $0, 3f
  nop
  daddu $5, $5, $19
3: lui $25, %hi(table)
  daddiu $25, $25, %lo(table)
  dsll $8, $8, 4
  daddu $25, $25, $8
  ld $20, 8($25)
  ld $25, 0($25)
  jalr $25
  nop
  beq $20, $0, 4f
  nop
  daddiu $20, $20, -2
  beq $20, $0, 5f
  move $10, $2
  b 5f
  move $10, $9
4: move $10, $4
5: sd $10, 0($18)
  ld $10, 0($19)
  ld $11, 8($19)
  sd $10, 8($18)
  sd $11, 16($18)
  daddiu $18, $18, 24
  daddiu $16, $16, 64
  bne $16, $17, 2b
  nop
  lui $5, %hi(out)
  daddiu $5, $5, %lo(out)
6: dsubu $6, $18, $5
  beq $6, $0, 7f
  nop
  addiu $4, $0, 1
  li $2, 5001
  syscall
  blez $2, 7f
  nop
  b 6b
  daddu $5, $5, $2
7: li $2, 5205
  move $4, $0
  syscall
"""]
for i, blob in enumerate(blobs):
    text.append(f".p2align 3\nop{i}:\n .byte " + ",".join(map(str, blob)) + "\n jr $ra\n nop\n")
text.append(".data\n.p2align 4\ntable:\n")
text += [f" .quad op{i}, {({4: 0, 2: 2, 9: 9})[c[1]]}\n" for i, c in enumerate(codes)]
text.append(".p2align 4\ncases: .incbin \"cases.bin\"\ncases_end:\n.bss\n.p2align 4\nout: .space %d\n" % (24 * len(tests)))
open(work + "/run.s", "w").write("".join(text))
for command in (["llvm-mc-20", "-triple=mips64el-linux-gnuabi64", "-mcpu=mips3", "-filetype=obj", "-o", "run.o", "run.s"],
                ["ld.lld", "-static", "-Ttext=0x400000", "-o", "run", "run.o"]):
    subprocess.run(command, cwd=work, check=True)
done = subprocess.run(["qemu-mips64el", *options, work + "/run"], capture_output=True)
if done.returncode or len(done.stdout) != 24 * len(tests):
    sys.exit(f"qemu: status {done.returncode}, {len(done.stdout)} bytes of {24 * len(tests)}; {done.stderr[:500]}")
bad, seen = 0, {}
for k, (op, a, b, c, memory, want, after) in enumerate(tests):
    got, left = struct.unpack("<Q", done.stdout[24 * k:24 * k + 8])[0], done.stdout[24 * k + 8:24 * k + 24]
    if got != want or left != after:
        bad += 1
        seen[op] = seen.get(op, 0) + 1
        if seen[op] <= 3:
            print(f"DIFF {codes[op][0]}: {a:#x}, {b if isinstance(b, tuple) else hex(b)}, {c:#x}, {memory.hex()}: "
                  f"got {got:#x} {left.hex()}, not {want:#x} {after.hex()}")
print(f"seed {seed} {' '.join(options)}: {len(codes)} operations, {len(tests)} cases, {bad} differ")
sys.exit(1 if bad else 0)
