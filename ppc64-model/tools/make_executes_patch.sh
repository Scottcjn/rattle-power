#!/bin/bash
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# usage: make_executes_patch.sh UPSTREAM_COPY WORK ANTT OUT_DIR [NAME]
# Builds the patches again. UPSTREAM_COPY is an unmodified copy of upstream (the directory that
# holds rattle/); it is only read. WORK is a directory for scratch copies, made anew.
#
# Without NAME (the record keeps the sibling's name `Executes`, and every declaration of a
# block takes the evidence): writes OUT_DIR/executes-threaded.patch, to be applied after
# patches/neutral-follows/neutral-follows.repathed.patch.
#
# With NAME: two runs. The first is as above, on a copy where the record has been renamed; from
# the tree it leaves, prune_analysis.py makes the plan of which public declarations do not need
# the evidence. The second run, on a fresh copy, follows that plan. Writes
# OUT_DIR/neutral-follows.NAME.patch (the sibling's patch with the record renamed; paths under
# compiler/) and OUT_DIR/executes-threaded.NAME.patch (to be applied after it), and
# OUT_DIR/prune-plan.NAME.json.
set -e
here=$(cd "$(dirname "$0")" && pwd); patches=$here/../patches/neutral-follows
up=$(cd "$1" && pwd); work=$2; antt=$3; out=$(mkdir -p "$4" && cd "$4" && pwd); name=$5
export PATH=/usr/bin:$PATH
specs=rattle/compiler/backend/x86/assembler/specs
fresh() {  # a scratch copy with the sibling's patch, and the record renamed if asked
  rm -rf "$1"; mkdir -p "$1"; rsync -a "$up"/ "$1"/
  (cd "$1" && patch -s -p1 < "$patches/neutral-follows.repathed.patch")
  if [ -n "$name" ]; then
    sed -i "s/\\bExecutes\\b/$name/g" "$1/$specs/Follows.antt" "$1/$specs/Lemmas/Running.antt"
  fi
}
difference() {  # difference BEFORE AFTER OUT, outside build/
  (cd "$work" && rm -f a b && ln -s "$(basename "$1")" a && ln -s "$(basename "$2")" b \
    && { diff -ruN -x build a/rattle b/rattle | sed 's/^\(--- [^\t]*\)\t.*/\1/; s/^\(+++ [^\t]*\)\t.*/\1/' > "$3" || true; } && rm a b)
  echo "$(basename "$3"): files $(grep -c '^+++ ' "$3"); lines added $(grep -c '^+[^+]' "$3"), removed $(grep -c '^-[^-]' "$3")"
}
mkdir -p "$work"; work=$(cd "$work" && pwd)
rm -rf "$work/base"; mkdir -p "$work/base"; rsync -a "$up"/ "$work/base"/
fresh "$work/one"
if [ -z "$name" ]; then
  rsync -a "$work/one"/ "$work/before"/
  python3 "$here/thread_executes.py" "$work/one/rattle" "$antt" --log "$work/one.log"
  difference "$work/before" "$work/one" "$out/executes-threaded.patch"
  exit 0
fi
rm -rf "$work/before"; rsync -a "$work/one"/ "$work/before"/
difference "$work/base" "$work/before" "$out/neutral-follows.$name.patch"
python3 "$here/thread_executes.py" "$work/one/rattle" "$antt" --name "$name" --log "$work/one.log" | tail -2
python3 "$here/prune_analysis.py" "$work/one/rattle" "$name" --plan > "$out/prune-plan.$name.json"
# A declaration may stop needing x86 once one that it names in another file is kept: the plan
# is widened by what the tree it gives shows, and the second run repeated from the start,
# until nothing is added.
turn=0
while :; do
  turn=$((turn+1))
  fresh "$work/two"; rm -f "$work/two.log"
  python3 "$here/thread_executes.py" "$work/two/rattle" "$antt" --name "$name" --plan "$out/prune-plan.$name.json" \
      --log "$work/two.log" | tail -4
  python3 "$here/prune_analysis.py" "$work/one/rattle" "$name" --plan \
      --widen "$out/prune-plan.$name.json" "$work/two/rattle" > "$work/plan.next" 2> "$work/plan.added"
  cat "$work/plan.added"
  if cmp -s "$work/plan.next" "$out/prune-plan.$name.json" || [ $turn -ge 5 ]; then break; fi
  cp "$work/plan.next" "$out/prune-plan.$name.json"
done
echo "turns of the second run: $turn"
difference "$work/before" "$work/two" "$out/executes-threaded.$name.patch"
python3 "$here/prune_analysis.py" "$work/two/rattle" "$name" | tail -1
