#!/bin/sh
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# usage: scratch_sync.sh [antt arguments, default: check src]
# Copies src and slice/src to the scratch copy that tools/rebase_slice.sh built, and runs antt in its slice folder.
HERE=$(cd "$(dirname "$0")/.." && pwd)
. "$HERE/env.sh"
S=$A64_BUILD/scratch-neutral
rm -rf "$S/a64/src"; cp -r "$HERE/src" "$S/a64/src"
rm -rf "$S/slice/src"; cp -r "$HERE/slice/src" "$S/slice/src"
cd "$S/slice" && if [ $# -eq 0 ]; then antt check -j 4 --process-memory 12GiB src; else antt "$@"; fi
