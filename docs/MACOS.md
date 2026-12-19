# Rattle on macOS (Apple silicon)

[Home](../README.md) · [POWER](POWER.md) · [ARM Linux](ARM.md) · **macOS** · [MIPS](MIPS.md)

Rattle programs compile to native Mach-O programs for macOS on Apple silicon (arm64). They run directly on the Mac, with
no Linux and no virtual machine. We tested them on one Mac: an M2 with macOS 15.6.

- **Tested:** 47 programs gave the expected output, including all 26 of Rattle's `first_programs`. They cover `std`,
  the heap, threads, files and folders, clocks and floating point.
- **Proved in AnTT:** the same part as on ARM Linux, whose code generator this shares: the compiler for Rattle's low-level
  command language. Nothing about macOS itself is proved.
- **Not proved:** whole programs, the runtime, threads, floating point, the Mach-O file.
- **Doesn't work yet:** network sockets, setting a file's times, pipes, signals, starting other programs. A function that uses
  one of these stops the program.
- **Needs:** macOS 14.4 or later. We've only tried 15.6, and no Mac but the M2. Intel Macs aren't supported.

You build on x86-64 Linux, then copy the program to the Mac and sign it there with `codesign -s - PROGRAM`. That's a local,
ad-hoc signature, and needs no Apple account.

| Start here | What it is |
|---|---|
| [`native-backend/`](../native-backend/README.md) | Builds real Rattle programs for all four targets |
| [How the macOS target works](../native-backend/notes/MACOS.md) | Mach-O, libSystem, and what differs from Linux |
| [`a64-model/`](../a64-model/README.md) | The ARM processor model, the compilers and their proofs |
