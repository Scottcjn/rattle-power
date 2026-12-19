#!/bin/bash
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# qemu-mips64el-run.sh first|nine FOLDER [QEMU OPTION...]: first-programs-run.sh and
# round3-nine-run.sh for executables of mips64, under qemu-mips64el on this machine. FOLDER holds
# NAME.bin, NAME.exp and, for the nine, NAME.st. The lines mean what they do there.
set -u
which=$1; cd "$2" || exit 1; shift 2
for b in *.bin; do n=${b%.bin}; runs=1; bad=0; arg=
 case $n in threads|generic_threads|shared_statics|locals) runs=20;; files|files_more) arg=d;; esac
 t0=$(date +%s.%N); i=0
 while [ $i -lt $runs ]; do i=$((i+1))
  if [ -n "$arg" ]; then rm -rf d; mkdir d; fi
  # A program that traps makes qemu trap too. Its report goes to qemu's own standard error, after the program's.
  { (ulimit -c 0; exec nice -n 10 timeout 600 qemu-mips64el "$@" ./$b $arg >$n.out 2>$n.err </dev/null); } 2>/dev/null; s=$?
  grep -av '^qemu: uncaught target signal' $n.err >$n.err2; mv $n.err2 $n.err
  cmp -s $n.out $n.exp && r=same || r=DIFF
  [ "$s" = "$(cat $n.st 2>/dev/null || echo $s)" ] && [ $r = same ] || bad=$((bad+1))
  if [ -n "$arg" ]; then rmdir d 2>/dev/null || r="$r,left-files"; fi
 done
 if [ "$which" = first ]; then echo "$n $s $r $(wc -c <$n.err)"
 else echo "$n $s($(cat $n.st)) $r $(wc -c <$n.err) $(echo "$(date +%s.%N) $t0" | awk '{printf "%.1f", $1-$2}') $bad/$runs"; fi
done
echo "emulated: $(qemu-mips64el --version | head -1) $* on $(uname -srm)"
