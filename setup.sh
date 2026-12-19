#!/bin/sh
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# usage: ./setup.sh RATTLE_CHECKOUT
# Links a checkout of github.com/anthropics/rattle (commit 3237c149) as build/upstream and makes the project
# of the shared library in build/neutral. The checkout needs rattle/build/mounts, which Rattle's own
# bootstrap makes. Nothing is written into the checkout.
set -e
here=$(cd "$(dirname "$0")" && pwd); up=$(cd "$1" && pwd)
for d in antt/lib rattle/bootstrap/proof rattle/build/mounts/assembler; do
  [ -d "$up/$d" ] || { echo "error: $up/$d is missing" >&2; exit 1; }
done
mkdir -p "$here/build"; ln -sfn "$up" "$here/build/upstream"
sh "$here/neutral/tools/instantiate.sh" "$here/build/upstream/rattle" "$here/build/neutral"
