#!/bin/sh
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Shows that the replay can fail: each line below is a one-token change to a copy of the
# model that makes it wrong; the replay of a corpus must then report disagreements.
# usage: model_mutants.sh CORPUS WORKDIR   (needs ANTT; WORKDIR off /tmp)
here=$(cd "$(dirname "$0")" && pwd); corpus=$1; work=$2; mkdir -p "$work"
n=0
while IFS='@' read -r file from to; do
  n=$((n+1)); dir="$work/m$n"; rm -rf "$dir"; mkdir -p "$dir"; cp -r "$here/../model" "$dir/model"
  grep -qF -- "$from" "$dir/model/src/$file" || { echo "mutant $n: text not found"; exit 2; }
  python3 - "$dir/model/src/$file" "$from" "$to" <<'PY'
import sys
p, a, b = sys.argv[1:]; s = open(p).read(); assert s.count(a) >= 1; open(p, "w").write(s.replace(a, b, 1))
PY
  ANTT_CACHE_DIR="$dir/cache" python3 "$here/replay.py" "$corpus" "$dir/replay" --model "$dir/model" --jobs 3 --out "$dir/summary.txt" > /dev/null 2>&1
  echo "mutant $n ($file: '$from' -> '$to'): exit $? $(grep TOTAL "$dir/summary.txt")"
done <<'LIST'
Exec.antt@put 29 ca (put 18 ca32 s.xer)@put 29 ca (put 17 ca32 s.xer)
Bits.antt@ov32 = overflows 31 a b@ov32 = overflows 30 a b
Exec.antt@addends Subf a b c = add3 (complement a) b 1@addends Subf a b c = add3 (complement a) b 0
Bits.antt@cond (leb mb me) (2 ^ (64 - mb) - 2 ^ (63 - me))@cond (leb mb me) (2 ^ (64 - mb) - 2 ^ (64 - me))
Decode.antt@cond (eqb x 444) (some Or)@cond (eqb x 444) (some Xor)
Bits.antt@(ltb (2 ^ 63) (magnitude a * magnitude b))@(leb (2 ^ 63) (magnitude a * magnitude b))
Exec.antt@put 31 (ov || test 31 s.xer)@put 31 ov
Bits.antt@shift_loses a n = is_neg a && not@shift_loses a n = not
LIST
