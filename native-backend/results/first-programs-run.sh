#!/bin/sh
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# one at a time; prints: name status same|DIFF stderr-bytes
cd "$(dirname "$0")/fp26"
for b in *.bin; do n=${b%.bin}; chmod +x $b
 nice -n 10 timeout 60 ./$b >$n.out 2>$n.err </dev/null; s=$?
 cmp -s $n.out $n.exp && r=same || r=DIFF
 echo "$n $s $r $(wc -c <$n.err)"
done; uname -srm
