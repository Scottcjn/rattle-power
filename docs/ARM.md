# Rattle on ARM (aarch64 Linux)

[Home](../README.md) · [POWER](POWER.md) · **ARM Linux** · [macOS](MACOS.md) · [MIPS](MIPS.md)

Rattle programs compile to native 64-bit ARM code and run on Linux. We tested them in an ARM64 Linux virtual
machine on an Apple M2. This page is about Linux. [macOS has its own page](MACOS.md).

- **Tested:** all 47 programs we tried gave the expected output, including all 26 of Rattle's `first_programs`.
- **The front end of Rattle's own compiler runs on ARM.** Its output matched the x86-64 version byte for byte
  on every input we tried, including its own source. It's about 40 to 70 times slower.
- **Proved in AnTT:** the compiler for Rattle's low-level command language, and one small function against
  Rattle's own `Implements`, using a patched copy of Rattle.
- **Compared with hardware:** our model of the ARM instructions, against a real M2.
- **Not proved:** whole programs, the runtime, threads and floating point.
- **Not finished:** the whole compiler running on ARM, and Rattle's optimising (O3) compiler.

| Start here | What it is |
|---|---|
| [`native-backend/`](../native-backend/README.md) | Builds real Rattle programs for ARM |
| [`a64-model/`](../a64-model/README.md) | The processor model, the compilers and their proofs |
| [`neutral/`](../neutral/README.md) | Proofs shared with the [POWER port](POWER.md) |
| [`harness/`](../harness/README.md) | Compares the model with a real processor |

Known gaps are in the [main README](../README.md#what-is-proved-tested-and-missing).
