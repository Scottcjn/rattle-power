# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""The project file of a generated test project: the model's own mounts (so that every library is the same copy
the model was checked with), plus the model itself as `A64`."""
import json, os
MODEL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def write(path, name):
    proj = json.load(open(os.path.join(MODEL, "antt-project.json")))
    mounts = dict(proj["mounts"]); mounts["A64"] = os.environ.get("A64_MODEL", MODEL)   # A64_MODEL: a changed copy, for controls
    json.dump({"name": name, "mounts": mounts, "native-extensions": proj["native-extensions"]}, open(path, "w"))
