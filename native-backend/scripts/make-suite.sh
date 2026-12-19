#!/bin/bash
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# make-suite.sh: writes the program "suite" into $L/progs/suite.
#
# Its cases are upstream's own test programs (rattle/reference/tests/programs) that use nothing
# but `core`, each made a module by the same sed line as upstream's reference/tests/run.sh. The
# harness `main` is the lab's: upstream's own harness picks a case from standard input through
# `std`, which this backend's runtime has no system calls for.
set -euo pipefail
source "$(dirname "$(realpath "$0")")/env.sh"
T=$U/rattle/reference/tests
mkdir -p "$L/progs/suite/cases"; cd "$L/progs/suite"; rm -f cases/*; : > list; i=0
for f in $(cd "$T" && for f in programs/*/*.rt; do
    grep -qE 'std::|alloc::|\bBox\b|\bVec\b|\bString\b|^mod \w+;|print|os::|heap|format!|vec!|declared::|global' "$f" || echo "$f"; done); do
  [[ " ${EXCLUDE:-} " = *" $f "* ]] && continue
  sed -E "s/^fn main/pub fn main/; s/\\bcrate::/&case$i::/g; s/pub\\(crate\\)/pub(in crate::case$i)/g" "$T/$f" > "cases/case$i.rt"
  echo "$i $f $(sed -n 's|^//= returns ||p' "$T/$f")" >> list; i=$((i + 1))
done
# The lab's own cases, which are upstream's with the parts removed that this backend leaves out.
for f in "$N"/tests/*.rt; do
  sed -E "s/^fn main/pub fn main/; s/\\bcrate::/&case$i::/g; s/pub\\(crate\\)/pub(in crate::case$i)/g" "$f" > "cases/case$i.rt"
  echo "$i lab:tests/$(basename "$f") $(sed -n 's|^//= returns ||p' "$f")" >> list; i=$((i + 1))
done
{ echo "// Lab-written harness (not upstream's): runs upstream's test programs, each a module made by the"
  echo "// same sed line as upstream's reference/tests/run.sh, and returns 0 if every one returned what its"
  echo "// \"//= returns\" line says, or else the number of the first that didn't, plus one."
  while read -r i f want; do echo "mod case$i;"; done < list
  echo 'fn main() -> u8 {'
  while read -r i f want; do echo "    if case$i::main() != $want { return $((i + 1)); }"; done < list
  echo '    0'; echo '}'; } > cases/main.rt
printf 'core ../../upstream/rattle/library/core/src/lib.rt\napp cases/main.rt core\n' > crates
echo "$(wc -l < list) cases in $PWD"
