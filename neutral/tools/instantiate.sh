#!/bin/sh
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# usage: instantiate.sh UPSTREAM_RATTLE_DIR OUT_DIR
# Makes OUT_DIR a project of the library RattleNeutral for one copy of upstream: an
# antt-project.json whose mounts are those of UPSTREAM_RATTLE_DIR/bootstrap/proof (by absolute
# path) plus that proof itself, and a link OUT_DIR/src to this folder's src. Nothing else is
# written, and nothing under UPSTREAM_RATTLE_DIR. Another project mounts
# "RattleNeutral": OUT_DIR.
set -e
here=$(cd "$(dirname "$0")/.." && pwd)
up=$(cd "$1" && pwd); out=$2
mkdir -p "$out"; out=$(cd "$out" && pwd)
ln -sfn "$here/src" "$out/src"
python3 - "$up" "$out" <<'PY'
import json, os, sys
up, out = sys.argv[1], sys.argv[2]
proof = os.path.join(up, "bootstrap/proof")
theirs = json.load(open(os.path.join(proof, "antt-project.json")))
mounts = {k: os.path.normpath(os.path.join(proof, v)) for k, v in theirs["mounts"].items()}
mounts["RattleMiniProof"] = proof
json.dump({"name": "RattleNeutral", "mounts": mounts,
           "native-extensions": theirs["native-extensions"]},
          open(os.path.join(out, "antt-project.json"), "w"), indent=1)
PY
echo "$out: RattleNeutral for $up"
