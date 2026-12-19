#!/bin/sh
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Collect the aarch64 corpus on the machine under test (Linux).  Run from
# the harness directory after `make`.
#   usage: tools/collect-aarch64.sh OUTDIR "NOTE" [SEED ...]
# NOTE goes into every header record: say what the machine is and whether a
# hypervisor sits between the instructions and the processor.
# Environment: HX_NICE (default 10).
# Per seed: test list, binutils cross-check, corpus, replay summary; then the
# corpus is compressed (zstd -19) and checksummed.  The mutation check and a
# repeat run are done once, on the first seed.
set -eu
out=${1:?usage: collect-aarch64.sh OUTDIR NOTE [SEED ...]}; note=${2:?NOTE missing}; shift 2
[ $# -gt 0 ] || set -- 1 2
n=${HX_NICE:-10}
run() { nice -n "$n" "$@"; }
mkdir -p "$out"
run ./build/hx --selftest --note "$note" --out "$out/selftest.jsonl" 2> "$out/selftest.log" || { cat "$out/selftest.log"; exit 1; }
tail -1 "$out/selftest.log"
first=$1
for seed in "$@"; do
    run ./build/hx --seed "$seed" --list > "$out/list-seed$seed.tsv"
    run python3 tools/xcheck_aarch64.py "$out/list-seed$seed.tsv" "$out/xcheck-work" > "$out/xcheck-seed$seed.txt" || { cat "$out/xcheck-seed$seed.txt"; exit 1; }
    tail -2 "$out/xcheck-seed$seed.txt"
    run ./build/hx --seed "$seed" --note "$note" --out "$out/corpus-seed$seed.jsonl"
    run python3 ref/check.py "$out/corpus-seed$seed.jsonl" --summary "$out/check-seed$seed.txt" > "$out/check-seed$seed.full.txt" || echo "check.py reported problems for seed $seed (see check-seed$seed.full.txt)"
    grep -E '^(TOTAL|problems)' "$out/check-seed$seed.txt"
    if [ "$seed" = "$first" ]; then
        run python3 tools/mutation_check.py "$out/corpus-seed$seed.jsonl" > "$out/mutation-seed$seed.txt" || echo "mutation check: a mutation was not detected"
        tail -1 "$out/mutation-seed$seed.txt"
        # determinism: a second run must differ only in the header record
        run ./build/hx --seed "$seed" --note "$note (repeat)" --out "$out/repeat.jsonl"
        tail -n +2 "$out/repeat.jsonl" > "$out/repeat.tail"
        if tail -n +2 "$out/corpus-seed$seed.jsonl" | cmp -s - "$out/repeat.tail"; then
            echo "repeat run of seed $seed: every record after the header is byte-identical" | tee "$out/repeat-seed$seed.txt"
        else
            echo "repeat run of seed $seed: RECORDS DIFFER" | tee "$out/repeat-seed$seed.txt"
        fi
        rm -f "$out/repeat.jsonl" "$out/repeat.tail"
    fi
    run zstd -q -19 -T4 -f --rm "$out/corpus-seed$seed.jsonl" -o "$out/corpus-seed$seed.jsonl.zst"
done
rm -rf "$out/xcheck-work"
( cd "$out" && sha256sum corpus-seed*.jsonl.zst > SHA256SUMS && cat SHA256SUMS )
