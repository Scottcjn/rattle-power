#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""Replay hx-trace-1 aarch64 records through the AnTT model (antt nf on closed terms).

usage: replay.py CORPUS.jsonl WORKDIR [--batch N] [--jobs J] [--limit K] [--mutate]
--mutate is the negative control: one bit of each recorded result (a register, SP or a flag, chosen by a
fixed-seed generator) is flipped before the comparison, so every record inside the subset must disagree.
Writes WORKDIR/src/B<i>.antt (generated), runs `antt nf` on each, and prints a table per mnemonic.
Verdict codes come from A64.Replay.verdict: 0 agree, 1 disagree, 2 not in the model's subset, 3 trap,
4 fault (a load or store the model refuses), 5 a load or store through a misaligned stack pointer.
Records with a `pcrel` or `undef` member are compared like any other (none is in the subset today;
the script counts them so that this stays visible).
"""
import json, os, re, subprocess, sys, collections
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
MODEL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = "/path/to/build/rattle/src/antt/lib"

def nums(st):
    return [int(x, 16) for x in st["gpr"]] + [int(st["nzcv"], 16)]

def lit(l):
    return "[ " + ", ".join(str(x) for x in l) + " ]"

def main():
    a = sys.argv[1:]
    corpus, work = a[0], a[1]
    batch = int(a[a.index("--batch") + 1]) if "--batch" in a else 200
    jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 4
    limit = int(a[a.index("--limit") + 1]) if "--limit" in a else None
    recs = []
    for line in open(corpus):
        r = json.loads(line)
        if r["type"] == "test":
            recs.append(r)
    if limit:
        recs = recs[:limit]
    if "--mutate" in a:
        import random
        rnd = random.Random(12345)
        for r in recs:
            k = rnd.randrange(33)
            if k == 32:
                r["out"]["nzcv"] = "0x%016x" % (int(r["out"]["nzcv"], 16) ^ (1 << rnd.randrange(28, 32)))
            else:
                r["out"]["gpr"][k] = "0x%016x" % (int(r["out"]["gpr"][k], 16) ^ (1 << rnd.randrange(64)))
    src = os.path.join(work, "src")
    os.makedirs(src, exist_ok=True)
    import project; project.write(os.path.join(work, "antt-project.json"), "R")
    nb = (len(recs) + batch - 1) // batch
    open(os.path.join(src, "Lib.antt"), "w").write("".join(f"pub mod B{i}\n" for i in range(nb)))
    for i in range(nb):
        rows = []
        for r in recs[i * batch:(i + 1) * batch]:
            if r["outcome"] != "ok":
                raise SystemExit(f"record {r['id']}: outcome {r['outcome']} not handled")
            rows.append(f"    ( {int(r['insn'], 16)}\n    , {lit(nums(r['in']))}\n    , {lit(nums(r['out']))}\n    )")
        body = ("from A64.Replay use verdicts\nfrom Prim.Native.Nat use ℕ\nfrom std.List use List, [], ◌∷◌\n\n"
                "pub out : List ℕ\nout =\n  verdicts\n    [" + "\n    ,".join(x[4:] if k == 0 else x[4:] for k, x in enumerate(rows)) + "\n    ]\n")
        open(os.path.join(src, f"B{i}.antt"), "w").write(body)

    def run(i):
        p = subprocess.run(["antt", "nf", "--whole", "--step-limit", "2000000000", os.path.join(src, f"B{i}.antt"), "out"],
                           capture_output=True, text=True, cwd=work)
        if p.returncode != 0:
            return i, None, p.stdout[-2000:] + p.stderr[-2000:]
        v = [int(x) for x in re.findall(r"\b\d+\b", p.stdout.replace("std.List", ""))]
        return i, v, p.stdout[-300:]

    verd = {}
    with ThreadPoolExecutor(jobs) as ex:
        for i, v, txt in ex.map(run, range(nb)):
            n = len(recs[i * batch:(i + 1) * batch])
            if v is None or len(v) != n:
                raise SystemExit(f"batch {i}: antt nf failed or gave {None if v is None else len(v)} of {n} verdicts:\n{txt}")
            verd[i] = v
    tab = collections.defaultdict(lambda: [0, 0, 0, 0, 0, 0])
    flagged = 0
    bad = []
    for i in range(nb):
        for r, v in zip(recs[i * batch:(i + 1) * batch], verd[i]):
            tab[r["mnem"]][v] += 1
            if ("pcrel" in r or "undef" in r) and v != 2:
                flagged += 1
            if v == 1:
                bad.append(r["id"])
    print(f"corpus: {corpus}\nrecords: {len(recs)}  batches: {nb} x {batch}")
    print(f"{'mnemonic':<14}{'records':>8}{'agree':>8}{'disagree':>9}{'not-in-subset':>14}{'trap':>6}{'fault':>6}{'misal':>6}")
    tot = [0, 0, 0, 0, 0, 0]
    for m in sorted(tab):
        t = tab[m]
        tot = [x + y for x, y in zip(tot, t)]
        print(f"{m:<14}{sum(t):>8}{t[0]:>8}{t[1]:>9}{t[2]:>14}{t[3]:>6}{t[4]:>6}{t[5]:>6}")
    print(f"{'TOTAL':<14}{sum(tot):>8}{tot[0]:>8}{tot[1]:>9}{tot[2]:>14}{tot[3]:>6}{tot[4]:>6}{tot[5]:>6}")
    print(f"pcrel/undef-tagged records inside the subset: {flagged} (a pcrel result is recorded relative to the instruction; the replay state has pc = 0, so the model result is compared with it directly)")
    print("disagreeing ids:", bad[:50])
    sys.exit(1 if tot[1] or tot[3] or tot[4] or tot[5] else 0)

main()
