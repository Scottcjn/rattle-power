#!/bin/bash
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# setup-macos.sh: makes the macOS project, $L/native/m64/RattleNative. setup.sh runs it after it has
# made the Linux ones, which this doesn't touch.
#
# The project has src/ (shared), the instructions of targets/a64, and targets/m64. The Linux
# runtime and its table of numbers are there too, under other names, since the macOS runtime uses
# parts of the former.
set -euo pipefail
source "$(dirname "$(realpath "$0")")/env.sh"
S=$L/native/siblings P=$L/native/m64/RattleNative
[ -d "$S/a64" ] && [ -x "$L/native/scripts/assemble-native.sh" ] ||
  { echo "error: run setup.sh, which runs this" >&2; exit 1; }
rm -rf "$P"; mkdir -p "$P/src" "$L/native/m64/scripts"
cp "$N"/src/*.antt "$P/src/"
cp "$N/targets/a64/"*.antt "$P/src/"
mv "$P/src/Numbers.antt" "$P/src/LinuxNumbers.antt"
sed 's/^from RattleNative\.Numbers use/from RattleNative.LinuxNumbers use/' "$P/src/Runtime.antt" > "$P/src/LinuxRuntime.antt"
grep -q '^from RattleNative.LinuxNumbers use' "$P/src/LinuxRuntime.antt"
sed -i 's/^pub mod Abi$/pub mod LinuxNumbers\npub mod Abi/; s/^pub mod Runtime$/pub mod LinuxRuntime\npub mod Runtime/' "$P/src/Lib.antt"
python3 "$N/derive/derive.py" "$U/rattle/bootstrap/backend/src" "$U/rattle/bootstrap" "$P/src" "$L/native/m64/scripts"
python3 "$N/derive/m64.py" "$P/src"
cp "$N/targets/m64/"*.antt "$P/src/"
cp "$N/targets/m64/Linker/"*.antt "$P/src/Linker/"
sed -e "s|\"name\": \"RattleMini\"|\"name\": \"RattleNative\"|" \
    -e "s|\"\\.\\./\\.\\./|\"$U/rattle/|g" \
    -e "s|\"mounts\": {|\"mounts\": { \"A64\": \"$S/a64\", \"RattleMini\": \"$U/rattle/bootstrap/backend\",|" \
    "$U/rattle/bootstrap/backend/antt-project.json" > "$P/antt-project.json"
cmp "$L/native/scripts/assemble-native.sh" "$L/native/m64/scripts/assemble-native.sh"
echo "project is in $P"
