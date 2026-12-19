#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
"""Compares targets/mips64/Encode.antt with LLVM's assembler, held to MIPS III.

encoder.py WORK [SEED [COUNT]]

WORK is a scratch folder, in a project that can import RattleNative (see encoder.sh). Makes COUNT
random uses of each instruction that Encode.antt defines, and the edges of each operand, evaluates
them with antt, assembles the same lines with llvm-mc -mcpu=mips3, and compares the words. A
definition with no test here fails the run, and so does one that mips3 refuses.
"""
import os, random, re, subprocess, sys

work = sys.argv[1]
seed = int(sys.argv[2]) if len(sys.argv) > 2 else 1
count = int(sys.argv[3]) if len(sys.argv) > 3 else 60
rng = random.Random(seed)
here = os.path.dirname(os.path.realpath(__file__))
source = open(os.path.join(here, "../../targets/mips64/Encode.antt"), encoding="utf-8").read()

# The text for LLVM of each form. In it d, s, t are registers, f, g, h float registers, u an unsigned
# and i a signed 16-bit number, a a shift below 32, w a word offset of a branch.
R3 = "daddu dsubu and or xor nor slt sltu sllv srlv dsllv dsrlv dsrav".split()
SH = "sll dsll dsrl dsll32 dsrl32 dsra32".split()
MEM = "lbu lhu lw lwl lwr ld ldl ldr sb swl swr sd sdl sdr ll lld sc scd".split()
forms = {n: ("d s t", "%s ${d}, ${s}, ${t}" % n) for n in R3}
forms |= {n: ("d s a", "%s ${d}, ${s}, {a}" % n) for n in SH}
forms |= {n: ("d i s", "%s ${d}, {i}(${s})" % n) for n in MEM}
forms |= {n: ("d s i", "%s ${d}, ${s}, {i}" % n) for n in ("daddiu", "sltiu")}
forms |= {n: ("d s u", "%s ${d}, ${s}, {u}" % n) for n in ("andi", "ori", "xori")}
forms |= {
    "nop": ("", "nop"), "sync": ("", "sync"), "syscall": ("", "syscall"), "break": ("", "break"),
    "dmultu": ("s t", "dmultu ${s}, ${t}"), "ddivu": ("s t", "ddivu $zero, ${s}, ${t}"),
    "mfhi": ("d", "mfhi ${d}"), "mflo": ("d", "mflo ${d}"), "lui": ("d u", "lui ${d}, {u}"),
    "beq": ("s t w", "beq ${s}, ${t}, {b}"), "bne": ("s t w", "bne ${s}, ${t}, {b}"),
    "bgez": ("s w", "bgez ${s}, {b}"), "bal": ("w", "bal {b}"), "jr": ("s", "jr ${s}"),
    "jalr": ("d s", "jalr ${d}, ${s}"),
    "bc1f": ("w", "bc1f {b}"), "bc1t": ("w", "bc1t {b}"),
}
forms |= {n: ("d f", n + " ${d}, $f{f}") for n in ("mfc1", "dmfc1", "mtc1", "dmtc1")}
for name in ("add", "sub", "mul", "div"):
    forms["f" + name] = ("m f g h", name + ".{m} $f{f}, $f{g}, $f{h}")
forms["fsqrt"] = ("m f g", "sqrt.{m} $f{f}, $f{g}")
for name in ("round", "trunc", "ceil", "floor"):
    forms[name + "_l"] = ("m f g", name + ".l.{m} $f{f}, $f{g}")
forms["cvt_s"] = ("n f g", "cvt.s.{m} $f{f}, $f{g}")
forms["cvt_d"] = ("o f g", "cvt.d.{m} $f{f}, $f{g}")
for name in ("eq", "olt", "ole"):
    forms["c_" + name] = ("m f g", "c." + name + ".{m} $f{f}, $f{g}")

helpers = {"in_field", "reg", "imm", "minus", "plus", "special", "immediate", "float", "single",
           "double", "long"}
