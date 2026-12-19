#!/bin/sh
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# run-set.sh FOLDER [EMULATOR [OPTION...]]: runs each program of FOLDER, one at a time, the same way on every
# target. FOLDER holds NAME.bin as the backend wrote it, NAME.exp (the standard output to expect), NAME.st (the
# status) and, for a program that wants an empty directory as its argument, NAME.dir. It has to leave that empty.
# The programs whose threads race run 20 times. On macOS each is first signed ad hoc, which needs no account.
# Prints: name status(expected) same|DIFF stderr-bytes stderr-checksum runs-that-differed/runs
# results/four-targets.py makes one table of this for several targets.
cd "$1" || exit 1
shift
TMPDIR=$PWD; export TMPDIR; ulimit -c 0
system=$(uname -s)
for b in *.bin; do n=${b%.bin}; chmod +x "$b"; runs=1; bad=0; i=0; all=same
 if [ "$system" = Darwin ]; then
  codesign -f -s - -i "$n" "$b" 2>/dev/null && codesign -v "$b" || { echo "$n NOT-SIGNED"; continue; }
 fi
 case $n in threads|generic_threads|shared_statics|locals) runs=20;; esac
 want=$(cat "$n.st")
 while [ $i -lt $runs ]; do i=$((i+1)); r=same; arg=
  [ -e "$n.dir" ] && { arg=d; mkdir d || exit 1; }
  # A program that traps makes qemu trap too, and the shell then says so on its own standard error.
  { "$@" "./$b" $arg >"$n.out" 2>"$n.err" </dev/null; s=$?; } 2>/dev/null
  # qemu, or a shell such as dash, reports a trap on the program's standard error, after what the program wrote.
  grep -avE '^(qemu: uncaught target signal.*|(Illegal instruction|Trace/breakpoint trap)( [(]core dumped[)])?)$' "$n.err" >"$n.err2"; mv "$n.err2" "$n.err"
  cmp -s "$n.out" "$n.exp" || r=DIFF
  [ -z "$arg" ] || rmdir d || { r=LEFT; rm -r ./d; }
  [ $s = "$want" ] && [ $r = same ] || { bad=$((bad+1)); all=$r; }
 done
 echo "$n $s($want) $all $(wc -c <"$n.err" | tr -d ' ') $(cksum <"$n.err" | cut -d' ' -f1) $bad/$runs"
done
[ "$system" = Darwin ] && echo "# macOS $(sw_vers -productVersion)"
[ $# = 0 ] || echo "# under emulation: $("$1" --version | head -1)"
echo "# $(uname -srm)"
