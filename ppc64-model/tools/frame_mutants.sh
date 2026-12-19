#!/bin/bash
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# One-token changes to the code lists of rattle64/src/Frames.antt. Each mutant's programs
# (cases arg0, arg3 and overflow of frametest.py) are made beside the unchanged ones, so that
# all of them run in ONE visit to the real machine; their outputs are then compared with what
# AnTT says of `call_mem`, which the changes do not touch. A mutant is detected if some
# program's output or exit status differs. (A mutant's proofs no longer check; only its
# definitions are evaluated.)
# usage: frame_mutants.sh make WORKDIR        makes WORKDIR/all (base and m1, m2, ...) and all.tgz
#        frame_mutants.sh check WORKDIR RESULTS   RESULTS: the output of all/run-all.sh
set -u
here=$(cd "$(dirname "$0")" && pwd); root=$(dirname "$here")
cmd=$1; work=$2
mutants=(
"Store Eight 4 31 65512 ∷ Store Eight 5 31 65504@Store Eight 5 31 65512 ∷ Store Eight 4 31 65504"
"Load Eight 0 31 (65536 - (24 + 8 \* index))@Load Eight 0 31 (65536 - (32 + 8 * index))"
"Addi 25 31 8 ∷ Load Eight 31 31 0@Addi 25 31 16 ∷ Load Eight 31 31 0"
"      ∷ Store Eight 31 25 65528@      ∷ Store Eight 31 25 65520"
"Store Eight 0 25 65528 ∷ Addi 25 25 65528 ∷ \[\]@Store Eight 0 25 65528 ∷ Addi 25 25 65520 ∷ []"
"      ∷ BranchCond 12 0 over false false@      ∷ BranchCond 4 0 over false false"
"calling depth = Addi 11 31 (65536 - depth)@calling depth = Addi 11 31 (65528 - depth)"
"returning depth = Load Eight 3 31 (65536 - depth)@returning depth = Load Eight 4 31 (65536 - depth)"
"      ∷ Addi 31 25 65528@      ∷ Addi 31 25 65520"
"Load Eight 0 25 0 ∷ Addi 25 25 8 ∷ Mtspr 0 Lr@Load Eight 0 25 0 ∷ Addi 25 25 16 ∷ Mtspr 0 Lr"
"(Store Eight 3 31 65528 ∷ Store Eight 11 31 65520 ∷ \[\]))@(Store Eight 11 31 65528 ∷ Store Eight 3 31 65520 ∷ []))"
)
if [ "$cmd" = make ]; then
  rm -rf "$work"; mkdir -p "$work/all"
  python3 "$here/frametest.py" make "$work/base" > "$work/base-made.txt" 2>&1 || { echo "base: could not make"; tail -5 "$work/base-made.txt"; exit 1; }
  cp -r "$work/base/bundle" "$work/all/base"
  { echo '#!/bin/sh'; echo 'cd "$(dirname "$0")"'; echo 'echo "== base"; sh base/run.sh 2>&1'; } > "$work/all/run-all.sh"
  n=0
  for m in "${mutants[@]}"; do
    n=$((n+1)); IFS='@' read -r from to <<< "$m"
    dir=$work/m$n; mkdir -p "$dir"
    cp -r "$root/model" "$root/compiler" "$root/proof" "$root/words" "$root/rattle64" "$root/tools" "$dir/"
    if ! grep -q "$from" "$dir/rattle64/src/Frames.antt"; then echo "mutant $n: text not found"; continue; fi
    sed -i "0,/$from/s@$from@$to@" "$dir/rattle64/src/Frames.antt"
    changed=$(diff "$dir/rattle64/src/Frames.antt" "$root/rattle64/src/Frames.antt" | grep -c '^<')
    if [ "$changed" != 1 ]; then echo "mutant $n: $changed lines changed, wanted 1"; continue; fi
    if ! python3 "$dir/tools/frametest.py" make "$dir/run" --only-cases arg0,arg3,overflow > "$dir/made.txt" 2>&1; then
      echo "mutant $n ($to): could not make the programs: $(tail -c 300 "$dir/made.txt" | tr '\n' ' ')"; continue; fi
    cp -r "$dir/run/bundle" "$work/all/m$n"
    echo "echo \"== m$n\"; sh m$n/run.sh 2>&1" >> "$work/all/run-all.sh"
    echo "mutant $n made: $to"
  done
  (cd "$work" && tar czf all.tgz all)
else
  results=$3
  awk -v w="$work" '/^== /{f=w"/"$2".machine.txt"; printf "" > f; next} f{print >> f}' "$results"
  python3 "$here/frametest.py" check "$work/base" "$work/base.machine.txt" > "$work/base.check.txt" 2>&1
  echo "unchanged code: check exit $?; $(tail -1 "$work/base.check.txt")"
  n=0
  for m in "${mutants[@]}"; do
    n=$((n+1)); IFS='@' read -r from to <<< "$m"
    [ -f "$work/m$n.machine.txt" ] || { echo "mutant $n: no results"; continue; }
    python3 "$work/m$n/tools/frametest.py" check "$work/m$n/run" "$work/m$n.machine.txt" > "$work/m$n.check.txt" 2>&1
    echo "mutant $n ($to): check exit $?; programs that differ: $(grep -c '^MISMATCH' "$work/m$n.check.txt") of 3"
  done
fi
