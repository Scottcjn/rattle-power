# Rattle on POWER (ppc64le Linux)

[Home](../README.md) · **POWER** · [ARM Linux](ARM.md) · [macOS](MACOS.md) · [MIPS](MIPS.md)

Rattle programs compile to native 64-bit little-endian POWER code and run on Linux. We tested them on a real
POWER9, a Raptor Talos II running Debian with 64 KiB pages.

- **Tested:** all 38 programs we ran on the POWER9 gave the expected output, including all 26 of Rattle's
  `first_programs`. Nine more small tests passed there in an earlier build. Today's build of those nine has only run
  under emulation (QEMU), where all 47 passed.
- **Proved in AnTT:** the compiler for Rattle's low-level command language, against Rattle's own definitions.
- **Compared with hardware:** our model of the POWER instructions, against a real POWER9.
- **Not proved:** whole programs, the runtime, threads and floating point.
- **Not ported:** Rattle's optimising (O3) compiler.

| Start here | What it is |
|---|---|
| [`native-backend/`](../native-backend/README.md) | Builds real Rattle programs for POWER |
| [`ppc64-model/`](../ppc64-model/README.md) | The processor model, the compilers and their proofs |
| [`neutral/`](../neutral/README.md) | Proofs shared with the [ARM port](ARM.md) |
| [`harness/`](../harness/README.md) | Compares the model with a real processor |

We have only run programs on a POWER9. Big-endian POWER isn't supported. Known gaps are in the
[main README](../README.md#what-is-proved-tested-and-missing).
