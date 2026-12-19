#!/bin/bash
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# front-run.sh NAME [THREADS]: on the target, in the folder with listing.a64, NAME.tar and NAME.words (front-pack.sh
# makes the last two): runs the native front end on them, the MIR to NAME.native.mir, with its time and memory.
set -u
cd "$(dirname "$(realpath "$0")")" || exit 1
ulimit -c 0
mapfile -t a < "$1.words" || exit 1
[ $# -lt 2 ] || a[2]=$2
start=$(date +%s%N) peak=0
timeout 1500 ./listing.a64 "${a[@]}" < "$1.tar" > "$1.native.mir" 2> "$1.err" &
job=$!
while kill -0 $job 2> /dev/null; do
  child=$(pgrep -P $job | head -1)
  now=$(awk '/^VmHWM/ {print $2}' "/proc/${child:-0}/status" 2> /dev/null)
  [ "${now:-0}" -gt $peak ] && peak=$now
  sleep 0.2
done
wait $job; status=$?
echo "$(uname -srm) $1 threads=${a[2]} status=$status $((($(date +%s%N) - start) / 1000000)) ms, peak $peak KB"
head -c 2000 "$1.err"
ls -l "$1.native.mir"; sha256sum "$1.native.mir"
