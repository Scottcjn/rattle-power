# Rattle on MIPS (64-bit little-endian Linux)

[Home](../README.md) · [POWER](POWER.md) · [ARM Linux](ARM.md) · [macOS](MACOS.md) · **MIPS**

Rattle programs compile to 64-bit little-endian MIPS code for Linux (the n64 ABI, also called mips64el). So far they've
only run **under emulation**, in QEMU. No MIPS hardware has run any of it.

- **Tested under emulation:** 47 programs gave the expected output, including all 26 of Rattle's `first_programs`.
- **Old processors:** the code uses only MIPS III instructions. A checker in this repository reads every instruction of
  each program to make sure.
- **Not proved:** anything. POWER and ARM have a proved compiler for Rattle's low-level command language. MIPS doesn't.
- **Not shown by emulation:** memory order between real processors, pipeline delays, alignment faults, and page sizes other
  than 4 KiB.
- **Not supported:** big-endian MIPS and 32-bit MIPS. Many routers are one or the other, so check yours first.

| Start here | What it is |
|---|---|
| [`native-backend/`](../native-backend/README.md) | Builds real Rattle programs for all four targets |
| [How the MIPS target works](../native-backend/notes/MIPS64.md) | Registers, system calls, what QEMU can't show, byte order, and what a Nintendo 64 would need |
