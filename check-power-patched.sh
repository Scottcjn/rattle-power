#!/bin/bash
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# usage: ANTT=/path/to/antt ./check-power-patched.sh SCRATCH_FOLDER
# Checks the POWER theorems that need our four patches to Rattle (ppc64-model/patches/neutral-follows/Power*.antt).
# Makes a patched copy of build/upstream in SCRATCH_FOLDER; your checkout is not changed. Run setup.sh first.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); antt=${ANTT:-antt}
mkdir -p "$1"; w=$(cd "$1" && pwd); p=$here/ppc64-model/patches/neutral-follows
rm -rf "$w/up" "$w/ppc64" "$w/neutral"; mkdir -p "$w/up/rattle/build" "$w/ppc64"
u=$(realpath "$here/build/upstream")
cp -r "$u/antt" "$u/x86-model" "$w/up/"
for f in "$u"/rattle/*; do [ "$(basename "$f")" = build ] || cp -r "$f" "$w/up/rattle/"; done
for f in mounts call-table x86-model; do [ ! -e "$u/rattle/build/$f" ] || cp -r "$u/rattle/build/$f" "$w/up/rattle/build/"; done
for f in neutral-follows executes-threaded public-helpers function-layer-public; do
  patch -p1 -s --no-backup-if-mismatch -d "$w/up" < "$p/$f.RunsX86.patch"; echo "applied $f"
done
sh "$here/neutral/tools/instantiate.sh" "$w/up/rattle" "$w/neutral"
for d in model compiler proof words rattle64; do
  cp -r "$here/ppc64-model/$d" "$w/ppc64/$d"
  sed -i "s#\.\./\.\./build/upstream#$w/up#g; s#\.\./\.\./build/neutral#$w/neutral#g" "$w/ppc64/$d/antt-project.json"
done
for f in "$p"/Power*.antt; do
  cp "$f" "$w/ppc64/rattle64/src/"; echo "pub mod $(basename "$f" .antt)" >> "$w/ppc64/rattle64/src/Lib.antt"
done
export ANTT_CACHE_DIR=$w/cache; mkdir -p "$ANTT_CACHE_DIR"; cd "$w/ppc64/rattle64"
st=0; "$antt" check --no-cache -j "${JOBS:-4}" --process-memory 12GiB . > "$w/check.txt" 2>&1 || st=$?
grep -E "^\S*src/Power|checked together" "$w/check.txt" | cut -c1-160 || true
echo "exit $st (full output: $w/check.txt)"; exit $st
