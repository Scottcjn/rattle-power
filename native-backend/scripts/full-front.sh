#!/bin/bash
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# full-front.sh NAME MAIN.rt [EXTRA_CRATE=ROOT,DEPS...]...: the FULL compiler's front end in place of stage 0.
#
# 1. full/listing (upstream's compiler/cli/listing with one lab change, built by the full compiler
#    build/rattle as an unproved build) takes the standard library's source and MAIN.rt to one file of MIR.
# 2. The same tool writes every item of that file as antt terms (`terms all`, the lab change).
# 3. Upstream's bootstrap/recheck/quote.awk, unmodified, turns that listing into modules Mir*, Indices.
# 4. Whole.antt is written as bootstrap/recheck/recheck.sh writes it: source_of limits indices main.
# The result, full/NAME/src, is what build-full.sh gives to this backend. Nothing is proved.
set -euo pipefail
source "$(dirname "$(realpath "$0")")/env.sh"
name=$1 main=$(realpath "$2"); shift 2
out=$L/full/$name tree=$L/full/tree/rattle library=core,os,access,heap,global,alloc,std
[ ! -e "$out" ] || [ -d "$out/src" ] || { echo "$out is something else than a program's folder" >&2; exit 1; }
rm -rf "$out"; mkdir -p "$out/src"
cd "$tree"; source "$L/full/crates.sh"
words=() folders=()
for crate in $(crates library/std); do
  words+=("$(name "$crate")=$(root "$crate")$(for below in $(dependencies "$crate"); do printf ,%s "$(name "$below")"; done)")
  folders+=("$(dirname "$(root "$crate")")")
done
mkdir -p "$L/full/apps/$name"; rm -rf "$L/full/apps/$name"/*; cp "$main" "$L/full/apps/$name/main.rt"
# The tool reads a tar of sources with the paths that its words name, so the program is linked into the tree copy.
ln -sfn "$L/full/apps/$name" "$tree/lab-app-$name"
words+=("$@" "app=lab-app-$name/main.rt,$library"); folders+=("lab-app-$name/")
ulimit -c 0
find -L "${folders[@]}" -name '*.rt' | tar c --format=ustar --dereference --hard-dereference -T - |
  "$L/full/listing" mir --threads 4 --library-crates $library "${words[@]}" > "$out/$name.mir"
rm "$tree/lab-app-$name"
cd "$out"
"$L/full/listing" terms all < "$name.mir" > listing
awk -v crates="$(grep -oE '^"Quoted-[0-9]+.code' listing | tr -d '"' | paste -sd' ')" \
  -v terms=RattleGenerated.Terms -f "$U/rattle/bootstrap/recheck/quote.awk" listing
rm -f src/Crates.antt statics crates
depth=$(od -An -tu4 -N4 --endian=little "$name.mir" | tr -d ' ')
mainid=$(od -An -tu8 -j4 -N8 --endian=little "$name.mir" | tr -d ' ')
cat > src/Whole.antt << END
from Build.Indices use value as indices
from Prim.Native.Nat use ℕ
from RattleLanguage.Limits use CompilationConfig
from RattleMini.Index use source_of
from RattleMini.Source use Source
abbrev pub limits : CompilationConfig
limits = record { max_type_depth = $depth }
abbrev pub main : ℕ
main = $mainid
abbrev pub value : Source
value = source_of limits indices main
END
printf 'pub mod %s\n' Indices Whole >> src/Lib.antt
rm listing
echo "$name: $(ls src/Mir*.antt | wc -l) modules of MIR, $(du -sh src | cut -f1), main $mainid, type depth $depth"
