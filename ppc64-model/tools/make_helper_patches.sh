#!/bin/bash
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# usage: make_helper_patches.sh PAIRWORK WORK ANTT OUT_DIR [SCOPE_REGEX]
# The patches that come after the pair (neutral-follows.RunsX86 + executes-threaded.RunsX86).
# PAIRWORK is the work directory that make_executes_patch.sh left for the name RunsX86: its
# `one` (every block takes the evidence), `before` (the sibling's patch only) and `two` (the
# tree of the pair) are only read. WORK is made anew.
#
# Third patch, OUT_DIR/public-helpers.RunsX86.patch: make_pub.sh, the plan again, the
# generator's second run; the difference from the tree of the pair.
# Fourth patch, OUT_DIR/function-layer-public.RunsX86.patch: in the files whose path matches
# SCOPE_REGEX (default: every file of bootstrap/proof/src), every declaration that does not
# need the evidence leaves its block, private or not, and is made `pub` (lift_pub.py); the
# difference from the tree of the third patch.
set -e
here=$(cd "$(dirname "$0")" && pwd)
pair=$(cd "$1" && pwd); work=$2; antt=$3; out=$(mkdir -p "$4" && cd "$4" && pwd); scope=${5:-.}
name=RunsX86
export PATH=/usr/bin:$PATH
difference() {
  (cd "$work" && rm -f a b && ln -s "$1" a && ln -s "$2" b \
    && { diff -ruN -x build a/rattle b/rattle | sed 's/^\(--- [^\t]*\)\t.*/\1/; s/^\(+++ [^\t]*\)\t.*/\1/' > "$3" || true; } && rm a b)
  echo "$(basename "$3"): files $(grep -c '^+++ ' "$3"); lines added $(grep -c '^+[^+]' "$3"), removed $(grep -c '^-[^-]' "$3")"
}
rm -rf "$work"; mkdir -p "$work"; work=$(cd "$work" && pwd)
stage() {  # stage LABEL PLAN_OUT EXTRA_ANALYSIS_ARGS...: leaves $work/LABEL
  label=$1; plan=$2; shift 2
  rm -rf "$work/one-$label"; rsync -a "$pair/one"/ "$work/one-$label"/
  bash "$here/make_pub.sh" "$work/one-$label/rattle" > /dev/null
  python3 "$here/prune_analysis.py" "$work/one-$label/rattle" $name --plan "$@" > "$plan"
  turn=0
  while :; do
    turn=$((turn+1))
    rm -rf "$work/$label" "$work/$label.log"; rsync -a "$pair/before"/ "$work/$label"/
    bash "$here/make_pub.sh" "$work/$label/rattle" > /dev/null
    if [ "$label" = four ]; then python3 "$here/lift_pub.py" "$work/$label/rattle" "$plan" "$scope"; fi
    python3 "$here/thread_executes.py" "$work/$label/rattle" "$antt" --name $name --plan "$plan" \
        --log "$work/$label.log" | tail -3
    python3 "$here/prune_analysis.py" "$work/one-$label/rattle" $name --plan "$@" \
        --widen "$plan" "$work/$label/rattle" > "$work/plan.next" 2> "$work/plan.added"
    cat "$work/plan.added"
    if cmp -s "$work/plan.next" "$plan" || [ $turn -ge 6 ]; then break; fi
    cp "$work/plan.next" "$plan"
  done
  echo "$label: turns $turn"
}
stage three "$out/prune-plan.public-helpers.$name.json"
difference "$pair/two" "$work/three" "$out/public-helpers.$name.patch"
if [ "$scope" = none ]; then exit 0; fi
stage four "$out/prune-plan.function-layer-public.$name.json" --every --scope "$scope"
difference "$work/three" "$work/four" "$out/function-layer-public.$name.patch"
