#!/bin/bash
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# setup.sh: makes the projects that antt reads, one for each target, under $L/native.
#
#   $L/native/siblings/      the lab's two proved compilers, from the snapshot in siblings/, with the
#                            paths in their project files pointing at this folder's copy of upstream
#   $L/native/{p64,a64,mips64}/RattleNative
#                            src/ (shared), targets/<target>/*.antt and the derived modules
#   $L/native/m64/RattleNative
#                            the macOS one, by setup-macos.sh
set -euo pipefail
source "$(dirname "$(realpath "$0")")/env.sh"
mkdir -p "$L/native"
rm -rf "$L/native/siblings"
mkdir -p "$L/native/siblings"
cp -r "$N/siblings/ppc64" "$N/siblings/a64" "$L/native/siblings/"
# The siblings mount upstream from their own copies. One copy must serve everything in a build.
find "$L/native/siblings" -name antt-project.json -exec sed -i \
  -e "s|/path/to/build/rattle-ppc64-model/upstream/rattle/antt/lib|$U/antt/lib|g" \
  -e "s|/path/to/build/rattle-ppc64-model/upstream/|$U/|g" \
  -e "s|/path/to/build/rattle-a64-model/upstream-copy/|$U/|g" {} +
if grep -rl "rattle-ppc64-model\|rattle-a64-model" "$L/native/siblings" --include=antt-project.json; then
  echo "error: a sibling project still points outside" >&2; exit 1
fi
S=$L/native/siblings
for target in p64 a64 mips64; do
  P=$L/native/$target/RattleNative
  rm -rf "$P"; mkdir -p "$P/src"
  cp "$N"/src/*.antt "$P/src/"
  cp "$N/targets/$target/"*.antt "$P/src/"
  python3 "$N/derive/derive.py" "$U/rattle/bootstrap/backend/src" "$U/rattle/bootstrap" "$P/src" "$L/native/scripts"
  if [ $target = p64 ]; then
    extra="\"PPC64\": \"$S/ppc64/model\", \"PPC64Compiler\": \"$S/ppc64/compiler\", \"PPC64Proof\": \"$S/ppc64/proof\", \"PPC64Words\": \"$S/ppc64/words\", \"PPC64Rattle\": \"$S/ppc64/rattle64\","
  elif [ $target = mips64 ]; then
    extra=
    echo "pub mod Encode" >> "$P/src/Lib.antt"
  else
    extra="\"A64\": \"$S/a64\","
  fi
  # Upstream's own mounts for its backend, with whole paths, and the backend itself.
  sed -e "s|\"name\": \"RattleMini\"|\"name\": \"RattleNative\"|" \
      -e "s|\"\\.\\./\\.\\./|\"$U/rattle/|g" \
      -e "s|\"mounts\": {|\"mounts\": { $extra \"RattleMini\": \"$U/rattle/bootstrap/backend\",|" \
      "$U/rattle/bootstrap/backend/antt-project.json" > "$P/antt-project.json"
done
# A copy of what derive.py wrote, kept beside the sources for reading. Nothing builds from it.
rm -rf "$N/derived"; mkdir -p "$N/derived"
python3 "$N/derive/derive.py" "$U/rattle/bootstrap/backend/src" "$U/rattle/bootstrap" "$N/derived/src" "$N/derived/scripts"
# macOS: the same shared sources, with AArch64's instructions and a runtime of its own.
"$N/scripts/setup-macos.sh"
echo "projects are in $L/native"
