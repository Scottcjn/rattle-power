#!/bin/bash
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# build-native.sh TARGET NAME: compiles the program NAME for TARGET (p64, a64, mips64, or m64 for macOS).
#
# The MIR is the one that upstream's own stage0.sh made for the x86-64 build of the same program
# (x86/build.sh NAME): its work folder is copied, and only the last step, upstream's assemble.sh,
# is replaced by the derived assemble-native.sh with this backend.
# OUT_SUFFIX, if it is set, goes after NAME in the output's name, so that an older file stays.
set -euo pipefail
source "$(dirname "$(realpath "$0")")/env.sh"
target=$1 name=$2
cache_for $target
from=$L/x86/work-$name W=$L/native/$target/work-$name out=$L/native/$target/$name${OUT_SUFFIX:-}.$target
[ -e "$from/src/Whole.antt" ] || { echo "error: no MIR; run x86/build.sh $name first" >&2; exit 1; }
# A newer x86 build of the same name has new MIR.
if [ -e "$W" ] && [ "$from/src/Whole.antt" -nt "$W/copied" ]; then rm -rf "$W"; fi
if [ ! -e "$W" ]; then
  rm -rf "$W.new"; cp -a "$from" "$W.new"
  cd "$W.new"
  rm -f src/Target.antt src/Compiled.antt target.log proof.log errors calls again
  sed -Ei '/^pub mod (Target|Compiled)$/d' src/Lib.antt
  sed -i "s|\"mounts\": {|\"mounts\": { \"RattleNative\": \"$L/native/$target/RattleNative\",|" antt-project.json
  touch copied
  mv "$W.new" "$W"
fi
cd "$W"
export JOBS=${JOBS:-5} JOB_MEMORY=${JOB_MEMORY:-2}
echo "start $(date -u +%FT%TZ) $target $name"
nice -n 15 "$L/native/scripts/assemble-native.sh" "$out"
echo "end $(date -u +%FT%TZ) rc=$?"
ls -l "$out"
