#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""Run random small programs on the model and on a real machine, and compare the states.

This tests the model's `step` itself, with code fetched from memory: branches of every
kind (b, bc, bclr, bcctr, with and without LK and AA, every valid BO), loads and stores with
positive and negative displacements, with base register 0, and into places that the address
space forbids.

  steptest.py make WORKDIR [--count N] [--seed S]
      Draws N programs. AnTT (`antt nf`) encodes every instruction, and runs the model's
      `step` from a drawn state until `cia` is the end of the program, or a fault.
      Writes WORKDIR/bundle (programs t<k>, run.sh) and WORKDIR/expect.json.
  steptest.py check WORKDIR RESULTS
      Compares what run.sh wrote on the machine with the model.

A program file is: start-up code that installs a handler for SIGSEGV and loads every
register but r1 with the drawn state; the program; code that writes the 256 data bytes and
all registers to standard output and exits with status 0; the handler, which writes the
faulting address, the registers that the kernel saved, and the data bytes, and exits with
status 77. Registers 27 to 31 point at the data and are never written by a program; r1 is
never named by one (the kernel needs it to deliver the signal) and is not compared.

The model is told that the program's own bytes may be read and run and that the 256 data
bytes may be read and written, and nothing else. The programs are drawn so that, when the
model says a run is done, it never left those places.
"""
import argparse, json, os, random, re, struct, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
M64 = (1 << 64) - 1
BASE, DBASE, DATA_OFF, SIZE = 0x100000, 0x10020000, 0x8000, 256
D = DBASE + DATA_OFF                 # address of the data bytes
MARK = 1 << 70
POINTERS = {31: D, 30: D + 128, 29: D - 30000, 28: D + 32256, 27: D}
FREE = [0] + list(range(2, 27))      # registers a program may write
READ = FREE + list(POINTERS)         # registers a program may read
BOS = [0, 2, 4, 6, 7, 8, 10, 12, 14, 15, 16, 24, 25, 18, 26, 27, 20]   # every valid BO, with hints
BOS_KEEP = [b for b in BOS if b & 4]          # leave CTR alone
BOS_COUNT = [b for b in BOS if not b & 4]
WIDTHS = {"Bits8": 1, "Bits16": 2, "Bits32": 4, "Bits64": 8}
EDGE = [0, 1, 2, 0xFF, 0x7FFF, 0x8000, 0xFFFF, 0x7FFFFFFF, 0x80000000, 0xFFFFFFFF, 1 << 32, (1 << 63) - 1,
        1 << 63, M64, M64 - 1]


def b(x):
    return "true" if x else "false"


def lc(r, c):
    """the compiler's five instructions that load a constant"""
    return ["Addis %d 0 %d" % (r, c >> 48 & 0xFFFF), "Imm Ori %d %d %d" % (r, r, c >> 32 & 0xFFFF),
            "Rotate Rldicr %d %d 32 31 false" % (r, r), "Imm Oris %d %d %d" % (r, r, c >> 16 & 0xFFFF),
            "Imm Ori %d %d %d" % (r, r, c & 0xFFFF)]


