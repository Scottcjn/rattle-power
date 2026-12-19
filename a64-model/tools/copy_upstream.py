#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""usage: copy_upstream.py UPSTREAM_SRC DEST
Copies, without changing anything under UPSTREAM_SRC, the AnTT libraries that upstream's bootstrap proof
project reaches through its mounts: each library's antt-project.json and the .antt files under its src,
at the same relative paths under DEST. Symbolic links in mount paths are resolved first. Prints what it copied
and the upstream commit if the checkout is a git repository."""
import json, os, shutil, subprocess, sys

def main():
    up, dest = os.path.realpath(sys.argv[1]), sys.argv[2]
    todo = [os.path.join(up, "rattle/bootstrap/proof")]
    seen = set()
    files = 0
    while todo:
        d = os.path.realpath(todo.pop())
        if d in seen:
            continue
        seen.add(d)
        assert d.startswith(up + "/"), d
        rel = os.path.relpath(d, up)
        pj = os.path.join(d, "antt-project.json")
        if os.path.exists(pj):
            os.makedirs(os.path.join(dest, rel), exist_ok=True)
            shutil.copyfile(pj, os.path.join(dest, rel, "antt-project.json"))
            for name, path in json.load(open(pj)).get("mounts", {}).items():
                todo.append(os.path.join(d, path))
        for root, dirs, fs in os.walk(d):
            if os.path.exists(os.path.join(root, "antt-project.json")) and root != d:
                dirs[:] = []
                continue
            for f in fs:
                if f.endswith(".antt"):
                    r = os.path.relpath(os.path.join(root, f), up)
                    os.makedirs(os.path.dirname(os.path.join(dest, r)), exist_ok=True)
                    shutil.copyfile(os.path.join(root, f), os.path.join(dest, r))
                    files += 1
    print(f"libraries: {len(seen)}  .antt files: {files}")
    for d in sorted(seen):
        print(" ", os.path.relpath(d, up))
    p = subprocess.run(["git", "-C", up, "rev-parse", "HEAD"], capture_output=True, text=True)
    print("upstream commit:", p.stdout.strip() or "(not a git checkout)")

if __name__ == "__main__":
    main()
