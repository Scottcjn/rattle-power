#!/bin/bash
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# build-full.sh TARGET NAME: compiles full/NAME/src (the full front end's MIR, see full-front.sh)
# for TARGET (p64, a64, mips64, m64 for macOS, or x86 for upstream's own unmodified bootstrap backend as
# the baseline).
# OUT_SUFFIX, if it is set, goes after NAME in the output's name, so that an older file stays.
set -euo pipefail
source "$(dirname "$(realpath "$0")")/env.sh"
target=$1 name=$2
from=$L/full/$name/src
export JOBS=${JOBS:-4} JOB_MEMORY=${JOB_MEMORY:-2}
r=$U/rattle
if [ "$target" = x86 ]; then
  cache_for x86full; W=$L/full/$name/work-x86 out=$L/full/$name/$name.x86
else
  cache_for $target; W=$L/native/$target/fwork-$name out=$L/native/$target/full-$name${OUT_SUFFIX:-}.$target
fi
rm -rf "$W"; mkdir -p "$W"; cp -r "$from" "$W/src"; cd "$W"
python3 - "$r" "$target" "$L" > antt-project.json << 'END'
import json, os, sys
r, target, L = sys.argv[1:]
mounts = {}
def take(folder):
    d = json.load(open(folder + '/antt-project.json'))
    mounts[d['name']] = folder
    for k, v in d['mounts'].items():
        mounts[k] = os.path.realpath(os.path.join(folder, v))
take(r + '/logic/generated')
take(r + '/bootstrap/proof')
if target != 'x86':
    take(r + '/reference/stage0')
    take(L + '/native/' + target + '/RattleNative')
print(json.dumps({'name': 'Build', 'src': 'src', 'mounts': mounts, 'native-extensions': ['nat', 'char', 'string']}, indent=1))
END
echo "start $(date -u +%FT%TZ) $target $name"
# The modules of MIR are checked once, by at most JOBS jobs, before the steps that read them.
nice -n 15 "$ANTT" check -j "$JOBS" --step-limit 400000000000 --memory-limit 256GiB src/Whole.antt > mir.log 2>&1 || { tail -20 mir.log; exit 1; }
tail -1 mir.log
echo "mir checked $(date -u +%FT%TZ)"
if [ "$target" = x86 ]; then
  nice -n 15 "$r/bootstrap/assemble.sh" "$out"
else
  nice -n 15 "$L/native/scripts/assemble-native.sh" "$out"
fi
echo "end $(date -u +%FT%TZ) rc=$?"
ls -l "$out"
