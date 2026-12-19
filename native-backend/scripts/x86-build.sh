#!/bin/bash
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# build.sh NAME: upstream's unmodified stage0.sh on progs/NAME, in our own copy of the tree.
. "${NATIVE_BUILD:?set it to a scratch folder}/env.sh"
cd $L
export JOBS=${JOBS:-5} JOB_MEMORY=${JOB_MEMORY:-2} WORK=$L/x86/work-$1
echo "start $(date -u +%FT%TZ)"
nice -n 15 upstream/rattle/reference/stage0/stage0.sh --unproved progs/$1/crates x86/$1.x86
echo "end $(date -u +%FT%TZ) rc=$?"
