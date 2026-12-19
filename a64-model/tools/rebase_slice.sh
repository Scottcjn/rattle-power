#!/bin/sh
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# usage: rebase_slice.sh [--no-cache]
# Rebases this folder's slice onto the POWER sibling's patches (read, never written):
#   ppc64-model/patches/neutral-follows/neutral-follows.RunsX86.patch, then executes-threaded, public-helpers and
#   function-layer-public (the last since the thirteenth round), each .RunsX86.patch.
# Builds a scratch copy of the unmodified upstream copy, applies the four patches there (tools/apply_sibling.py
# maps their source-tree paths to this copy's layout and says which files it has no copy of), points the shared
# library RattleNeutral and this folder's model at the scratch copy, and checks there: upstream's
# Control/Running.antt, Control/Entering.antt and Control/Returning.antt (which need the threaded patch), then slice/src (A64Slice).
# Nothing under the upstream checkout, the unmodified copy or the sibling's folders is written.
# SIBLING_PATCH_FILES names the patch files, in order, if they are not the round-10 ones (round 8: neutral-follows.repathed.patch executes-threaded.patch).
# Re-run it when the sibling's patches change; nothing here depends on their content but the paths.
set -e
HERE=$(cd "$(dirname "$0")/.." && pwd)
B=${A64_BUILD:?set it to a scratch folder}
P=${SIBLING_PATCHES:-$HERE/../ppc64-model/patches/neutral-follows}
N=${RATTLE_NEUTRAL:-$HERE/../neutral}
U=$HERE/../build/upstream; S=$B/scratch-neutral
. "$HERE/env.sh"
rm -rf "$S"; mkdir -p "$S"
python3 "$HERE/tools/copy_upstream.py" "$U" "$S" | tail -1
mkdir -p "$S/rattle/antt"; ln -s ../../antt/lib "$S/rattle/antt/lib"; ln -s ../../antt/port "$S/rattle/antt/port"
for f in ${SIBLING_PATCH_FILES:-neutral-follows.RunsX86.patch executes-threaded.RunsX86.patch public-helpers.RunsX86.patch function-layer-public.RunsX86.patch}; do
  echo "patch $f sha256 $(sha256sum "$P/$f" | cut -c1-64)"
  python3 "$HERE/tools/apply_sibling.py" "$P/$f" "$S"
done
rm -rf "$B/neutral-scratch"; sh "$N/tools/instantiate.sh" "$S/rattle" "$B/neutral-scratch"
echo "RattleNeutral: $(cd "$N" && sha256sum src/Neutral.antt src/Joins.antt src/LongDivision.antt | cut -c1-16,65- | tr '\n' ' ')"
mkdir -p "$S/a64" "$S/slice"
cp -r "$HERE/src" "$S/a64/src"; cp -r "$HERE/slice/src" "$S/slice/src"
python3 - "$HERE" "$S" "$B" <<'PY'
import json, os, sys
here, s, b = sys.argv[1], sys.argv[2], sys.argv[3]
up = json.load(open(s + "/rattle/bootstrap/proof/antt-project.json"))
mounts = {k: os.path.normpath(os.path.join(s, "rattle/bootstrap/proof", v)) for k, v in up["mounts"].items()}
mounts["RattleMiniProof"] = s + "/rattle/bootstrap/proof"
a = json.load(open(here + "/antt-project.json"))
a["mounts"] = {k: v.replace("../build/upstream/", s + "/").replace("../build/neutral", b + "/neutral-scratch")
               for k, v in a["mounts"].items()}
json.dump(a, open(s + "/a64/antt-project.json", "w"), indent=2)
mounts["A64"] = s + "/a64"; mounts["RattleNeutral"] = b + "/neutral-scratch"
json.dump({"name": "A64Slice", "mounts": mounts, "native-extensions": up["native-extensions"]},
          open(s + "/slice/antt-project.json", "w"), indent=2)
PY
echo "== upstream files on the scratch copy, under the sibling's patches"
one() { antt check -j 4 --process-memory 12GiB $2 "$1" 2>&1 | grep -v "warning" | grep "admitted\|^usage\|: [A-Z][a-z]*[A-Z][a-zA-Z]*:" | cut -c1-110; }
cd "$S/rattle/bootstrap/proof"
for f in src/Host.antt src/Invariant.antt src/Simple.antt src/Control/Running.antt src/Control/Entering.antt src/Control/Returning.antt; do one $f $1; done
echo "== slice"
cd "$S/slice" && antt check -j 4 --process-memory 12GiB $1 src; echo "exit status of the slice check: $?"
