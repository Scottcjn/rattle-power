#!/bin/sh
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Collect the corpus on the POWER machine.  Run from the harness directory
# after `make`.   usage: tools/collect.sh OUTDIR [SEED ...]
# Environment: HX_CPUS (taskset list, default 0-28), HX_NICE (default 10).
set -eu
out=${1:?usage: collect.sh OUTDIR [SEED ...]}; shift
[ $# -gt 0 ] || set -- 1 2
cpus=${HX_CPUS:-0-28}; n=${HX_NICE:-10}
run() { nice -n "$n" taskset -c "$cpus" "$@"; }
mkdir -p "$out"
run ./build/hx --selftest --out "$out/selftest.jsonl" 2> "$out/selftest.log" || { cat "$out/selftest.log"; exit 1; }
tail -1 "$out/selftest.log"
for seed in "$@"; do
    run ./build/hx --seed "$seed" --list > "$out/list-seed$seed.tsv"
    run ./build/hx --seed "$seed" --note "milestone-1 corpus" --out "$out/corpus-seed$seed.jsonl"
    run zstd -q -19 -T4 -f --rm "$out/corpus-seed$seed.jsonl" -o "$out/corpus-seed$seed.jsonl.zst"
done
( cd "$out" && sha256sum corpus-seed*.jsonl.zst > SHA256SUMS && cat SHA256SUMS )
