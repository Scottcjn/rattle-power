#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""Runs on the aarch64 machine: each probe of probes.tsv, and how it ended against what was expected."""
import os, subprocess, sys
d = sys.argv[1]; bad = 0
for line in open(os.path.join(d, "probes.tsv")):
    name, want, what = line.rstrip("\n").split("\t")
    p = subprocess.run([os.path.join(d, name)], capture_output=True)
    same = p.returncode == int(want); bad += not same
    print(f"{name}  ended {p.returncode:4d}  expected {int(want):4d}  {'as expected' if same else 'NOT AS EXPECTED'}  {what}")
print(f"probes not as expected: {bad}; machine: {os.uname().machine} {os.uname().release}")
