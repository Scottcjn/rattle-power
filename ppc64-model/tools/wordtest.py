#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""Test the word compiler's code on a real machine.

  wordtest.py make WORKDIR [--count N] [--seed S]
      Draws N random commands. Has AnTT evaluate `compile c` (the function that the theorem
      `command_runs` is about) and the memory that `after frame c` gives, for a frame and 256
      bytes of memory drawn at random. Writes WORKDIR/bundle (programs c<k>, run.sh) and
      WORKDIR/expect.json.
  wordtest.py check WORKDIR RESULTS
      Compares what run.sh wrote on the machine with AnTT's `after`, and with a separate
      evaluator written in Python below.

Each program maps its own file a second time, readable and writable, at 0x10020000; the 256
bytes lie there. It puts the frame pointer (the address of byte 128) in register 31 and the
thread pointer (the address of byte 64) in register 13, runs the command's code, writes the
256 bytes to standard output, and exits with status 0. Start-up and exit code and the kernel
are outside the theorem.
"""
import argparse, json, os, random, re, struct, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
M = (1 << 64) - 1
BASE, DBASE, SIZE = 0x10000000, 0x10020000, 256
WIDTHS = {"Bits8": 1, "Bits16": 2, "Bits32": 4, "Bits64": 8}
OPS = ["add", "subtract", "multiply", "and", "or", "xor"]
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
    if k < 0.75:
        return ("below", rng.randrange(0, 129))
    return ("binary", "add", ("thread_pointer",), ("number", rng.randrange(0, 185)))


def rand_value(rng, depth):
    k = rng.random()
    if depth == 0 or k < 0.2:
        j = rng.random()
        if j < 0.6:
            return ("number", rand_number(rng))
        if j < 0.7:
            return ("thread_pointer",)
        return rand_address(rng, 0)
    if k < 0.45:
        return ("load", rng.choice(list(WIDTHS)), rand_address(rng, depth - 1))
    if k < 0.85:
        return ("binary", rng.choice(OPS), rand_value(rng, depth - 1), rand_value(rng, depth - 1))
    return ("choose", rand_test(rng, depth - 1), rand_value(rng, depth - 1), rand_value(rng, depth - 1))


def rand_command(rng, depth):
    k = rng.random()
    if depth == 0 or k < 0.45:
        if rng.random() < 0.05:
            return ("skip",)
        return ("store", rng.choice(list(WIDTHS)), rand_address(rng, 2), rand_value(rng, rng.choice([0, 1, 2, 3])))
    if k < 0.8:
        return ("then", rand_command(rng, depth - 1), rand_command(rng, depth - 1))
    return ("branch", rand_test(rng, 2), rand_command(rng, depth - 1), rand_command(rng, depth - 1))


def height(w):
    t = w[0]
    if t in ("number", "below", "above", "thread_pointer"):
        return 1
    if t == "load":
        return height(w[2])
    if t == "binary":
        return max(height(w[2]), height(w[3]) + 1)
    return max(height(w[1]), height(w[2]), height(w[3]))


def registers(c):
    t = c[0]
    if t == "skip":
        return 0
    if t == "then":
        return max(registers(c[1]), registers(c[2]))
    if t == "branch":
        return max(height(c[1]), registers(c[2]), registers(c[3]))
    return max(height(c[2]), height(c[3]) + 1)


def show(x):
    t = x[0]
    if t in ("skip", "thread_pointer"):
        return t
    if t in ("number", "below", "above"):
        return "(%s %d)" % (t, x[1])
    if t in ("load", "binary", "store"):
        return "(%s %s %s)" % (t, x[1], " ".join(show(y) for y in x[2:]))
    return "(%s %s)" % (t, " ".join(show(y) for y in x[1:]))


# ---- the separate evaluator: memory is a dict from address to byte

COUNT = {"choose zero": 0, "choose nonzero": 0}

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
    if t == "load":
        return read(mem, value(frame, mem, w[2]), WIDTHS[w[1]])
    if t == "binary":
        a, b = value(frame, mem, w[2]), value(frame, mem, w[3])
        return {"add": a + b, "subtract": a - b, "multiply": a * b, "and": a & b, "or": a | b, "xor": a ^ b}[w[1]] & M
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


def layout(nwords):
    """file offset of the 256 bytes, for a command of that many words"""
    code = 176 + 4 * (4 + nwords + 9)
    return (code + 7) // 8 * 8


def elf(words, data):
    off = layout(len(words))
    d = DBASE + off
    start = [insn_lis(31, (d + 128) >> 16), insn_ori(31, (d + 128) & 0xFFFF),
             insn_lis(13, (d + 64) >> 16), insn_ori(13, (d + 64) & 0xFFFF)]
    finish = [insn_li(0, 4), insn_li(3, 1), insn_lis(4, d >> 16), insn_ori(4, d & 0xFFFF), insn_li(5, SIZE), SC,
              insn_li(0, 1), insn_li(3, 0), SC]
    code = b"".join(struct.pack("<I", w) for w in start + list(words) + finish)
    body = code + bytes(off - 176 - len(code)) + bytes(data)
    size = 176 + len(body)
    ident = b"\x7fELF" + bytes([2, 1, 1, 0]) + bytes(8)
    header = ident + struct.pack("<HHIQQQIHHHHHH", 2, 21, 1, BASE + 176, 64, 0, 2, 64, 56, 2, 64, 0, 0)
    text = struct.pack("<IIQQQQQQ", 1, 5, 0, BASE, BASE, size, size, 0x10000)      # PT_LOAD, R+X
    again = struct.pack("<IIQQQQQQ", 1, 6, 0, DBASE, DBASE, size, size, 0x10000)   # PT_LOAD, R+W
    return header + text + again + body


def antt_nf(workdir, antt, name):
    p = subprocess.run([antt, "nf", "--step-limit", "100000000000", os.path.join(workdir, "src", "T.antt"), name],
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


def make(a):
    rng = random.Random(a.seed)
    cmds = []
    while len(cmds) < a.count:
        c = rand_command(rng, rng.choice([0, 1, 2, 3, 4]))
        if registers(c) <= 10:
            cmds.append((c, [rng.getrandbits(8) for _ in range(SIZE)]))
    src = os.path.join(a.workdir, "src")
    os.makedirs(src, exist_ok=True)
    words_dir = os.path.join(ROOT, "words")
    mounts = json.load(open(os.path.join(words_dir, "antt-project.json")))["mounts"]
    mounts = {k: v if os.path.isabs(v) else os.path.join(words_dir, v) for k, v in mounts.items()}
    mounts["PPC64Words"] = words_dir
    json.dump({"name": "WordTest", "mounts": mounts, "native-extensions": ["nat"]},
              open(os.path.join(a.workdir, "antt-project.json"), "w"))
    open(os.path.join(src, "Lib.antt"), "w").write("pub mod T\n")
    head = ("from PPC64.Insn use Bits16, Bits32, Bits64, Bits8\n"
            "from PPC64Words.Meaning use Frame, after\nfrom PPC64Words.P64 use compile\n"
            "from PPC64Words.Words use above, add, and, below, binary, branch, choose, load, multiply, number, or, "
            "skip, store, subtract, then, thread_pointer, xor\n"
            "from Prim.Native.Nat use suc, zero, ℕ, ◌+◌, ◌-◌\nfrom native.Bool use leb, ltb\n"
            "from std.Bool use cond, ◌&&◌\nfrom std.List use List, [], ◌++◌, ◌∷◌\n\n"
            "nth : List ℕ → ℕ → ℕ\nnth [] i = 0\nnth (x ∷ xs) zero = x\nnth (x ∷ xs) (suc i) = nth xs i\n\n"
            "-- memory that holds the list from `start` on, and zero elsewhere\n"
            "memory : ℕ → List ℕ → ℕ → ℕ\n"
            "memory start xs a = cond (leb start a) (nth xs (a - start)) 0\n\n"
            "dump : (ℕ → ℕ) → ℕ → ℕ → List ℕ → List ℕ\ndump bytes zero a rest = 4294967296 ∷ rest\n"
            "dump bytes (suc n) a rest = bytes a ∷ dump bytes n (a + 1) rest\n\n")
    with open(os.path.join(src, "T.antt"), "w") as f:
        f.write(head + "pub words : List ℕ\nwords =\n")
        for c, _ in cmds:
            f.write("    compile %s ++ (4294967296 ∷ (\n" % show(c))
        f.write("    []" + "))" * len(cmds) + "\n")
    lists = split_lists(antt_nf(a.workdir, a.antt, "words"), len(cmds))
    with open(os.path.join(src, "T.antt"), "w") as f:
        f.write(head + "pub bytes : List ℕ\nbytes =\n")
        for (c, data), ws in zip(cmds, lists):
            d = DBASE + layout(len(ws))
            f.write("    dump (after (record { pointer = %d; thread = %d }) %s (memory %d (%s[]))) %d %d (\n"
                    % (d + 128, d + 64, show(c), d, "".join("%d ∷ " % b for b in data), SIZE, d))
        f.write("    []" + ")" * len(cmds) + "\n")
    after = split_lists(antt_nf(a.workdir, a.antt, "bytes"), len(cmds))
    bundle = os.path.join(a.workdir, "bundle")
    os.makedirs(bundle, exist_ok=True)
    expect, totals = [], {"stores": 0, "zero": 0, "nonzero": 0}
    for n, ((c, data), ws, want) in enumerate(zip(cmds, lists, after)):
        d = DBASE + layout(len(ws))
        mem = {d + i: b for i, b in enumerate(data)}
        stats = {"stores": 0, "zero": 0, "nonzero": 0, "end": d + SIZE}
        run((d + 128, d + 64), mem, c, stats)
        for k in totals:
            totals[k] += stats[k]
        path = os.path.join(bundle, "c%d" % n)
        open(path, "wb").write(elf(ws, data))
        os.chmod(path, 0o755)
        expect.append({"command": show(c), "words": ws, "before": data, "antt": want,
                       "python": [mem[d + i] for i in range(SIZE)]})
    json.dump(expect, open(os.path.join(a.workdir, "expect.json"), "w"))
    with open(os.path.join(bundle, "run.sh"), "w") as f:
        f.write("#!/bin/sh\n# Runs every test program; one line per run: program, exit status, the bytes written (hex).\n"
                "cd \"$(dirname \"$0\")\" || exit 1\n: > results.txt\nn=0\nwhile [ $n -lt %d ]; do\n"
                "  out=$(./c$n | od -An -v -tx1 | tr -d ' \\n'); st=$(./c$n > /dev/null; echo $?)\n"
                "  echo \"$n $st $out\" >> results.txt\n  n=$((n+1))\ndone\n"
                "uname -m >> results.txt; grep -m1 '^cpu' /proc/cpuinfo >> results.txt; grep -m1 '^revision' /proc/cpuinfo >> results.txt\n"
                % len(cmds))
    os.chmod(os.path.join(bundle, "run.sh"), 0o755)
    changed = sum(1 for x in expect if x["antt"] != x["before"])
    print("%d programs, %d to %d words; %d change memory; in all %d stores done; branch tests %d zero, %d not zero; "
          "choose tests %d zero, %d not zero" % (
        len(cmds), min(len(x["words"]) for x in expect), max(len(x["words"]) for x in expect), changed,
        totals["stores"], totals["zero"], totals["nonzero"], COUNT["choose zero"], COUNT["choose nonzero"]))


def check(a):
    expect = json.load(open(os.path.join(a.workdir, "expect.json")))
    got, tail = {}, []
    for line in open(a.results):
        f = line.split()
        if len(f) == 3 and f[0].isdigit():
            got[int(f[0])] = (int(f[1]), f[2])
        else:
            tail.append(line.strip())
    ok = bad_py = 0
    for n, x in enumerate(expect):
        if x["antt"] != x["python"]:
            bad_py += 1
        st, out = got.get(n, (None, ""))
        if st == 0 and out == bytes(x["antt"]).hex():
            ok += 1
        else:
            print("MISMATCH c%d status %s: %s" % (n, st, x["command"]))
    print("machine: " + "; ".join(tail))
    print("programs: %d; machine's bytes equal AnTT's `after` and exit status 0: %d; differ: %d"
          % (len(expect), ok, len(expect) - ok))
    print("AnTT's `after` against the separate Python evaluator: %d differ of %d" % (bad_py, len(expect)))
    sys.exit(0 if ok == len(expect) and bad_py == 0 else 1)


ap = argparse.ArgumentParser()
sub = ap.add_subparsers(dest="cmd", required=True)
m = sub.add_parser("make"); m.add_argument("workdir"); m.add_argument("--count", type=int, default=300)
m.add_argument("--seed", type=int, default=1); m.add_argument("--antt", default=os.environ.get("ANTT", "antt"))
c = sub.add_parser("check"); c.add_argument("workdir"); c.add_argument("results")
a = ap.parse_args()
make(a) if a.cmd == "make" else check(a)