class Gen:
    def __init__(self, rng):
        self.rng = rng
        self.kinds = set()

    def w(self):
        return self.rng.choice(FREE)

    def r(self):
        return self.rng.choice(READ)

    def straight(self, spr):
        g, k = self.rng, self.rng.randrange(22 if spr else 20)
        imm = g.choice([g.randrange(65536), g.choice([0, 1, 0x7FFF, 0x8000, 0xFFFF])])
        rc, oe = b(g.random() < 0.3), b(g.random() < 0.3)
        if k == 0: return "Addi %d %d %d" % (self.w(), self.r(), imm)
        if k == 1: return "Addis %d %d %d" % (self.w(), self.r(), imm)
        if k == 2: return "Addic %d %d %d %s" % (self.w(), self.r(), imm, rc)
        if k == 3: return "%s %d %d %d" % (g.choice(["Subfic", "Mulli"]), self.w(), self.r(), imm)
        if k == 4: return "%s %d %s %d %d" % (g.choice(["Cmpi", "Cmpli"]), g.randrange(8), b(g.random() < 0.7), self.r(), imm)
        if k == 5: return "Imm %s %d %d %d" % (g.choice(["Ori", "Oris", "Xori", "Xoris", "AndiDot", "AndisDot"]), self.r(), self.w(), imm)
        if k in (6, 7): return "Arith %s %d %d %d %s %s" % (g.choice(["Add", "Addc", "Adde", "Subf", "Subfc", "Subfe", "Mulld"]), self.w(), self.r(), self.r(), oe, rc)
        if k == 8: return "Arith %s %d %d 0 %s %s" % (g.choice(["Neg", "Addze", "Addme", "Subfze", "Subfme"]), self.w(), self.r(), oe, rc)
        if k == 9: return "Arith %s %d %d %d false %s" % (g.choice(["Mulhd", "Mulhdu"]), self.w(), self.r(), self.r(), rc)
        if k in (10, 11): return "Logic %s %d %d %d %s" % (g.choice(["And", "Or", "Xor", "Nand", "Nor", "Eqv", "Andc", "Orc", "Sld", "Srd", "Srad"]), self.r(), self.w(), self.r(), rc)
        if k == 12:
            op = g.choice(["Extsb", "Extsh", "Extsw", "Cntlzd", "Cnttzd", "Popcntd"])
            return "Unary %s %d %d %s" % (op, self.r(), self.w(), "false" if op == "Popcntd" else rc)
        if k in (13, 14): return "%s %d %s %d %d" % (g.choice(["Cmp", "Cmpl"]), g.randrange(8), b(g.random() < 0.7), self.r(), self.r())
        if k == 15: return "Sradi %d %d %d %s" % (self.r(), self.w(), g.randrange(64), rc)
        if k == 16: return "Rotate %s %d %d %d %d %s" % (g.choice(["Rldicl", "Rldicr", "Rldic", "Rldimi"]), self.r(), self.w(), g.randrange(64), g.randrange(64), rc)
        if k == 17: return "Isel %d %d %d %d" % (self.w(), self.r(), self.r(), g.randrange(32))
        if k == 18: return g.choice(["Mfspr %d %s" % (self.w(), g.choice(["Lr", "Ctr", "Xer"])), "Mfcr %d" % self.w()])
        if k == 19: return g.choice(["Mtcrf %d %d" % (self.r(), g.randrange(256)), "Mtocrf %d %d" % (self.r(), 1 << g.randrange(8))])
        return "Mtspr %d %s" % (self.r(), g.choice(["Lr", "Ctr", "Xer"]))

    def place(self, width):
        """a base register and a displacement field that reach the data"""
        g, n = self.rng, WIDTHS[width]
        x = g.randrange(0, SIZE - n + 1)
        if width == "Bits64":
            x -= x % 4
        ra = g.choice(list(POINTERS))
        d = D + x - POINTERS[ra]
        assert -32768 <= d < 32768
        self.kinds.add("%s base r%d displacement %s" % ("access", ra, "negative" if d < 0 else "zero" if d == 0 else "positive"))
        return ra, d & 0xFFFF

    def access(self):
        width = self.rng.choice(list(WIDTHS))
        ra, d = self.place(width)
        if self.rng.random() < 0.5:
            self.kinds.add("load " + width)
            return "Load %s %d %d %d" % (width, self.w(), ra, d)
        self.kinds.add("store " + width)
        return "Store %s %d %d %d" % (width, self.r(), ra, d)

    def plain(self, n, spr):
        return [self.access() if self.rng.random() < 0.3 else self.straight(spr) for _ in range(n)]

    def block(self, at, depth, n):
        """n items that begin at address `at`"""
        out = []
        for _ in range(n):
            out += self.item(at + 4 * len(out), depth)
        return out

    def item(self, at, depth):
        g = self.rng
        k = g.random()
        if depth == 0 or k < 0.3:
            return self.plain(1, True)
        lk = g.random() < 0.4
        bo, bi = g.choice(BOS), g.randrange(32)
        if k < 0.42:          # forward over a block, relative
            body = self.block(at + 4, depth - 1, g.randrange(0, 4))
            if g.random() < 0.25:
                self.kinds.add("b forward" + (" lk" if lk else ""))
                return ["Branch %d false %s" % (len(body) + 1, b(lk))] + body
            self.kinds.add("bc forward bo=%d%s" % (bo, " lk" if lk else ""))
            return ["BranchCond %d %d %d false %s" % (bo, bi, len(body) + 1, b(lk))] + body
        if k < 0.5:           # forward over a block, absolute
            body = self.block(at + 4, depth - 1, g.randrange(0, 4))
            self.kinds.add("ba" + (" lk" if lk else ""))
            return ["Branch %d true %s" % ((at + 4 * (len(body) + 1)) // 4, b(lk))] + body
        if k < 0.62:          # a loop that counts down
            t, n = self.w(), g.randrange(1, 6)
            body = self.plain(g.randrange(1, 4), False)
            bo = g.choice(BOS_COUNT)
            self.kinds.add("bc backward bo=%d%s" % (bo, " lk" if lk else ""))
            return (["Addi %d 0 %d" % (t, n), "Mtspr %d Ctr" % t] + body
                    + ["BranchCond %d %d %d false %s" % (bo, bi, (1 << 14) - len(body), b(lk))])
        if k < 0.74:          # call and return
            body = self.plain(g.randrange(0, 3), False)
            ret = []
            if g.random() < 0.5:
                rbo = g.choice(BOS_KEEP)
                self.kinds.add("bclr bo=%d" % rbo)
                ret.append("BranchLr %d %d false" % (rbo, g.randrange(32)))
            rlk = g.random() < 0.3
            self.kinds.add("blr" + (" lk" if rlk else ""))
            ret.append("BranchLr 20 %d %s" % (g.randrange(32), b(rlk)))
            f = body + ret
            if g.random() < 0.7:
                self.kinds.add("bl backward")
                call = "Branch %d false true" % ((1 << 24) - len(f))
            else:
                self.kinds.add("bcl backward bo=20")
                call = "BranchCond 20 %d %d false true" % (g.randrange(32), (1 << 14) - len(f))
            return ["Branch %d false false" % (len(f) + 1)] + f + [call]
        if k < 0.95:          # through CTR or LR, to a label after a block
            t = self.w()
            body = self.block(at + 28, depth - 1, g.randrange(0, 3))
            target = at + 28 + 4 * len(body) + g.randrange(4)     # the low two digits are dropped
            if g.random() < 0.5:
                bo = g.choice(BOS_KEEP)
                self.kinds.add("bcctr bo=%d%s" % (bo, " lk" if lk else ""))
                return lc(t, target) + ["Mtspr %d Ctr" % t, "BranchCtr %d %d %s" % (bo, bi, b(lk))] + body
            self.kinds.add("bclr bo=%d%s" % (bo, " lk" if lk else ""))
            return lc(t, target) + ["Mtspr %d Lr" % t, "BranchLr %d %d %s" % (bo, bi, b(lk))] + body
        # what the address space forbids, or a place that only base register 0 names
        j = g.randrange(6)
        width = g.choice(list(WIDTHS))
        d = g.randrange(65536)
        if width == "Bits64":
            d -= d % 4
        if j == 0:
            self.kinds.add("load base 0")
            return ["Load %s %d 0 %d" % (width, self.w(), d)]
        if j == 1:
            self.kinds.add("store base 0")
            return ["Store %s %d 0 %d" % (width, self.r(), d)]
        if j == 2:
            self.kinds.add("bca")
            return ["BranchCond %d %d %d true %s" % (bo, bi, g.randrange(1 << 14), b(lk))]
        if j == 3:
            self.kinds.add("ba to a place that is not mapped")
            return ["Branch %d true %s" % (g.choice([g.randrange(1024), (1 << 24) - 1 - g.randrange(1024)]), b(lk))]
        t = self.w()
        if j == 4:
            self.kinds.add("store into the program")
            return lc(t, at) + ["Store %s %d %d 0" % (width, self.r(), t)]
        self.kinds.add("load from the program")
        return lc(t, at) + ["Load %s %d %d 0" % (width, self.w(), t)]


def lst(xs):
    return "(" + "".join(x + " ∷ " for x in xs) + "[])"


HEAD = """from PPC64.Core use Core, Profile, Rights
from PPC64.Decode use decode
from PPC64.Exec use access_of
from PPC64.Insn use
    Add, Addc, Adde, Addi, Addic, Addis, Addme, Addze, And, Andc, AndiDot, AndisDot, Arith, Bits16, Bits32,
    Bits64, Bits8, Branch, BranchCond, BranchCtr, BranchLr, Cmp, Cmpi, Cmpl, Cmpli, Cntlzd, Cnttzd, Ctr, Eqv,
    Extsb, Extsh, Extsw, Imm, Insn, Isel, Load, Logic, Lr, Mfcr, Mfspr, Mtcrf, Mtocrf, Mtspr, Mulhd, Mulhdu,
    Mulld, Mulli, Nand, Neg, Nor, Or, Orc, Ori, Oris, Popcntd, Rldic, Rldicl, Rldicr, Rldimi, Rotate, Sc, Sld,
    Srad, Sradi, Srd, Store, Subf, Subfc, Subfe, Subfic, Subfme, Subfze, Unary, Xer, Xor, Xori, Xoris
from PPC64.Machine use Outcome, done, fault, step, stuck, system_call
from PPC64.Memory use Access, all_pass, load, reads, writes
from PPC64.Replay use nth, power9
from PPC64Compiler.Encode use encode
from PPC64Compiler.Valid use valid
from Prim.Native.Nat use suc, zero, ℕ, ◌%◌, ◌*◌, ◌+◌, ◌-◌, ◌/◌, ◌^◌
from native.Bool use eqb, leb, ltb
from std.Bool use Bool, cond, false, true, ◌&&◌, ◌||◌
from std.List use List, [], map, ◌++◌, ◌∷◌
from std.Option use Option, none, some

len : List Insn → ℕ
len [] = 0
len (i ∷ is) = suc (len is)

all_valid : List Insn → Bool
all_valid [] = true
all_valid (i ∷ is) = valid i && all_valid is

-- the words of the instructions, or one number that is no word if a field does not fit
words_of : List Insn → List ℕ
words_of is = cond (all_valid is) (map encode is) (4294967296 ∷ [])

from_to : (ℕ → ℕ) → ℕ → ℕ → List ℕ → List ℕ
from_to f zero a rest = rest
from_to f (suc n) a rest = f a ∷ from_to f n (a + 1) rest

dump : Core → List ℕ
dump s = from_to s.gpr 32 0 (s.lr ∷ s.ctr ∷ s.cr ∷ s.xer ∷ s.cia ∷ from_to s.bytes 256 DATA [])

place : Access → ℕ
place (reads part) = part.start
place (writes part) = part.start

reached : Option Access → ℕ
reached none = 0
reached (some a) = place a

reached_by : Option Insn → Core → ℕ
reached_by none s = 0
reached_by (some i) s = reached (access_of i s)

-- the address that the fault is about: the instruction's own, or the one it reaches
fault_address : Rights → Core → ℕ
fault_address rights s =
    cond (all_pass rights.executable 4 s.cia) (reached_by (decode (load 4 s.cia s.bytes)) s) s.cia

and_out : Rights → Outcome → (Core → List ℕ) → List ℕ
and_out rights (done s) f = f s
and_out rights (system_call lev s) f = 4 ∷ []
and_out rights (fault s) f = 1 ∷ fault_address rights s ∷ dump s
and_out rights (stuck s) f = 2 ∷ []

-- 0 and the state when `cia` is the end; 1, the address and the state at a fault
drive : ℕ → ℕ → Rights → Core → List ℕ
drive zero end rights s = 3 ∷ []
drive (suc n) end rights s =
    cond (eqb s.cia end) (0 ∷ dump s) (and_out rights (step power9 rights s) (drive n end rights))

test : List ℕ → ℕ → ℕ → ℕ → ℕ → List ℕ → List Insn → List ℕ
test g cr xer lr ctr held body =
    let ws = words_of body in
    let end = START + 4 * len body in
    let in_text : ℕ → Bool = λ a. leb START a && ltb a end in
    let in_data : ℕ → Bool = λ a. leb DATA a && ltb a (DATA + 256) in
    let rights : Rights =
          record { text = λ _. none; readable = λ a. in_text a || in_data a; writable = in_data; executable = in_text } in
    drive BOUND end rights (record {
      gpr = nth g; cr = cr; xer = xer; lr = lr; ctr = ctr; cia = START;
      bytes = λ a.
        cond (in_text a) (nth ws ((a - START) / 4) / 2 ^ (8 * ((a - START) % 4)) % 256)
          (cond (in_data a) (nth held (a - DATA)) 0);
    })

"""


def antt_nf(workdir, antt, name):
    p = subprocess.run([antt, "nf", "--step-limit", "400000000000", os.path.join(workdir, "src", "T.antt"), name],
                       capture_output=True, text=True, cwd=workdir)
    if p.returncode != 0:
        sys.exit("antt nf %s failed: %s" % (name, (p.stdout + p.stderr)[-3000:]))
    return p.stdout


def split_lists(out, count):
    lists, cur = [], []
    for n in (int(n) for n in re.findall(r"\d+", out)):
        if n == MARK:
            lists.append(cur); cur = []
        else:
            cur.append(n)
    if len(lists) != count:
        sys.exit("expected %d lists, antt printed %d" % (count, len(lists)))
    return lists


def prologue(st):
    p = lc(31, D) + ["Addi 0 0 173", "Addi 3 0 11", "Addi 4 31 %d" % SIGACT, "Addi 5 0 0", "Addi 6 0 8", "Sc 0"]
    p += lc(3, st["xer"]) + ["Mtspr 3 Xer"] + lc(3, st["lr"]) + ["Mtspr 3 Lr"] + lc(3, st["ctr"]) + ["Mtspr 3 Ctr"]
    p += lc(3, st["cr"]) + ["Mtcrf 3 255"]
    for r in [0] + list(range(2, 31)):
        p += lc(r, st["gpr"][r])
    return p


DUMP, SIGACT, SCRATCH = 256, 544, 576          # offsets from D
EPILOGUE = (["Store Bits64 %d 31 %d" % (r, DUMP + 8 * r) for r in range(32)]
            + ["Mfspr 0 Lr", "Store Bits64 0 31 %d" % (DUMP + 256), "Mfspr 0 Ctr", "Store Bits64 0 31 %d" % (DUMP + 264),
               "Mfcr 0", "Store Bits64 0 31 %d" % (DUMP + 272), "Mfspr 0 Xer", "Store Bits64 0 31 %d" % (DUMP + 280),
               "Addi 0 0 4", "Addi 3 0 1", "Logic Or 31 4 31 false", "Addi 5 0 544", "Sc 0",
               "Addi 0 0 1", "Addi 3 0 0", "Sc 0"])
GP_REGS = 232                                  # offset of the saved registers in the handler's third argument
HANDLER = (["Load Bits64 6 4 16", "Logic Or 5 30 5 false"] + lc(31, D)
           + ["Store Bits64 6 31 %d" % SCRATCH,
              "Addi 0 0 4", "Addi 3 0 1", "Addi 4 31 %d" % SCRATCH, "Addi 5 0 8", "Sc 0",
              "Addi 0 0 4", "Addi 3 0 1", "Addi 4 30 %d" % GP_REGS, "Addi 5 0 384", "Sc 0",
              "Addi 0 0 4", "Addi 3 0 1", "Logic Or 31 4 31 false", "Addi 5 0 256", "Sc 0",
              "Addi 0 0 1", "Addi 3 0 77", "Sc 0"])
PRO_LEN = len(prologue({"xer": 0, "lr": 0, "ctr": 0, "cr": 0, "gpr": [0] * 32}))
START = BASE + 176 + 4 * PRO_LEN               # address of the program's first instruction


def elf(code_words, data, handler_at):
    code = b"".join(struct.pack("<I", w) for w in code_words)
    assert 176 + len(code) <= DATA_OFF
    area = bytes(data) + bytes(DUMP + 288 - SIZE) + struct.pack("<QQQQ", handler_at, 4, 0, 0) + bytes(64)
    body = code + bytes(DATA_OFF - 176 - len(code)) + area
    size = 176 + len(body)
    ident = b"\x7fELF" + bytes([2, 1, 1, 0]) + bytes(8)
    header = ident + struct.pack("<HHIQQQIHHHHHH", 2, 21, 1, BASE + 176, 64, 0, 2, 64, 56, 2, 64, 0, 0)
    text = struct.pack("<IIQQQQQQ", 1, 5, 0, BASE, BASE, size, size, 0x10000)
    again = struct.pack("<IIQQQQQQ", 1, 6, 0, DBASE, DBASE, size, size, 0x10000)
    return header + text + again + body


def make(a):
    rng = random.Random(a.seed)
    progs, kinds = [], {}
    while len(progs) < a.count:
        g = Gen(rng)
        body = g.block(START, rng.choice([1, 2, 2, 3]), rng.randrange(1, 9))
        if len(body) > 150:
            continue
        st = {"gpr": [rng.choice([rng.getrandbits(64), rng.choice(EDGE), rng.getrandbits(rng.choice([4, 16, 32]))])
                      for _ in range(32)],
              "cr": rng.getrandbits(32), "xer": sum(rng.getrandbits(1) << k for k in (31, 30, 29, 19, 18)),
              "lr": rng.getrandbits(64), "ctr": rng.choice([rng.getrandbits(64), rng.randrange(4)])}
        for r, v in POINTERS.items():
            st["gpr"][r] = v
        st["gpr"][1] = 0
        if rng.random() < 0.5:
            st["gpr"][0] = D + 64         # were base register 0 read as r0, the access would be allowed
        progs.append((body, st, [rng.getrandbits(8) for _ in range(SIZE)], sorted(g.kinds)))
    src = os.path.join(a.workdir, "src")
    os.makedirs(src, exist_ok=True)
    comp = os.path.join(ROOT, "compiler")
    mounts = json.load(open(os.path.join(comp, "antt-project.json")))["mounts"]
    mounts = {k: v if os.path.isabs(v) else os.path.join(comp, v) for k, v in mounts.items()}
    mounts["PPC64Compiler"] = comp
    json.dump({"name": "StepTest", "mounts": mounts, "native-extensions": ["nat"]},
              open(os.path.join(a.workdir, "antt-project.json"), "w"))
    open(os.path.join(src, "Lib.antt"), "w").write("pub mod T\n")
    head = HEAD.replace("BOUND", os.environ.get("STEPTEST_BOUND", "4000")).replace("START", str(START)).replace("DATA", str(D))

    def evaluate(name, lines):
        out = []
        for i in range(0, len(lines), 25):
            part = lines[i:i + 25]
            with open(os.path.join(src, "T.antt"), "w") as f:
                f.write(head + "pub %s : List ℕ\n%s =\n" % (name, name))
                for line in part:
                    f.write("    %s ++ (%d ∷ (\n" % (line, MARK))
                f.write("    []" + "))" * len(part) + "\n")
            out += split_lists(antt_nf(a.workdir, a.antt, name), len(part))
        return out

    common = evaluate("common", ["words_of " + lst(EPILOGUE), "words_of " + lst(HANDLER)])
    starts = evaluate("starts", ["words_of " + lst(prologue(st)) for _, st, _, _ in progs])
    bodies = evaluate("bodies", ["words_of " + lst(body) for body, _, _, _ in progs])
    runs = evaluate("runs", ["test %s %d %d %d %d %s %s" % (
        lst(str(v) for v in st["gpr"]), st["cr"], st["xer"], st["lr"], st["ctr"], lst(str(x) for x in data), lst(body))
        for body, st, data, _ in progs])
    for ws in common + starts + bodies:
        assert all(w < 1 << 32 for w in ws), "an instruction's field does not fit"
    bundle = os.path.join(a.workdir, "bundle")
    os.makedirs(bundle, exist_ok=True)
    expect, verdicts = [], {}
    for n, ((body, st, data, ks), pro, ws, run) in enumerate(zip(progs, starts, bodies, runs)):
        assert len(pro) == PRO_LEN and len(ws) == len(body)
        handler_at = START + 4 * (len(ws) + len(common[0]))
        path = os.path.join(bundle, "t%d" % n)
        open(path, "wb").write(elf(pro + ws + common[0] + common[1], data, handler_at))
        os.chmod(path, 0o755)
        verdicts[run[0]] = verdicts.get(run[0], 0) + 1
        for k in ks:
            kinds.setdefault(k, [0, 0])[0 if run[0] == 0 else 1] += 1
        expect.append({"body": body, "state": st, "data": data, "kinds": ks, "model": run})
    if set(verdicts) - {0, 1}:
        sys.exit("the model was stuck, ran out of steps or met a system call: %r" % verdicts)
    json.dump(expect, open(os.path.join(a.workdir, "expect.json"), "w"))
    with open(os.path.join(bundle, "run.sh"), "w") as f:
        f.write("#!/bin/sh\n# Runs every test program; one line per run: program, exit status, the bytes written (hex).\n"
                "cd \"$(dirname \"$0\")\" || exit 1\n: > results.txt\nn=0\nwhile [ $n -lt %d ]; do\n"
                "  out=$(./t$n | od -An -v -tx1 | tr -d ' \\n'); st=$(./t$n > /dev/null; echo $?)\n"
                "  echo \"$n $st $out\" >> results.txt\n  n=$((n+1))\ndone\n"
                "uname -m >> results.txt; grep -m1 '^cpu' /proc/cpuinfo >> results.txt; grep -m1 '^revision' /proc/cpuinfo >> results.txt\n"
                % len(progs))
    os.chmod(os.path.join(bundle, "run.sh"), 0o755)
    print("%d programs, %d to %d instructions; the model says: %d run to the end, %d fault" % (
        len(progs), min(len(x["body"]) for x in expect), max(len(x["body"]) for x in expect),
        verdicts.get(0, 0), verdicts.get(1, 0)))
    print("programs with each kind of instruction (ending at the end, ending in a fault):")
    for k in sorted(kinds):
        print("  %-45s %4d %4d" % (k, kinds[k][0], kinds[k][1]))


def words64(raw):
    return [int.from_bytes(raw[i:i + 8], "little") for i in range(0, len(raw), 8)]


def compare(x, st, raw):
    """the list of differences between the model's run and the machine's output"""
    m = x["model"]
    gpr, (lr, ctr, cr, xer, cia), data = m[-293:-261], m[-261:-256], m[-256:]
    bad = []
    if m[0] == 0:
        if st != 0 or len(raw) != 544:
            return ["machine: status %s, %d bytes; model: ran to the end" % (st, len(raw))]
        got, mdata = words64(raw[256:]), list(raw[:256])
        ggpr, glr, gctr, gcr, gxer = got[:32], got[32], got[33], got[34], got[35]
    else:
        if st != 77 or len(raw) != 8 + 384 + 256:
            return ["machine: status %s, %d bytes; model: fault at %#x" % (st, len(raw), m[1])]
        got, mdata = words64(raw[:392]), list(raw[392:])
        regs = got[1:]
        ggpr, glr, gctr, gcr, gxer = regs[:32], regs[36], regs[35], regs[38], regs[37]
        if got[0] != m[1]:
            bad.append("fault address: machine %#x, model %#x" % (got[0], m[1]))
        if regs[32] != cia:
            bad.append("nip: machine %#x, model %#x" % (regs[32], cia))
    for r in range(32):
        if r != 1 and ggpr[r] != gpr[r]:
            bad.append("r%d: machine %#x, model %#x" % (r, ggpr[r], gpr[r]))
    for name, g, w in (("lr", glr, lr), ("ctr", gctr, ctr), ("cr", gcr, cr), ("xer", gxer, xer)):
        if g != w:
            bad.append("%s: machine %#x, model %#x" % (name, g, w))
    if mdata != data:
        bad.append("data bytes differ")
    return bad


def check(a):
    expect = json.load(open(os.path.join(a.workdir, "expect.json")))
    got, tail = {}, []
    for line in open(a.results):
        f = line.split()
        if len(f) in (2, 3) and f[0].isdigit():
            got[int(f[0])] = (int(f[1]), bytes.fromhex(f[2]) if len(f) == 3 else b"")
        else:
            tail.append(line.strip())
    ok = [0, 0]
    total = [0, 0]
    for n, x in enumerate(expect):
        st, raw = got.get(n, (None, b""))
        k = 0 if x["model"][0] == 0 else 1
        total[k] += 1
        bad = compare(x, st, raw)
        if bad:
            print("MISMATCH t%d (%s): %s" % (n, ", ".join(x["kinds"]), "; ".join(bad[:6])))
        else:
            ok[k] += 1
    print("machine: " + "; ".join(tail))
    print("programs that the model runs to the end: %d; the machine's registers and data bytes equal the model's: %d"
          % (total[0], ok[0]))
    print("programs that the model ends in a fault: %d; the machine's fault address, saved registers and data bytes "
          "equal the model's: %d" % (total[1], ok[1]))
    sys.exit(0 if ok == total else 1)


ap = argparse.ArgumentParser()
sub = ap.add_subparsers(dest="cmd", required=True)
m = sub.add_parser("make"); m.add_argument("workdir"); m.add_argument("--count", type=int, default=500)
m.add_argument("--seed", type=int, default=1); m.add_argument("--antt", default=os.environ.get("ANTT", "antt"))
c = sub.add_parser("check"); c.add_argument("workdir"); c.add_argument("results")
a = ap.parse_args()
make(a) if a.cmd == "make" else check(a)
