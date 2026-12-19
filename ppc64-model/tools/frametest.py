#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""Programs for the real machine that make one call under the convention of
rattle64/src/Frames.antt, and what the theorem `call_returns` says they leave.

usage: frametest.py make WORKDIR [--antt ANTT] [--only-cases N,N,...]
       frametest.py check WORKDIR RESULTS

`make` writes WORKDIR/bundle: one static ppc64le ELF for each case and run.sh, which runs
them one after another and prints, for each, its exit status and its 256 output bytes
($RUN, if set, is put before each program: an emulator for a smoke test).

From AnTT (`antt nf`): the instruction words `calling depth` and `callee size image over
index d rdepth` of Frames.antt through `encode`; the 96 bytes below the caller's register 25
as `call_mem` gives them over memory that is zero; the result word, `load 8 (r - 16 - rdepth)`
of that memory. In the case named "overflow" the stack limit leaves no room: expected then is
what `opening_overflows` and `entering_runs` say, the pushed return address and nothing else.

Written here by hand and not proved: the ELF, the words that set registers 25, 31, 29, 3 and
4 to 9 before the call, the five after it that store registers 3, 25, 31 and LR at the start
of the data, a branch over the callee, and two words that stand where the overflow routine
would be (they store a mark). The program then writes its 256 data bytes and exits with 0.
Register 30 (kept by the callee, by the theorem) holds the data's address throughout.
"""
import argparse, json, os, re, struct, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rattletest as R

D = R.D
RTOP = D + 200           # the caller's register 25: the 96 bytes below it are D+104 .. D+200
FP = D + 256             # the caller's register 31
DEPTH = 16
SIZE = 64
IMAGE = R.BASE
MARK = 1 << 32
ARGS = [0x01234567, 0x0BADF00D, 0x00C0FFEE, 0x7EADBEEF, 0x13572468, 0x2468ACE1]
# name, index, d, rdepth, stack limit
CASES = [("arg%d" % i, i, 72, 72, D) for i in range(6)] + [
    ("home80", 2, 80, 80, D), ("other", 4, 80, 72, D), ("overflow", 1, 72, 72, RTOP)]

HEAD = ("from PPC64.Memory use load, stored\nfrom PPC64Compiler.Encode use encode\n"
        "from PPC64Rattle.Frames use call_mem, callee, calling\n"
        "from Prim.Native.Nat use suc, zero, ℕ, ◌+◌, ◌-◌\n"
        "from std.List use List, [], map, ◌++◌, ◌∷◌\n\n"
        "none : ℕ → ℕ\nnone a = 0\n\n"
        "dump : (ℕ → ℕ) → ℕ → ℕ → List ℕ → List ℕ\ndump bytes zero a rest = %d ∷ rest\n"
        "dump bytes (suc n) a rest = bytes a ∷ dump bytes n (a + 1) rest\n\n" % MARK)


def std(rs, d, ra): return (62 << 26) | (rs << 21) | (ra << 16) | (d & 0xFFFC)
def const(r, v):
    assert 0 <= v < 1 << 31
    return [R.insn_lis(r, v >> 16), R.insn_ori(r, v & 0xFFFF)]
def branch(words): return (18 << 26) | ((4 * words) & 0x3FFFFFC)


def lists(out):
    got, cur = [], []
    for n in (int(n) for n in re.findall(r"\d+", out)):
        if n == MARK:
            got.append(cur); cur = []
        else:
            cur.append(n)
    return got


def make(a):
    src = os.path.join(a.workdir, "src")
    os.makedirs(src, exist_ok=True)
    home = os.path.join(R.ROOT, "rattle64")
    mounts = json.load(open(os.path.join(home, "antt-project.json")))["mounts"]
    mounts = {k: v if os.path.isabs(v) else os.path.join(home, v) for k, v in mounts.items()}
    mounts["PPC64Rattle"] = home
    json.dump({"name": "FrameTest", "mounts": mounts, "native-extensions": ["nat", "char", "string"]},
              open(os.path.join(a.workdir, "antt-project.json"), "w"))
    open(os.path.join(src, "Lib.antt"), "w").write("pub mod T\n")
    bundle = os.path.join(a.workdir, "bundle")
    os.makedirs(bundle, exist_ok=True)
    expect, run = {}, ["#!/bin/sh", "cd \"$(dirname \"$0\")\""]
    only = set(a.only_cases.split(",")) if a.only_cases else None
    for name, index, d, rdepth, limit in CASES:
        if only and name not in only:
            continue
        setup = (const(25, RTOP) + const(31, FP) + const(29, limit)
                 + [w for i in range(6) for w in const(4 + i, ARGS[i])])
        n_call, n_post, n_callee = 3, 6, 31
        # words before the callee: 6 of R.elf, the set-up, 2 for register 3, the call, 6 after it
        first = 6 + len(setup) + 2
        entry = R.BASE + 176 + 4 * (first + n_call + n_post)
        ret = R.BASE + 176 + 4 * (first + n_call)
        over = n_callee - 5
        mem = ("(call_mem %d %d %d %d %d %s %d %d none)"
               % (RTOP, ret, FP, IMAGE, FP - DEPTH, " ".join(str(x) for x in ARGS), index, d))
        term = ("map encode (calling %d) ++ (%d ∷ (map encode (callee %d %d %d %d %d %d) ++ (%d ∷ "
                "dump %s 96 %d (load 8 %d %s ∷ %d ∷ dump (stored 8 %d %d none) 96 %d []))))"
                % (DEPTH, MARK, SIZE, IMAGE, over, index, d, rdepth, MARK, mem, RTOP - 96,
                   RTOP - 16 - rdepth, mem, MARK, RTOP - 8, ret, RTOP - 96))
        open(os.path.join(src, "T.antt"), "w").write(HEAD + "pub out : List ℕ\nout = %s\n" % term)
        got = lists(R.antt_nf(a.workdir, a.antt, "out"))
        if len(got) != 5 or len(got[0]) != n_call or len(got[1]) != n_callee or len(got[2]) != 96:
            sys.exit("%s: AnTT printed lists of lengths %s" % (name, [len(g) for g in got]))
        calling, callee, region, result, pushed = got[0], got[1], got[2], got[3][0], got[4]
        post = [std(3, 0, 30), std(25, 8, 30), std(31, 16, 30), 0x7C0802A6, std(0, 24, 30),
                branch(n_callee + 3)]
        mark = [R.insn_li(0, 0x4F56), std(0, 32, 30)]
        words = setup + const(3, entry) + calling + post + callee + mark
        path = os.path.join(bundle, name + ".elf")
        open(path, "wb").write(R.elf(words, [0] * R.SIZE, True))
        os.chmod(path, 0o755)
        data = [0] * 256
        if name == "overflow":
            data[104:200] = pushed
            data[32:40] = list(struct.pack("<Q", 0x4F56))
        else:
            data[0:8] = list(struct.pack("<Q", result))
            data[8:16] = list(struct.pack("<Q", RTOP))
            data[16:24] = list(struct.pack("<Q", FP))
            data[24:32] = list(struct.pack("<Q", ret))
            data[104:200] = region
        expect[name] = {"bytes": bytes(data).hex(), "result": result, "argument": ARGS[index],
                        "index": index, "d": d, "rdepth": rdepth,
                        "callee": ["%08x" % w for w in callee], "calling": ["%08x" % w for w in calling]}
        run.append("$RUN ./%s.elf > out.bin ; st=$? ; printf '%s ' ; od -An -v -tx1 out.bin | tr -d ' \\n' ; "
                   "echo \" status $st\" ; rm -f out.bin" % (name, name))
    open(os.path.join(bundle, "run.sh"), "w").write("\n".join(run) + "\n")
    json.dump(expect, open(os.path.join(a.workdir, "expect.json"), "w"), indent=1)
    for name, e in expect.items():
        print("%s: index %d, home %d, result home %d; AnTT's result word %#x (argument %#x)"
              % (name, e["index"], e["d"], e["rdepth"], e["result"], e["argument"]))


def check(a):
    expect = json.load(open(os.path.join(a.workdir, "expect.json")))
    seen, bad = {}, 0
    for line in open(a.results):
        parts = line.split()
        if len(parts) >= 1 and parts[0] in expect:
            seen[parts[0]] = line
    for name, e in expect.items():
        line = seen.get(name)
        if line is None:
            print("MISMATCH %s: no output" % name); bad += 1; continue
        m = re.match(r"\S+ ([0-9a-f]*) status (\d+)", line)
        if not m or m.group(1) != e["bytes"] or m.group(2) != "0":
            got = m.group(1) if m else ""
            where = [i for i in range(min(len(got), len(e["bytes"])) // 2) if got[2 * i:2 * i + 2] != e["bytes"][2 * i:2 * i + 2]]
            print("MISMATCH %s: %s; bytes that differ: %s" % (name, line.strip()[-40:] if not m else "status " + m.group(2), where[:12] if got else "no bytes"))
            bad += 1
        else:
            print("same %s: 256 bytes as AnTT says, exit status 0" % name)
    print("%d of %d programs as expected" % (len(expect) - bad, len(expect)))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make"); m.add_argument("workdir"); m.add_argument("--antt", default=os.environ.get("ANTT", "antt"))
    m.add_argument("--only-cases", default="")
    c = sub.add_parser("check"); c.add_argument("workdir"); c.add_argument("results")
    a = ap.parse_args()
    make(a) if a.cmd == "make" else check(a)
