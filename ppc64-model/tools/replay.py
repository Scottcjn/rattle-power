#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""Replay a POWER9 trace corpus (hx-trace-1) through the AnTT model.

For every `test` record it writes one call of PPC64.Replay.check into a generated AnTT
module, has `antt nf` evaluate the calls in batches, and counts the verdicts per mnemonic.
The model that runs is the AnTT text under model/src: nothing is extracted or rewritten.

usage: replay.py CORPUS.jsonl[.zst] WORKDIR [--profile power9|isa_3_0] [--batch N]
                 [--jobs N] [--limit N] [--out SUMMARY] [--mutate SEED]
--mutate flips one bit of one compared field of every recorded final state (chosen by a
seeded generator) before the comparison: every record must then DISAGREE. It shows that the
comparison can fail; the exit status is 0 only if every mutant is caught.
WORKDIR gets a project `Corpus` (generated sources, raw outputs); keep it off /tmp.
"""
import argparse, json, os, re, subprocess, sys, collections, concurrent.futures

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.join(os.path.dirname(HERE), "model")


def records(path):
    if path.endswith(".zst"):
        p = subprocess.Popen(["zstd", "-dc", path], stdout=subprocess.PIPE, text=True)
        f = p.stdout
    else:
        f = open(path)
    for line in f:
        r = json.loads(line)
        if r["type"] == "test":
            yield r


def lst(xs):
    return "(" + " ∷ ".join(xs) + " ∷ [])"


def mutate(r, rng):
    """Flip one bit of the recorded final state, in a field that is compared."""
    o = json.loads(json.dumps(r["out"]))
    u = r.get("undef", {})
    while True:
        k = rng.randrange(36)
        if k < 32:
            if k in u.get("gpr", []):
                continue
            o["gpr"][k] = "0x%016x" % (int(o["gpr"][k], 16) ^ 1 << rng.randrange(64))
            break
        name, width, m = [("cr", 32, "cr_mask"), ("xer", 64, "xer_mask"), ("lr", 64, None), ("ctr", 64, None)][k - 32]
        bit = 1 << rng.randrange(width)
        if m and int(u.get(m, "0x0"), 16) & bit:
            continue
        o[name] = "0x%016x" % (int(o[name], 16) ^ bit)
        break
    r = dict(r); r["out"] = o
    return r


def call(r, profile):
    i, o = r["in"], r.get("out")
    u = r.get("undef", {})
    skip = sum(1 << n for n in u.get("gpr", []))
    crk = 0xFFFFFFFF & ~int(u.get("cr_mask", "0x0"), 16)
    xk = 0xFFFFFFFFFFFFFFFF & ~int(u.get("xer_mask", "0x0"), 16)
    return "check %s %s %s %s %s %s %s %d 0x%x 0x%x %s %s %s %s %s" % (
        profile, r["insn"], lst(i["gpr"]), i["cr"], i["xer"], i["lr"], i["ctr"],
        skip, crk, xk, lst(o["gpr"]), o["cr"], o["xer"], o["lr"], o["ctr"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("corpus"); ap.add_argument("workdir")
    ap.add_argument("--profile", default="power9")
    ap.add_argument("--batch", type=int, default=250)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--antt", default=os.environ.get("ANTT", "antt"))
    ap.add_argument("--out")
    ap.add_argument("--mutate", type=int)
    ap.add_argument("--model", default=MODEL, help="the model project (default: ../model)")
    a = ap.parse_args()
    src = os.path.join(a.workdir, "src")
    os.makedirs(src, exist_ok=True)
    model = os.path.abspath(a.model)
    mounts = json.load(open(os.path.join(model, "antt-project.json")))["mounts"]
    mounts["PPC64"] = model
    json.dump({"name": "Corpus", "mounts": mounts, "native-extensions": ["nat"]},
              open(os.path.join(a.workdir, "antt-project.json"), "w"))
    import random
    rng = random.Random(a.mutate)
    recs, other = [], collections.Counter()
    for r in records(a.corpus):
        if r["outcome"] != "ok":
            other[r["outcome"]] += 1
            continue
        if a.mutate is not None:
            r = mutate(r, rng)
        recs.append(r)
        if a.limit and len(recs) >= a.limit:
            break
    nb = (len(recs) + a.batch - 1) // a.batch
    with open(os.path.join(src, "Lib.antt"), "w") as f:
        for b in range(nb):
            f.write("pub mod B%d\n" % b)
    for b in range(nb):
        with open(os.path.join(src, "B%d.antt" % b), "w") as f:
            f.write("from PPC64.Replay use check, %s\nfrom Prim.Native.Nat use ℕ\n"
                    "from std.List use List, [], ◌∷◌\n\npub verdicts : List ℕ\nverdicts =\n" % a.profile)
            for r in recs[b * a.batch:(b + 1) * a.batch]:
                f.write("    (%s) ∷\n" % call(r, a.profile))
            f.write("    []\n")

    def run(b):
        p = subprocess.run([a.antt, "nf", "-j", "1", "--step-limit", "100000000000",
                            os.path.join(src, "B%d.antt" % b), "verdicts"],
                           capture_output=True, text=True, cwd=a.workdir)
        open(os.path.join(a.workdir, "B%d.out" % b), "w").write(p.stdout + "\n--stderr--\n" + p.stderr)
        if p.returncode != 0:
            return b, None, p.stderr[-2000:]
        nums = [int(x) for x in re.findall(r"\d+", p.stdout)]
        return b, nums, ""

    verd = {}
    with concurrent.futures.ThreadPoolExecutor(a.jobs) as ex:
        for b, nums, err in ex.map(run, range(nb)):
            want = len(recs[b * a.batch:(b + 1) * a.batch])
            if nums is None or len(nums) != want:
                sys.exit("batch %d: antt gave no usable answer (%s): %s" % (b, nums and len(nums), err))
            verd[b] = nums
    tab = collections.defaultdict(collections.Counter)
    bad = []
    for n, r in enumerate(recs):
        v = verd[n // a.batch][n % a.batch]
        t = tab[r["mnem"]]
        t["records"] += 1
        t["agree" if v == 0 else "disagree"] += 1
        if "undef" in r:
            t["undef"] += 1
        if v:
            bad.append((r["id"], r["mnem"], r["insn"], v))
    lines = ["model: %s" % model, "corpus: %s%s" % (a.corpus, "" if a.mutate is None else
             "  MUTATED (seed %d): one bit of every final state flipped, every record must disagree" % a.mutate), "profile: %s; records with outcome ok: %d; other outcomes: %s"
             % (a.profile, len(recs), dict(other)),
             "%-10s %8s %8s %9s %13s" % ("mnemonic", "records", "agree", "disagree", "undef-tagged")]
    tot = collections.Counter()
    for m in sorted(tab):
        t = tab[m]; tot.update(t)
        lines.append("%-10s %8d %8d %9d %13d" % (m, t["records"], t["agree"], t["disagree"], t["undef"]))
    lines.append("%-10s %8d %8d %9d %13d" % ("TOTAL", tot["records"], tot["agree"], tot["disagree"], tot["undef"]))
    lines.append("verdict codes of disagreements: sum of 1 gpr, 2 CR, 4 XER, 8 LR, 16 CTR, 32 cia; 64 sc; 128 not decoded")
    if a.mutate is None:
        for b in bad[:200]:
            lines.append("  id %d %s %s verdict %d" % b)
    else:
        lines.append("mutants caught: %d of %d" % (len(bad), len(recs)))
    text = "\n".join(lines) + "\n"
    if a.out:
        open(a.out, "w").write(text)
    print(text)
    if a.mutate is not None:
        sys.exit(0 if len(bad) == len(recs) else 1)
    sys.exit(1 if bad else 0)


main()
