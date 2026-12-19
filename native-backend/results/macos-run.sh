#!/bin/sh
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# On the Mac, in a folder with NAME.bin (unsigned, as the backend wrote it), NAME.st (the status to
# expect) and NAME.exp (the stdout): signs each program ad hoc and runs it natively, one at a time.
# The thread programs run 20 times. Prints: name status(expected) same|DIFF stderr-bytes
# runs-that-differed/runs
# A program with a file NAME.dir gets a new empty directory `d` as its argument and has to leave it empty.
cd "$(dirname "$0")/m" || exit 1
TMPDIR=$PWD; export TMPDIR
for b in *.bin; do n=${b%.bin}; chmod +x "$b"; runs=1; bad=0
 codesign -f -s - -i "$n" "$b" 2>/dev/null && codesign -v "$b" || { echo "$n NOT SIGNED"; continue; }
 case $n in threads|generic_threads|shared_statics|locals) runs=20;; esac
 want=$(cat "$n.st"); i=0
 while [ $i -lt $runs ]; do i=$((i+1))
  arg=; [ -e "$n.dir" ] && { arg=d; mkdir d || exit 1; }
  ./"$b" $arg >"$n.out" 2>"$n.err" </dev/null; s=$?
  cmp -s "$n.out" "$n.exp" && r=same || r=DIFF
  [ -z "$arg" ] || rmdir d || { r=LEFT; rm -r ./d; }
  [ $s = "$want" ] && [ $r = same ] || bad=$((bad+1))
 done
 echo "$n $s($want) $r $(wc -c <"$n.err" | tr -d ' ') $bad/$runs"
done
sw_vers -productVersion; uname -srm
