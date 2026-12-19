#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""Runs on the aarch64 machine: executes each program of manifest.tsv natively and compares its whole output.
usage: vm_run_prog.py ELFDIR"""
import os, subprocess, sys
d = sys.argv[1]
ok = bad = segv = bus = 0
for line in open(os.path.join(d, "manifest.tsv")):
    name, want = line.split()
    p = subprocess.run([os.path.join(d, name)], input=b"", capture_output=True)
    if want == "SEGV":
        good = p.returncode == -11 and p.stdout == b""
        segv += good
    elif want == "BUS":
        good = p.returncode == -7 and p.stdout == b""
        bus += good
    else:
        good = p.stdout.hex() == want and p.returncode == 0
    if good:
        ok += 1
    else:
        bad += 1
        print(f"FAIL {name} status={p.returncode} got={p.stdout.hex()[:80]}... want={want[:80]}...")
print(f"programs: {ok + bad}  pass: {ok} (of these, died of SIGSEGV as the model's fault says: {segv}; of SIGBUS as the model's misaligned stack pointer says: {bus})  fail: {bad}  machine: {os.uname().machine} {os.uname().release}")
sys.exit(1 if bad else 0)
