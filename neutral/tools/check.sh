#!/bin/sh
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# usage: check.sh ANTT UPSTREAM_RATTLE_DIR WORK_DIR [antt options, e.g. --no-cache]
# Makes WORK_DIR a project of RattleNeutral for that copy of upstream (tools/instantiate.sh) and
# checks it there. Prints the checker's summary lines and its exit status.
set -e
here=$(cd "$(dirname "$0")/.." && pwd)
antt=$1; up=$2; work=$3; shift 3
"$here/tools/instantiate.sh" "$up" "$work"
cd "$work"
set +e
PATH=/usr/bin:$PATH "$antt" check "$@" -j 4 --process-memory 12GiB . > "$work/check.full" 2>&1; st=$?
grep '^\./src/.*declaration\|checked together' "$work/check.full" | cut -c1-200
echo "exit status: $st"
exit $st
