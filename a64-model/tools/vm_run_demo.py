#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""Runs on the aarch64 machine: executes each program of manifest.tsv natively and compares its exit status.
usage: vm_run_demo.py ELFDIR"""
import os, subprocess, sys
d = sys.argv[1]
bad = 0
for line in open(os.path.join(d, "manifest.tsv")):
    name, want = line.split()
    p = subprocess.run([os.path.join(d, name)], input=b"", capture_output=True)
    good = p.returncode == int(want) and p.stdout == b"" and p.stderr == b""
    bad += not good
    print(f"{name}: exit status {p.returncode}, expected {want}: {'PASS' if good else 'FAIL'}  machine: {os.uname().machine} {os.uname().release}")
sys.exit(1 if bad else 0)
