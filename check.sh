#!/bin/bash
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# usage: ANTT=/path/to/antt ./check.sh
# Checks the proofs that need only an unmodified Rattle: the shared library, the five POWER projects and the
# ARM model. Run setup.sh first. No cached result is used.
here=$(cd "$(dirname "$0")" && pwd); antt=${ANTT:-antt}; bad=0
export ANTT_CACHE_DIR=${ANTT_CACHE_DIR:-$here/build/cache}; mkdir -p "$ANTT_CACHE_DIR"
for p in build/neutral ppc64-model/{model,compiler,proof,words,rattle64} a64-model; do
  out=$(cd "$here/$p" && "$antt" check --no-cache -j "${JOBS:-4}" --process-memory 12GiB . 2>&1); st=$?
  echo "$p: exit $st: $(printf '%s\n' "$out" | grep -o '[0-9]* module(s), [0-9]* declaration(s) admitted, [0-9]* not' | tail -1)"
  [ $st = 0 ] || { bad=1; printf '%s\n' "$out" | grep -iE 'error|not found|reject' | head -5; }
done
exit $bad
