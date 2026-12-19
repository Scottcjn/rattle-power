#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""Runs on the aarch64 machine: the programs of gen_start.py. A program passes if it writes nothing and ends
as the manifest says: an exit status, or (negative) the signal that kills it; 10 seconds at most.
usage: vm_run_start.py ELFDIR"""
import os, subprocess, sys
d = sys.argv[1]
what = dict(l.rstrip("\n").split("\t") for l in open(os.path.join(d, "mutants.tsv")))
ran = {k: 0 for k in what}; fail = {k: 0 for k in what}; seen = {k: {} for k in what}
base = next(iter(what))
for line in open(os.path.join(d, "manifest.tsv")):
    name, want, kind = line.split()
    m = name.split("_")[0]
    try:
        p = subprocess.run([os.path.join(d, name)], input=b"", capture_output=True, timeout=10)
        got = p.returncode; good = got == int(want) and p.stdout == b""
    except subprocess.TimeoutExpired:
        got = "timeout"; good = False
    ran[m] += 1; fail[m] += not good
    key = f"{kind}:{'ok' if good else got}"; seen[m][key] = seen[m].get(key, 0) + 1
bad = 0
for m in what:
    ok = (fail[m] == 0) if m == base else (fail[m] > 0)
    bad += not ok
    print(f"{m}  programs {ran[m]}  failures {fail[m]}  {'as it must be' if ok else 'NOT AS IT MUST BE'}  ({what[m]})  {sorted(seen[m].items())}")
print(f"mutants caught: {sum(1 for m in what if m != base and fail[m] > 0)} of {len(what) - 1}; unchanged failures: {fail[base]}; machine: {os.uname().machine}")
sys.exit(1 if bad else 0)
