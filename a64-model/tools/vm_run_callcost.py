#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""Runs on the aarch64 machine: each of the loops five times, one at a time; prints the best time and the
nanoseconds per call (2^27 calls)."""
import os, subprocess, sys, time
d = sys.argv[1]; N = 1 << 27
for name in ["a0", "a1", "b", "c", "a2", "d", "e"]:
    best = None
    for _ in range(5):
        t = time.perf_counter(); p = subprocess.run([os.path.join(d, name)]); dt = time.perf_counter() - t
        assert p.returncode == 0, (name, p.returncode)
        best = dt if best is None else min(best, dt)
    print(f"{name}  best of 5: {best:.3f} s  {best / N * 1e9:.2f} ns per call")
print("machine:", os.uname().machine, os.uname().release)
