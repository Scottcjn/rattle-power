#!/bin/bash
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# One-token changes to the compiler for Rattle's language. Each mutant compiler makes the
# same commands (same seed) into programs; they run on the real machine, and the outputs are
# compared with AnTT's evaluation of Rattle's `after`, which the change does not touch. A
# mutant is detected if some program's output or exit status differs.
# Mutants 7 to 12 are in the code of fill_bytes, copy, move_bytes and spread; 13 to 17 in
# that of compare_bytes; 18 to 25 in that of long_quotient and long_remainder (19 puts the divisor's
# low half where its high half is added back).
# usage: rattle_mutants.sh WORKDIR COUNT SEED HOST REMOTE_DIR [MUTANT NUMBERS...]
# HOST is reached by ssh; only REMOTE_DIR is written there, at low priority, one job.
set -u
here=$(cd "$(dirname "$0")" && pwd); root=$(dirname "$here")
work=$1; count=$2; seed=$3; host=$4; remote=$5; shift 5; only=" $* "
mutants=(
"Tails.antt@Arith Subfc (suc r) (suc r) r false false@Arith Subfc (suc r) r (suc r) false false"
"Tails.antt@Imm AndiDot (suc r) (suc r) 63 ∷ Logic (cond left Sld Srd)@Imm AndiDot (suc r) (suc r) 127 ∷ Logic (cond left Sld Srd)"
"R64.antt@unary_code (sign_extend_from Bits16) r = Count Extsh r r false@unary_code (sign_extend_from Bits16) r = Count Extsb r r false"
"R64.antt@binary_code subtract r = Arith Subf r (suc r) r false false@binary_code subtract r = Arith Subf r r (suc r) false false"
"Program.antt@(load_constant 3 status ++ (Sc 0 ∷ \[\]))@(load_constant 4 status ++ (Sc 0 ∷ []))"
"R64.antt@(Store Eight 4 3 0 ∷ Store Eight 5 3 8 ∷ \[\])@(Store Eight 5 3 0 ∷ Store Eight 4 3 8 ∷ [])"
"Loops.antt@fill_loop = if_zero_jump 5 5 ++ (Store One 4 3 0@fill_loop = if_zero_jump 5 5 ++ (Store One 5 3 0"
"Loops.antt@Addi 3 3 1 ∷ Addi 4 4 1 ∷ close 8)@Addi 3 3 1 ∷ Addi 4 4 2 ∷ close 8)"
"R64.antt@either 6 (move 6 4 ∷ move 7 3 ∷ below_code 6)@either 6 (move 6 3 ∷ move 7 4 ∷ below_code 6)"
"R64.antt@(load_constant 5 (size \* (count - 1)) ++ copy_loop)@(load_constant 5 (size * count) ++ copy_loop)"
"Loops.antt@Load One 6 4 0 ∷ Store One 6 3 0 ∷ close 8)@Load One 6 4 0 ∷ Store One 6 3 1 ∷ close 8)"
"Loops.antt@fill_loop = if_zero_jump 5 5 ++ (Store One 4 3 0 ∷ Addi 3 3 1 ∷ close 6)@fill_loop = if_zero_jump 5 5 ++ (Store One 4 3 0 ∷ Addi 3 3 1 ∷ close 5)"
"Compare.antt@∷ Isel (r + 3) (r + 4) (r + 3) 0@∷ Isel (r + 3) (r + 4) (r + 3) 1"
"Compare.antt@∷ Addi (r + 5) 0 1@∷ Addi (r + 5) 0 2"
"Compare.antt@∷ Cmpl 0 true (r + 4) (r + 5)@∷ Cmpl 0 true (r + 5) (r + 4)"
"Compare.antt@false false ∷ Addi (r + 3) 0 0 ∷@false false ∷ Addi (r + 3) 0 1 ∷"
"Compare.antt@      ∷ Load One (r + 5) (r + 1) 0@      ∷ Load One (r + 5) (r + 1) 1"
"Divide.antt@shift_low r = Arith Addc r r r false false ∷ Arith Adde (r + 1) (r + 1) (r + 1) false false@shift_low r = Arith Addc r r r false false ∷ Arith Addc (r + 1) (r + 1) (r + 1) false false"
"Divide.antt@      ∷ Arith Mulld (r + 8) (r + 3) (r + 8) false false@      ∷ Arith Mulld (r + 8) (r + 2) (r + 8) false false"
"Divide.antt@      ∷ Arith Subfe (r + 5) (r + 3) (r + 5) false false@      ∷ Arith Subf (r + 5) (r + 3) (r + 5) false false"
"Divide.antt@      ∷ Arith Adde (r + 5) (r + 5) (r + 8) false false@      ∷ Arith Addc (r + 5) (r + 5) (r + 8) false false"
"R64.antt@long_source high base = base + 1@long_source high base = base"
"Divide.antt@Addi (r + 5) 0 0 ∷ Addi (r + 6) 0 128@Addi (r + 5) 0 0 ∷ Addi (r + 6) 0 127"
"Divide.antt@      ∷ Addi r r 1@      ∷ Addi r r 0"
"Divide.antt@    Arith Subfc (r + 4) (r + 2) (r + 4) false false@    Arith Subfc (r + 4) (r + 4) (r + 2) false false"
"R64.antt@thread_pointer r = Addi r 13 0 ∷@thread_pointer r = Addi r 13 1 ∷"
"R64.antt@thread_pointer r = Addi r 13 0 ∷@thread_pointer r = Addi r 30 0 ∷"
)
n=0
for m in "${mutants[@]}"; do
  n=$((n+1)); IFS='@' read -r file from to <<< "$m"
  if [ "$only" != "  " ] && [ "${only#* $n }" = "$only" ]; then continue; fi
  dir=$work/m$n; rm -rf "$dir"; mkdir -p "$dir"
  cp -r "$root/model" "$root/compiler" "$root/proof" "$root/words" "$root/rattle64" "$root/tools" "$dir/"
  if ! grep -q "$from" "$dir/rattle64/src/$file"; then echo "mutant $n: text not found"; continue; fi
  sed -i "s@$from@$to@" "$dir/rattle64/src/$file"
  if cmp -s "$dir/rattle64/src/$file" "$root/rattle64/src/$file"; then echo "mutant $n: nothing changed"; continue; fi
  if ! python3 "$dir/tools/rattletest.py" make "$dir/run" --count "$count" --seed "$seed" > "$dir/made.txt" 2>&1; then
    echo "mutant $n ($to): could not make the programs: $(tail -c 300 "$dir/made.txt" | tr '\n' ' ')"; continue; fi
  (cd "$dir/run" && tar czf bundle.tgz bundle)
  ssh "$host" "mkdir -p $remote/mutant-$n" && scp -q "$dir/run/bundle.tgz" "$host:$remote/mutant-$n/" \
    && ssh "$host" "cd $remote/mutant-$n && tar xzf bundle.tgz && nice -n 10 taskset -c 0-28 sh bundle/run.sh" \
    && scp -q "$host:$remote/mutant-$n/bundle/results.txt" "$dir/run/machine.txt" \
    && ssh "$host" "rm -rf $remote/mutant-$n"
  python3 "$dir/tools/rattletest.py" check "$dir/run" "$dir/run/machine.txt" > "$dir/check.txt" 2>&1
  echo "mutant $n ($to): check exit $?; commands whose bytes differ: $(grep -c '^MISMATCH c' "$dir/check.txt"); exit programs whose status differs: $(grep -c '^MISMATCH e' "$dir/check.txt")"
done
