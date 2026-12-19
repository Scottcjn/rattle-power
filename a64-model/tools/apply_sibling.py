#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""usage: apply_sibling.py PATCH SCRATCH_DIR
Applies one of the POWER sibling's patches to a scratch copy of upstream laid out as tools/copy_upstream.py
lays it out. The patch names files by their place in upstream's source tree; this copy holds the libraries that
the bootstrap proof mounts, some under rattle/build/mounts (MAP below). A file of the patch that this copy does
not hold (a library the bootstrap proof does not mount) is left out and named. Uses patch(1) with -p1; any hunk
that does not apply is an error."""
import os, re, subprocess, sys
MAP = [("rattle/compiler/backend/x86/assembler/specs/", "rattle/build/mounts/assembler/src/specs/"),
       ("rattle/compiler/backend/x86/assembler/theory/specs/", "rattle/build/mounts/assembler_theory/src/specs/"),
       ("rattle/compiler/backend/runtime/theory/specs/", "rattle/build/mounts/runtime_theory/src/specs/")]
def place(path):
    path = path.split("/", 1)[1]                      # drop the first component (a/, b/, x/)
    for old, new in MAP:
        if path.startswith(old):
            return new + path[len(old):]
    return path
patch, scratch = sys.argv[1], sys.argv[2]
parts = re.split(r"(?m)^(?=diff )", open(patch).read())
kept, left = [], []
for part in parts:
    m = re.search(r"(?m)^\+\+\+ (\S+)", part)
    if not m:
        continue
    to = place(m.group(1))
    if not os.path.exists(os.path.join(scratch, to)):
        left.append(to); continue
    body = part[part.index("--- "):]
    body = re.sub(r"(?m)^--- \S+.*$", "--- a/" + to, body, count=1)
    body = re.sub(r"(?m)^\+\+\+ \S+.*$", "+++ b/" + to, body, count=1)
    kept.append(body)
r = subprocess.run(["patch", "-p1", "--no-backup-if-mismatch", "-s", "-d", scratch], input="".join(kept), text=True,
                   capture_output=True)
print(f"  applied to {len(kept)} files; not in this copy, left out: {len(left)}" + ("".join("\n    " + x for x in left)))
if r.returncode:
    sys.exit("patch failed:\n" + r.stdout + r.stderr)
