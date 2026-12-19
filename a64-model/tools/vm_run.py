#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""Runs on the aarch64 machine: executes each test of manifest.tsv natively and compares.
usage: vm_run.py ELFDIR   (prints one summary line and any failures; exit 0 only if all pass)"""
import os, subprocess, sys
d = sys.argv[1]
ok = bad = 0
for line in open(os.path.join(d, "manifest.tsv")):
    name, kind, x, want = line.split()
    x, want = int(x, 16), int(want, 16)
    path = os.path.join(d, name)
    if kind == "stdin":
        p = subprocess.run([path], input=x.to_bytes(8, "little"), capture_output=True)
    else:
        p = subprocess.run([path] + ["a"] * (x - 1), input=b"", capture_output=True)
    got = int.from_bytes(p.stdout, "little") if len(p.stdout) == 8 else None
    if got == want and p.returncode == (want & 0xff):
        ok += 1
    else:
        bad += 1
        print(f"FAIL {name} {kind} x={x:#x} want={want:#x} got={got if got is None else hex(got)} status={p.returncode}")
print(f"tests: {ok + bad}  pass: {ok}  fail: {bad}  machine: {os.uname().machine} {os.uname().release}")
sys.exit(1 if bad else 0)
