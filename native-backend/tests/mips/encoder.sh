#!/bin/bash
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# encoder.sh [SEED [COUNT]]: runs encoder.py in a project beside the build for mips64. Needs the
# folder of scripts/env.sh, after scripts/setup.sh, and llvm-mc-20.
set -euo pipefail
here=$(dirname "$(realpath "$0")")
source "$here/../../scripts/env.sh"
cache_for mips64
W=$L/native/mips64/encoder
mkdir -p "$W/src"
sed -e 's|"name": "RattleNative"|"name": "Encoder"|' \
    -e "s|\"mounts\": {|\"mounts\": { \"RattleNative\": \"$L/native/mips64/RattleNative\",|" \
    "$L/native/mips64/RattleNative/antt-project.json" > "$W/antt-project.json"
echo "pub mod Encoded" > "$W/src/Lib.antt"
nice -n 10 python3 "$here/encoder.py" "$W" "$@"
