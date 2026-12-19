#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""Test the compiler's words on a real machine.

  hwtest.py make WORKDIR [--count N] [--seed S]
      Draws N random expressions. Has AnTT evaluate `compile e` (the proved function itself)
      and `eval e x` for each chosen input, wraps the words with mkelf.py, and writes
      WORKDIR/bundle (programs e<k>, inputs, run.sh) plus WORKDIR/expect.json.
  hwtest.py check WORKDIR RESULTS
      Compares what run.sh wrote on the machine (RESULTS, the file `results.txt`) with AnTT's
      `eval` and with a separate evaluator written in Python below.

run.sh runs each program four times: three with 8 bytes on standard input, once with empty
input and k extra arguments (the input is then argc = k + 1). It records the 8 bytes written
and the exit status.
"""
import argparse, json, os, random, re, stat, struct, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mkelf

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
M = (1 << 64) - 1
OPS = ["Plus", "Minus", "Times", "BitAnd", "BitOr", "BitXor"]
EDGE = [0, 1, 2, 0xFF, 0x7FFF, 0x8000, 0xFFFF, 0x10000, 0x7FFFFFFF, 0x80000000, 0xFFFFFFFF, 1 << 32,
        0x7FFFFFFFFFFFFFFF, 1 << 63, M, M - 1, 0x8000800080008000, 0x0000FFFF0000FFFF, 0xFFFF0000FFFF0000]


def rand_const(rng):
    k = rng.random()
    if k < 0.4:
        return rng.choice(EDGE)
    if k < 0.6:
        return rng.getrandbits(rng.choice([8, 16, 32, 48]))
    return rng.getrandbits(64)


def rand_expr(rng, nodes, right):
    """A random tree; `right` leans it to the right, which is what costs registers."""
    if nodes <= 1:
        return ("Var",) if rng.random() < 0.5 else ("Const", rand_const(rng))
    left = 1 if rng.random() < right else rng.randrange(1, nodes - 1) if nodes > 2 else 1
    return ("Bin", rng.choice(OPS), rand_expr(rng, left, right), rand_expr(rng, nodes - 1 - left, right))


def height(e):
    return 1 if e[0] != "Bin" else max(height(e[2]), height(e[3]) + 1)


def show(e):
    if e[0] == "Var":
        return "Var"
    if e[0] == "Const":
        return "(Const 0x%x)" % e[1]
    return "(Bin %s %s %s)" % (e[1], show(e[2]), show(e[3]))


def evaluate(e, x):
    """The separate evaluator: Python integers, masked to 64 bits."""
    if e[0] == "Var":
        return x
    if e[0] == "Const":
        return e[1] & M
    a, b = evaluate(e[2], x), evaluate(e[3], x)
    return {"Plus": a + b, "Minus": a - b, "Times": a * b, "BitAnd": a & b, "BitOr": a | b, "BitXor": a ^ b}[e[1]] & M


def antt_nf(workdir, antt, name):
    p = subprocess.run([antt, "nf", "--step-limit", "100000000000", os.path.join(workdir, "src", "T.antt"), name],
                       capture_output=True, text=True, cwd=workdir)
    if p.returncode != 0:
        sys.exit("antt nf %s failed: %s" % (name, p.stderr[-3000:]))
    return p.stdout


def make(a):
    rng = random.Random(a.seed)
    exprs = []
    while len(exprs) < a.count:
        e = rand_expr(rng, rng.choice([1, 2, 3, 5, 8, 13, 21, 34, 55]), rng.choice([0.0, 0.2, 0.6, 0.95]))
        if height(e) <= 28:
            exprs.append(e)
    inputs = []
    for e in exprs:
        xs = [rng.getrandbits(64), rng.choice(EDGE), rng.getrandbits(rng.choice([8, 16, 32, 64]))]
        inputs.append((xs, rng.randrange(0, 5)))
    src = os.path.join(a.workdir, "src")
    os.makedirs(src, exist_ok=True)
    mounts = json.load(open(os.path.join(ROOT, "compiler", "antt-project.json")))["mounts"]
    mounts = {k: v if os.path.isabs(v) else os.path.join(ROOT, "compiler", v) for k, v in mounts.items()}
    mounts["PPC64Compiler"] = os.path.join(ROOT, "compiler")
    json.dump({"name": "HwTest", "mounts": mounts, "native-extensions": ["nat"]},
              open(os.path.join(a.workdir, "antt-project.json"), "w"))
    open(os.path.join(src, "Lib.antt"), "w").write("pub mod T\n")
    with open(os.path.join(src, "T.antt"), "w") as f:
        f.write("from PPC64Compiler.Compile use compile\n"
                "from PPC64Compiler.Expr use Bin, BitAnd, BitOr, BitXor, Const, Expr, Minus, Plus, Times, Var, eval\n"
                "from Prim.Native.Nat use ℕ\nfrom std.List use List, [], ◌++◌, ◌∷◌\n\n")
        # one flat list: each expression's words, then 2 ^ 32 (no word) as the end mark
        f.write("pub words : List ℕ\nwords =\n")
        for e in exprs:
            f.write("    compile %s ++ (4294967296 ∷ (\n" % show(e))
        f.write("    []" + "))" * len(exprs) + "\n\npub values : List ℕ\nvalues =\n")
        for e, (xs, k) in zip(exprs, inputs):
            for x in xs + [k + 1]:
                f.write("    eval %s 0x%x ∷\n" % (show(e), x))
        f.write("    []\n")
    out = antt_nf(a.workdir, a.antt, "words")
    lists, cur = [], []
    for n in (int(n) for n in re.findall(r"\d+", out)):
        if n == 1 << 32:
            lists.append(cur); cur = []
        else:
            cur.append(n)
    if len(lists) != len(exprs):
        sys.exit("expected %d word lists, antt printed %d" % (len(exprs), len(lists)))
    values = [int(n) for n in re.findall(r"\d+", antt_nf(a.workdir, a.antt, "values"))]
    if len(values) != 4 * len(exprs):
        sys.exit("expected %d values, antt printed %d" % (4 * len(exprs), len(values)))
    bundle = os.path.join(a.workdir, "bundle")
    os.makedirs(os.path.join(bundle, "in"), exist_ok=True)
    expect = []
    for n, (e, ws, (xs, k)) in enumerate(zip(exprs, lists, inputs)):
        path = os.path.join(bundle, "e%d" % n)
        open(path, "wb").write(mkelf.elf(ws))
        os.chmod(path, 0o755)
        for j, x in enumerate(xs):
            open(os.path.join(bundle, "in", "%d.%d" % (n, j)), "wb").write(struct.pack("<Q", x))
        cases = xs + [k + 1]
        expect.append({"expr": show(e), "height": height(e), "words": ws, "inputs": cases, "extra_args": k,
                       "antt": values[4 * n:4 * n + 4], "python": [evaluate(e, x) for x in cases]})
    json.dump(expect, open(os.path.join(a.workdir, "expect.json"), "w"))
    with open(os.path.join(bundle, "run.sh"), "w") as f:
        f.write("#!/bin/sh\n# Runs every test program; one line per run: program, case, exit status, the 8 bytes written (hex).\n"
                "cd \"$(dirname \"$0\")\" || exit 1\n: > results.txt\nn=0\nwhile [ $n -lt %d ]; do\n"
                "  for j in 0 1 2; do\n"
                "    out=$(./e$n < in/$n.$j | od -An -tx1 | tr -d ' \\n'); st=$(./e$n < in/$n.$j > /dev/null; echo $?)\n"
                "    echo \"$n $j $st $out\" >> results.txt\n  done\n"
                "  k=$(cat in/$n.args)\n  set --\n  i=0; while [ $i -lt $k ]; do set -- \"$@\" a; i=$((i+1)); done\n"
                "  out=$(./e$n \"$@\" < /dev/null | od -An -tx1 | tr -d ' \\n'); st=$(./e$n \"$@\" < /dev/null > /dev/null; echo $?)\n"
                "  echo \"$n 3 $st $out\" >> results.txt\n  n=$((n+1))\ndone\n"
                "uname -m >> results.txt; grep -m1 '^cpu' /proc/cpuinfo >> results.txt; grep -m1 '^revision' /proc/cpuinfo >> results.txt\n"
                % len(exprs))
    os.chmod(os.path.join(bundle, "run.sh"), 0o755)
    for n, (xs, k) in enumerate(inputs):
        open(os.path.join(bundle, "in", "%d.args" % n), "w").write("%d\n" % k)
    print("%d programs, heights %d to %d, %d to %d words" % (
        len(exprs), min(x["height"] for x in expect), max(x["height"] for x in expect),
        min(len(x["words"]) for x in expect), max(len(x["words"]) for x in expect)))


def check(a):
    expect = json.load(open(os.path.join(a.workdir, "expect.json")))
    got, tail = {}, []
    for line in open(a.results):
        f = line.split()
        if len(f) == 4 and f[0].isdigit():
            got[(int(f[0]), int(f[1]))] = (int(f[2]), f[3])
        else:
            tail.append(line.strip())
    runs = ok = bad_py = 0
    for n, x in enumerate(expect):
        for j in range(4):
            runs += 1
            if x["antt"][j] != x["python"][j]:
                bad_py += 1
            want = x["antt"][j]
            st, out = got.get((n, j), (None, ""))
            if st == want % 256 and out == struct.pack("<Q", want).hex():
                ok += 1
            else:
                print("MISMATCH e%d case %d input %#x: want %#018x status %d, machine wrote %s status %s"
                      % (n, j, x["inputs"][j], want, want % 256, out, st))
    print("machine: " + "; ".join(tail))
    print("runs: %d; machine output and exit status equal AnTT's eval: %d; differ: %d" % (runs, ok, runs - ok))
    print("AnTT eval against the separate Python evaluator: %d differ of %d" % (bad_py, runs))
    sys.exit(0 if ok == runs and bad_py == 0 else 1)


ap = argparse.ArgumentParser()
sub = ap.add_subparsers(dest="cmd", required=True)
m = sub.add_parser("make"); m.add_argument("workdir"); m.add_argument("--count", type=int, default=400)
m.add_argument("--seed", type=int, default=1); m.add_argument("--antt", default=os.environ.get("ANTT", "antt"))
c = sub.add_parser("check"); c.add_argument("workdir"); c.add_argument("results")
a = ap.parse_args()
make(a) if a.cmd == "make" else check(a)
