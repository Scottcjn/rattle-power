#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""Runs on the aarch64 machine: the programs of gen_example.py. A program passes if it writes nothing and ends as the
manifest says. w00 must pass everywhere, each m.. must fail somewhere; n.. are for information.
usage: vm_run_example.py ELFDIR"""
import os, subprocess, sys
d = sys.argv[1]
what = dict(l.rstrip("\n").split("\t") for l in open(os.path.join(d, "mutants.tsv")))
ran = {k: 0 for k in what}; fail = {k: 0 for k in what}; seen = {k: {} for k in what}
for line in open(os.path.join(d, "manifest.tsv")):
    name, want, kind = line.split(); m = name.split("_")[0]
    try:
        p = subprocess.run([os.path.join(d, name)], input=b"", capture_output=True, timeout=10)
        got = p.returncode; good = got == int(want) and p.stdout == b"" and p.stderr == b""
    except subprocess.TimeoutExpired:
        got = "timeout"; good = False
    ran[m] += 1; fail[m] += not good
    key = f"{kind}:{'ok' if good else got}"; seen[m][key] = seen[m].get(key, 0) + 1
bad = 0
for m in what:
    if m[0] == "n": continue
    ok = (fail[m] == 0) if m == "w00" else (fail[m] > 0); bad += not ok
    print(f"{m}  programs {ran[m]}  failures {fail[m]}  {'as it must be' if ok else 'NOT AS IT MUST BE'}  ({what[m]})  {sorted(seen[m].items())}")
ns = [m for m in what if m[0] == "n"]
print(f"each word as NOP: {sum(fail[m] > 0 for m in ns)} of {len(ns)} noticed; not noticed:")
for m in ns:
    if not fail[m]: print("   ", what[m])
print(f"mutants caught: {sum(fail[m] > 0 for m in what if m[0] == 'm')} of {sum(m[0] == 'm' for m in what)}; unchanged: {ran['w00']} programs, {fail['w00']} failures; machine: {os.uname().machine}")
sys.exit(1 if bad else 0)
