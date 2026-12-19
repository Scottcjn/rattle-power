#!/bin/bash
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# operators.sh [SEED [QEMU OPTION...]]: runs operators.py in a project beside the build for mips64.
# Needs the folder of scripts/env.sh, after scripts/setup.sh, llvm-mc-20, ld.lld and qemu-mips64el.
set -euo pipefail
here=$(dirname "$(realpath "$0")")
path=$PATH
source "$here/../../scripts/env.sh"
export PATH=$PATH:$path
cache_for mips64
W=$L/native/mips64/operators
mkdir -p "$W/src"
sed -e 's|"name": "RattleNative"|"name": "OperatorTests"|' \
    -e "s|\"mounts\": {|\"mounts\": { \"RattleNative\": \"$L/native/mips64/RattleNative\",|" \
    "$L/native/mips64/RattleNative/antt-project.json" > "$W/antt-project.json"
echo "pub mod Operators" > "$W/src/Lib.antt"
nice -n 10 python3 "$here/operators.py" "$W" "$@"
