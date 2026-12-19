#!/bin/sh
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# usage: scratch_slice.sh [--no-cache]
# Builds a scratch copy of the unmodified upstream copy, applies tools/neutral_patch.py to it, writes the
# difference to patches/neutral-follows.patch, and checks there: (1) the files the patch changes and upstream's
# statement-to-command layer (bootstrap/proof/src/Simple.antt and all it imports), unchanged, against the
# patched files; (2) this folder's slice/src (module A64Slice), which needs the patch.
# Nothing under the upstream checkout or the unmodified copy is written.
set -e
HERE=$(cd "$(dirname "$0")/.." && pwd)
B=/path/to/build/rattle-a64-model
U=$B/upstream-copy; S=$B/scratch-neutral
. "$HERE/env.sh"
rm -rf "$S"; mkdir -p "$S"
cp -r "$U/rattle" "$S/rattle"; cp -r "$U/antt" "$S/antt"
python3 "$HERE/tools/neutral_patch.py" "$S/rattle"
(cd "$B" && diff -ru upstream-copy/rattle/build/mounts/assembler/src/specs scratch-neutral/rattle/build/mounts/assembler/src/specs | sed "s/^\(--- [^\t]*\)\t.*/\1/; s/^\(+++ [^\t]*\)\t.*/\1/" > "$HERE/patches/neutral-follows.patch" || true)
echo "patch: $(grep -c '^[-+][^-+]' "$HERE/patches/neutral-follows.patch") changed lines, sha256 $(sha256sum "$HERE/patches/neutral-follows.patch" | cut -c1-64)"
# this folder's model and slice, with every mount pointed into the scratch copy
mkdir -p "$S/a64" "$S/slice"
cp -r "$HERE/src" "$S/a64/src"; cp -r "$HERE/slice/src" "$S/slice/src"
python3 - "$HERE" "$S" <<'PY'
import json, os, sys
here, s = sys.argv[1], sys.argv[2]
up = json.load(open(s + "/rattle/bootstrap/proof/antt-project.json"))
mounts = {k: os.path.normpath(os.path.join(s, "rattle/bootstrap/proof", v)) for k, v in up["mounts"].items()}
mounts["RattleMiniProof"] = s + "/rattle/bootstrap/proof"
a = json.load(open(here + "/antt-project.json"))
a["mounts"] = {k: v.replace("/upstream-copy/", "/scratch-neutral/") for k, v in a["mounts"].items()}
json.dump(a, open(s + "/a64/antt-project.json", "w"), indent=2)
mounts["A64"] = s + "/a64"
json.dump({"name": "A64Slice", "mounts": mounts, "native-extensions": up["native-extensions"]},
          open(s + "/slice/antt-project.json", "w"), indent=2)
PY
echo "== upstream files, patched and unchanged, on the scratch copy"
one() { antt check $2 "$1" 2>&1 | grep -v "warning" | grep "admitted\|^usage\|: [A-Z][a-z]*[A-Z][a-zA-Z]*:" | cut -c1-110; }
cd "$S/rattle/build/mounts/assembler"
for f in src/specs/Follows.antt src/specs/Running.antt src/specs/Lemmas/Running.antt; do one $f $1; done
cd "$S/rattle/bootstrap/proof"
for f in src/Host.antt src/Invariant.antt src/Simple.antt; do one $f $1; done
echo "== slice"
cd "$S/slice" && antt check $1 src; echo "exit status of the slice check: $?"
