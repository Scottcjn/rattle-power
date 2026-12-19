#!/bin/bash
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# One-token changes to the model's branch and address rules. Each mutant model reruns the
# step test's expectations (same seed, so the same programs) and is compared with what the
# real machine wrote. A mutant is detected if some program differs.
# usage: step_mutants.sh WORKDIR MACHINE_RESULTS COUNT SEED [MUTANT NUMBERS...]
# A mutant whose model does not finish a program (it loops) takes long: each program then
# runs to the step bound (4000 steps; set STEPTEST_BOUND to lower it).
set -u
here=$(cd "$(dirname "$0")" && pwd); root=$(dirname "$here")
work=$1; results=$2; count=$3; seed=$4; shift 4; only=" $* "
mutants=(
"Exec.antt@cond (taken bo bi s) (s.lr / 4 \* 4 % 2 ^ 64)@cond (taken bo bi s) (s.lr % 2 ^ 64)"
"Exec.antt@effective ra d s = (gpr_or_zero s ra + sext 16 d)@effective ra d s = (s.gpr ra + sext 16 d)"
"Exec.antt@link lk s = cond lk (record s { lr = next s }) s@link lk s = cond lk (record s { lr = s.cia }) s"
"Exec.antt@keeps_count bo = eqb (bo / 4 % 2) 1@keeps_count bo = eqb (bo / 2 % 2) 1"
"Exec.antt@(s.cr / 2 ^ (31 - bi) % 2) (bo / 8 % 2)@(s.cr / 2 ^ (31 - bi) % 2) 1"
"Exec.antt@(cond aa 0 s.cia + sext 16 (bd \* 4))@(cond aa 0 s.cia + sext 14 (bd * 4))"
"Exec.antt@(eqb (bo / 2 % 2) 0)@(eqb (bo / 2 % 2) 1)"
"Exec.antt@execute p (BranchLr bo bi lk) s = link lk (count_down bo s)@execute p (BranchLr bo bi lk) s = link lk s"
"Exec.antt@(cond aa 0 s.cia + sext 26 (li \* 4))@(s.cia + sext 26 (li * 4))"
"Exec.antt@cond (holds bo bi s) (s.ctr / 4 \* 4 % 2 ^ 64)@cond (holds bo bi s) (s.lr / 4 * 4 % 2 ^ 64)"
)
n=0
for m in "${mutants[@]}"; do
  n=$((n+1)); IFS='@' read -r file from to <<< "$m"
  if [ "$only" != "  " ] && [ "${only#* $n }" = "$only" ]; then continue; fi
  dir=$work/m$n; rm -rf "$dir"; mkdir -p "$dir"
  cp -r "$root/model" "$root/compiler" "$root/tools" "$dir/"
  if ! grep -q "$from" "$dir/model/src/$file"; then echo "mutant $n: text not found"; continue; fi
  sed -i "s@$from@$to@" "$dir/model/src/$file"
  if cmp -s "$dir/model/src/$file" "$root/model/src/$file"; then echo "mutant $n: nothing changed"; continue; fi
  if ! python3 "$dir/tools/steptest.py" make "$dir/run" --count "$count" --seed "$seed" > "$dir/made.txt" 2>&1; then
    echo "mutant $n ($to): the model's own run failed: $(tail -c 200 "$dir/made.txt" | tr '\n' ' ')"; continue; fi
  python3 "$dir/tools/steptest.py" check "$dir/run" "$results" > "$dir/check.txt" 2>&1
  echo "mutant $n ($to): check exit $?; programs that differ: $(grep -c '^MISMATCH' "$dir/check.txt")"
done
