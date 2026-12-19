#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
"""four-targets.py NAME=LOG... : one table of what run-set.sh printed for each target.

A cell says `ok` if the status and the standard output are the expected ones in every run. `stderr` says
whether the targets wrote the same standard error too, which no reference here has for every program."""
import sys

logs, notes, names = {}, {}, []
for word in sys.argv[1:]:
    target, path = word.split("=", 1)
    logs[target], notes[target] = {}, []
    for line in open(path, encoding="utf-8"):
        if line.startswith("#"): notes[target].append(line[2:].strip()); continue
        name, *cells = line.split()
        logs[target][name] = cells
        if name not in names: names.append(name)

def cell(it):
    if it is None: return "-"
    if len(it) < 5: return " ".join(it)
    status, output, _, _, runs = it
    got, want = status.rstrip(")").split("(")
    return "ok" if runs.startswith("0/") else f"{got} for {want}, {output}, {runs} runs differ"

for target, it in notes.items(): print(f"{target}: {'; '.join(it)}")
print(f"\n{'program':22}{'status':8}" + "".join(f"{t:14}" for t in logs) + "stderr")
for name in sorted(names):
    its = [logs[t].get(name) for t in logs]
    there = [it for it in its if it and len(it) == 5]
    errors = {tuple(it[2:4]) for it in there}
    same = "none" if errors == {("0", "4294967295")} else "same" if len(errors) == 1 else "differs"
    status = there[0][0].rstrip(")").split("(")[1] if there else "?"
    print(f"{name:22}{status:8}" + "".join(f"{cell(it):14}" for it in its) + same)
print()
for target, it in logs.items():
    good = sum(cell(row) == "ok" for row in it.values())
    print(f"{target}: {good} of {len(it)} as expected")
