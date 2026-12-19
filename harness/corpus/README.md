# Collected corpus (Talos II, POWER9 rev 2.3, 2026-12-19 UTC)

The compressed traces are large and live outside this tree:

```
/path/to/build/rattle-harness/corpus/
  corpus-seed1.jsonl.zst   22,259,538 bytes  70,500 test records (122 MB uncompressed)
  corpus-seed2.jsonl.zst   22,269,202 bytes  70,499 test records
  list-seed{1,2}.tsv       id, word, mnemonic, text of every test
  selftest.jsonl           the self-test runs as trace records
```

A second copy is on the Talos II in `/path/on/talos/rattle-harness/out/`.
`SHA256SUMS` here covers the two `.zst` files.

Here:

- `selftest.log`       trampoline validation output
- `xcheck-seed*.txt`   binutils cross-check output (native binutils 2.44)
- `check-seed*.txt`    replay summary with record counts per instruction
- `mutation-seed1.txt` detection of deliberate interpreter errors

# AArch64 corpus (Apple M2 Mac mini, Linux guest under Apple Virtualization, 2026-12-19 UTC)

```
/path/to/build/rattle-harness/corpus-aarch64/
  corpus-seed1.jsonl.zst   22,877,011 bytes  78,738 test records (127 MB uncompressed)
  corpus-seed2.jsonl.zst   22,852,862 bytes  78,738 test records
  list-seed{1,2}.tsv       id, word, row name, text of every test
  selftest.jsonl           the self-test runs as trace records
  (and the evidence files below, without the prefix)
```

A second copy is in the VM in `~/rattle-harness/out/`. `aarch64-SHA256SUMS`
covers the two `.zst` files.

Here, with the prefix `aarch64-`:

- `selftest.log`                trampoline validation output
- `xcheck-seed*.txt`            binutils cross-check output (native binutils 2.46)
- `xcheck-negative-control.txt` the cross-check reporting a deliberately corrupted list
- `check-seed*.txt`             replay summary with record counts per table row
- `mutation-seed1.txt`          detection of 53 deliberate interpreter errors
- `repeat-seed1.txt`            a second run of seed 1 compared with the first
- `vcpu-repeat-seed1.txt`       seed 1 again, pinned to each guest vCPU in turn
