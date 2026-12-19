#!/bin/sh
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Like first-programs-run.sh, for the other round-3 programs; one at a time, on the machine itself.
# NAME.st holds the status to expect, NAME.exp the stdout. files and files_more get a fresh
# directory as their argument. Each of the thread programs runs 20 times, to give a race a chance.
# prints: name status(expected) same|DIFF stderr-bytes seconds runs-that-differed/runs
cd "$(dirname "$0")/n9" || exit 1
for b in *.bin; do n=${b%.bin}; chmod +x $b; runs=1; bad=0; arg=
 case $n in threads|generic_threads|shared_statics|locals) runs=20;; files|files_more) arg=d;; esac
 want=$(cat $n.st); t0=$(date +%s.%N); i=0
 while [ $i -lt $runs ]; do i=$((i+1))
  if [ -n "$arg" ]; then rm -rf d; mkdir d; fi
  nice -n 10 timeout 180 ./$b $arg >$n.out 2>$n.err </dev/null; s=$?
  cmp -s $n.out $n.exp && r=same || r=DIFF
  [ $s = $want ] && [ $r = same ] || bad=$((bad+1))
  if [ -n "$arg" ]; then rmdir d 2>/dev/null || r="$r,left-files"; fi
 done
 echo "$n $s($want) $r $(wc -c <$n.err) $(echo "$(date +%s.%N) $t0" | awk '{printf "%.1f", $1-$2}') $bad/$runs"
done; uname -srm
