#!/bin/bash
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# usage: make_pub.sh RATTLE_DIR
# Makes public the private helpers of upstream's bootstrap proof that a function layer for
# another processor needs by name (round 8; asked for by the A64 side). One word per line.
set -e
src=$1/bootstrap/proof/src
sed -i -E 's/^(has_room_if :)/pub \1/; s/^(  )(overflows :|overflow_is_low :)/\1pub \2/; s/^(    )(unless_fault :|past_tables :|begins :)/\1pub \2/' "$src/Control/Entering.antt"
sed -i -E 's/^(    )abbrev (IsRunning :)/\1abbrev pub \2/; s/^(    )(progresses :|forgets :)/\1pub \2/' "$src/Functions.antt"
grep -c "pub has_room_if :\|pub overflows :\|pub overflow_is_low :\|pub unless_fault :\|pub past_tables :\|pub begins :" "$src/Control/Entering.antt"
grep -c "abbrev pub IsRunning :\|pub progresses :\|pub forgets :" "$src/Functions.antt"
