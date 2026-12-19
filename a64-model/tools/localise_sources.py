#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""usage: localise_sources.py COPY
For a scratch copy of upstream that lies inside another AnTT project (where antt refuses a source root that is
not beside its own project file): every project of COPY whose "src" points out of its folder gets a byte-for-byte
copy of that folder as its own src/, and the "src" entry is dropped. No .antt file is changed."""
import json, os, shutil, sys
for root, dirs, files in os.walk(sys.argv[1]):
    if "antt-project.json" in files:
        p = os.path.join(root, "antt-project.json"); d = json.load(open(p)); s = d.get("src")
        if s and os.path.relpath(os.path.join(root, s), root).startswith(".."):
            shutil.copytree(os.path.join(root, s), os.path.join(root, "src"))
            del d["src"]; json.dump(d, open(p, "w"), indent=2); print("localised", os.path.relpath(p, sys.argv[1]), "from", s)
