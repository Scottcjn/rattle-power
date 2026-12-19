#!/bin/bash
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# front-pack.sh OUT NAME=MAIN.rt...: packs, for each program, exactly what full-front.sh gives to `listing mir`:
# OUT/NAME.tar (the sources) and OUT/NAME.words (the arguments, one a line), so that the same input can be
# given to the x86-64 tool and to the tool built for another processor. Then runs the x86-64 tool: OUT/NAME.x86.mir.
set -euo pipefail
source "$(dirname "$(realpath "$0")")/env.sh"
out=$(realpath "$1"); shift
tree=$L/full/tree/rattle library=core,os,access,heap,global,alloc,std
cd "$tree"; source "$L/full/crates.sh"
for word in "$@"; do
  n=${word%%=*} main=$(realpath "${word#*=}")
  words=() folders=()
  for crate in $(crates library/std); do
    words+=("$(name "$crate")=$(root "$crate")$(for below in $(dependencies "$crate"); do printf ,%s "$(name "$below")"; done)")
    folders+=("$(dirname "$(root "$crate")")")
  done
  mkdir -p "$out/src-$n"; cp "$main" "$out/src-$n/main.rt"
  ln -sfn "$out/src-$n" "$tree/lab-app-$n"
  words+=("app=lab-app-$n/main.rt,$library"); folders+=("lab-app-$n/")
  find -L "${folders[@]}" -name '*.rt' | sort | tar c --format=ustar --dereference --hard-dereference --mtime=@0 --owner=0 --group=0 -T - > "$out/$n.tar"
  rm "$tree/lab-app-$n"
  printf '%s\n' mir --threads 4 --library-crates $library "${words[@]}" > "$out/$n.words"
  mapfile -t a < "$out/$n.words"
  /usr/bin/time -f "$n x86-64: %e s, %U user, %M KB" "$L/full/listing" "${a[@]}" < "$out/$n.tar" > "$out/$n.x86.mir"
done
