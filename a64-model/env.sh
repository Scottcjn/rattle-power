# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Source this. antt is a copy of the binary built by the bootstrap agent (see README).
# A64_BUILD: the scratch folder (binary, caches, upstream copies), if it is not the usual one on the external drive.
export A64_BUILD=${A64_BUILD:?set it to a scratch folder}
export PATH=${ANTT_BIN:?set it to the folder that holds antt}:/usr/bin:/bin
export ANTT_CACHE_DIR=$A64_BUILD/antt-cache
export TERM=dumb
mkdir -p "$ANTT_CACHE_DIR"
