# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Paths and limits for every script here. Source it.
N=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
L=${NATIVE_BUILD:?set it to a scratch folder}
U=$L/upstream
export PATH=$L/gnubin:$L/bin:/usr/bin:/bin
export TMPDIR=$L/tmp
export ANTT=$L/bin/antt
# One cache for each target: antt names a cached module by library and module, and the two targets
# have different text for RattleNative.Machine.
cache_for() { export ANTT_CACHE_DIR=$L/antt-cache-$1; }
export LC_ALL=C
export UPSTREAM_BOOTSTRAP=$U/rattle/bootstrap
