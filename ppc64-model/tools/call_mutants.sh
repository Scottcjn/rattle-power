#!/bin/bash
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# One-token changes to the first and last instructions of a function (rattle64/src/Calls.antt).
# For each: AnTT checks the changed project (the proofs are expected to be rejected), then
# tools/gen_call.py makes the two calling programs from the changed code, and they run on the
# real machine. A mutant is detected if an exit status is not the one AnTT computes from
# Rattle's `value` and `after`, which the change does not touch.
# usage: call_mutants.sh WORKDIR HOST REMOTE_DIR [MUTANT NUMBERS...]
# HOST is reached by ssh; only REMOTE_DIR is written there, at low priority, one job.
set -u
here=$(cd "$(dirname "$0")" && pwd); root=$(dirname "$here")
work=$1; host=$2; remote=$3; shift 3; only=" $* "
mutants=(
"      ∷ Store Eight 30 1 65520@      ∷ Store Eight 30 1 65528@register 30 saved in register 31's slot"
"      ∷ Store Eight 31 1 65528@      ∷ Store Eight 31 1 65520@register 31 saved in register 30's slot"
"      ∷ Load Eight 30 1 65520@      ∷ Load Eight 30 1 65528@register 30 restored from register 31's slot"
"      ∷ Load Eight 31 1 65528@      ∷ Load Eight 31 1 65520@register 31 restored from register 30's slot"
"      ∷ Store Eight 3 31 0@      ∷ Store Eight 3 31 8@the argument stored 8 bytes above the frame's first doubleword"
"      ∷ Store Eight 0 1 16@      ∷ Store Eight 0 1 24@LR saved at 24 above the stack pointer, restored from 16"
"      ∷ Addi 31 1 65392@      ∷ Addi 31 1 65520@frame pointer 16 below the stack pointer: the command's stores go over the saved registers"
)
n=0
for m in "${mutants[@]}"; do
  n=$((n+1)); IFS='@' read -r from to what <<< "$m"
  if [ "$only" != "  " ] && [ "${only#* $n }" = "$only" ]; then continue; fi
  dir=$work/m$n; rm -rf "$dir"; mkdir -p "$dir"
  cp -r "$root/model" "$root/compiler" "$root/proof" "$root/words" "$root/rattle64" "$root/tools" "$dir/"
  f=$dir/rattle64/src/Calls.antt
  if [ "$(grep -c "^$from" "$f")" != 1 ]; then echo "mutant $n: text not found exactly once"; continue; fi
  sed -i "s@^$from@$to@" "$f"
  (cd "$dir/rattle64" && "$ANTT" check -j 4 --process-memory 12GiB . > "$dir/check.out" 2>&1); st=$?
  if ! python3 "$dir/tools/gen_call.py" make "$dir/run" > "$dir/made.txt" 2>&1; then
    echo "mutant $n ($what): check exit $st; could not make the programs: $(tail -c 300 "$dir/made.txt" | tr '\n' ' ')"; continue; fi
  got=$(ssh "$host" "mkdir -p $remote/call-mutant-$n" && scp -q "$dir"/run/call-*.elf "$host:$remote/call-mutant-$n/" \
    && ssh "$host" "cd $remote/call-mutant-$n && for f in call-*.elf; do nice -n 10 taskset -c 0-28 ./\$f; echo \"\$f \$?\"; done; cd .. && rm -rf call-mutant-$n" 2>&1 | grep "^call-" | sort | tr '\n' ' ')
  want=$(python3 -c "import json,sys; e=json.load(open('$dir/run/call-expect.json')); print(' '.join('%s %d'%(k,e[k]) for k in sorted(e)), end=' ')")
  if [ "$got" = "$want" ]; then verdict="NOT DETECTED"; else verdict="detected"; fi
  echo "mutant $n ($what): check exit $st, $(grep -c 'error\|Mismatch\|Refused' "$dir/check.out") message lines; expected: $want; machine: $got: $verdict"
done