defined = set(re.findall(r"^abbrev pub (\w+) :", source, re.M))
missing, extra = defined - helpers - set(forms), set(forms) - defined
if missing or extra:
    sys.exit(f"no test for {sorted(missing)}; not defined: {sorted(extra)}")

FORMATS = {"m": ["s", "d"], "n": ["d", "l"], "o": ["s", "l"]}
CODE = {"s": "16", "d": "17", "l": "21"}

def signed(n):
    return f"(E.plus {n})" if n >= 0 else f"(E.minus {-n})"

def one(kinds, text, edge):
    v, args = {}, []
    for k in kinds.split():
        if k in "dstfgh":
            n = v[k] = rng.choice([0, 31]) if edge else rng.randrange(32)
            args.append(str(n))
        elif k == "a":
            n = v[k] = rng.choice([0, 31]) if edge else rng.randrange(32)
            args.append(str(n))
        elif k == "u":
            n = v[k] = rng.choice([0, 0x7fff, 0x8000, 0xffff]) if edge else rng.randrange(65536)
            args.append(str(n))
        elif k == "i":
            n = v[k] = rng.choice([0, -1, 32767, -32768]) if edge else rng.randrange(-32768, 32768)
            args.append(signed(n))
        elif k == "w":
            n = rng.choice([0, -1, 32767, -32768]) if edge else rng.randrange(-32768, 32768)
            v["b"] = n * 4
            args.append(signed(n))
        else:
            v["m"] = rng.choice(FORMATS[k])
            args.append(CODE[v["m"]])
    return text.format(**v), " ".join(args)

uses = []
for name, (kinds, text) in sorted(forms.items()):
    for k in range(1 if not kinds else count + 12):
        line, args = one(kinds, text, k >= count)
        uses.append((name, line, f"E.{name} {args}".strip()))

os.makedirs(work + "/src", exist_ok=True)
with open(work + "/src/Encoded.antt", "w", encoding="utf-8") as f:
    f.write("from Prim.Native.Nat use ℕ\nuse RattleNative.Encode as E\nfrom std.List use List, [], ◌∷◌\n\n"
            "abbrev pub value : List ℕ\nvalue = [\n  " + ",\n  ".join(u[2] for u in uses) + "\n]\n")
answer = subprocess.run(
    [os.environ["ANTT"], "nf", "--whole", "--step-limit", "4000000000", "src/Encoded.antt", "value"],
    cwd=work, capture_output=True, text=True)
if answer.returncode:
    sys.exit(answer.stdout[-2000:] + answer.stderr[-4000:])
body = answer.stdout
ours = [int(x) for x in re.findall(r"\d+", body.split("value")[-1])]

assembled = subprocess.run(
    ["llvm-mc-20", "-triple=mips64el-linux-gnuabi64", "-mcpu=mips3", "-show-encoding"],
    input=".set noreorder\n.set noat\n.set nomacro\n" + "\n".join(u[1] for u in uses) + "\n",
    capture_output=True, text=True)
if assembled.returncode or "error" in assembled.stderr:
    sys.exit(assembled.stderr[:4000])
theirs = [int.from_bytes(bytes(int(b, 16) for b in m.split(",")), "little")
          for m in re.findall(r"encoding: \[([^\]]*)\]", assembled.stdout)]
if not len(ours) == len(theirs) == len(uses):
    sys.exit(f"{len(uses)} uses, {len(ours)} numbers from antt, {len(theirs)} from LLVM")
bad = [(u, a, b) for u, a, b in zip(uses, ours, theirs) if a != b]
for (name, line, expression), a, b in bad[:20]:
    print(f"DIFF {name}: {line}   ours {a:08x}   LLVM {b:08x}")
print(f"seed {seed}: {len(forms)} instructions, {len(uses)} uses, {len(bad)} differ")
sys.exit(1 if bad else 0)
