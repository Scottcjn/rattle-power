#!/bin/bash
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# stats.sh TARGET NAME: after build-native.sh, prints how many bytes of the executable's functions
# the lab's proved compiler for the target made, and the other sizes of the text.
set -euo pipefail
source "$(dirname "$(realpath "$0")")/env.sh"
target=$1 name=$2
cache_for $target
cd "$L/native/$target/work-$name"
{ cat "$L/native/scripts/imports"; echo 'from RattleNative.Stats use stats'; } > imports-stats
export imports=$PWD/imports-stats
source "$UPSTREAM_BOOTSTRAP/modules.sh"
rm -f Stats src/StepStats.antt
grep -E '^(code|stub) ' items | cut -d' ' -f6- | grep '^function_item' > functions || :
echo "stats Whole [ $(paste -sd, functions) ]" | evaluate Stats 'List ℕ' Whole
grep -oE '[0-9]+' Stats | paste - - - | awk -v target=$target -v name=$name '
  { functions++; size += $2; marked += $3 }
  END { printf "%s %s: %d functions, %d bytes of code, %d between marks of the proved compiler (%.1f%%)\n",
        target, name, functions, size, marked, size ? 100 * marked / size : 0 }'
grep -E '^(code|stub) ' items | grep routine_item | awk '{ printf "  runtime %s %s: %d bytes\n", $6, $7, $3 }'
