# Rattle on POWER, ARM, MIPS and macOS

**[POWER (ppc64le)](docs/POWER.md)** · **[ARM Linux (aarch64)](docs/ARM.md)** · **[macOS (Apple silicon)](docs/MACOS.md)** ·
**[MIPS (mips64el)](docs/MIPS.md)** · [Summary for AI agents](llms.txt)

This is a port of [Rattle](https://github.com/anthropics/rattle), Anthropic's verified systems language, to 64-bit
little-endian POWER, ARM and MIPS Linux, and to macOS on Apple silicon.

> [!WARNING]
> Research code. Nothing here has had a security audit. Whole programs built with it are **tested, not proved**.
> Rattle itself is an unmaintained research preview. This project is independent of Anthropic.

## What works

- **The same Rattle programs run on all four targets.** We built 47 programs for each target from one set of sources. All of them gave the
  expected output, including all 26 of Rattle's `first_programs`. They cover `std`, the heap, threads, files and floating point.
- **The compilers for Rattle's low-level command language are proved on POWER and ARM.** The proofs are checked by
  AnTT, Rattle's own proof checker, against Rattle's own definitions.
- **Rattle's proof of its small backend can take another chip.** Four patches make the chip a parameter, and all
  51,459 declarations still check.

| Target | Where its programs ran | Expected output |
|---|---|---|
| POWER (ppc64le) | a real POWER9 (Talos II) | 38 of 38 |
| POWER (ppc64le) | under emulation (QEMU), the same 38 files and nine small tests | 47 of 47 |
| ARM Linux (aarch64) | a virtual machine on an Apple M2 | 47 of 47 |
| macOS (Apple silicon) | one Mac, an M2 with macOS 15.6 | 47 of 47 |
| MIPS (mips64el) | **under emulation only** (QEMU) | 47 of 47 |

## What is proved, tested and missing

| Part | POWER | ARM Linux | macOS | MIPS |
|---|---|---|---|---|
| Model of the processor | compared with a real POWER9 | compared with a real M2 | ARM's | none |
| Compiler for words and commands | proved | proved | ARM's, proved | not proved |
| Function frames and calls | proved in our model | proved in our model | ARM's model only | not proved |
| Rattle's own statement that code `Implements` a function | not done | proved for one small function, on a patched copy of Rattle | not done | not done |
| Whole programs, runtime, threads, floats | tested only | tested only | tested only, on one Mac | tested only, under emulation |
| The proved, optimising compiler (O3) | not ported | not ported | not ported | not ported |
| Rattle's compiler running on the chip itself | not done | the front end runs, and its output matches the x86-64 tool's byte for byte on the inputs we tried, including its own source. It is about 40 to 70 times slower. The rest is not done | not tried | not tried |

Known gaps:

- The ARM `Implements` result covers functions made only of simple statements: no calls, branches or loops. The
  worked example is `a.wrapping_add(b) ^ a`, with its MIR written by hand. We have not yet shown a starting
  state that meets the theorem's conditions.
  The example is still declared as an x86-64 program, because Rattle's own definitions require that. There is no
  theorem yet about linking or about a whole ARM program.
- The POWER theorems about running commands and simple statements now apply to real code, and a small worked
  example meets all their conditions. They assume that a program's code isn't overwritten while it runs. Nothing
  here proves that the loader or the kernel guarantees this.
- Those theorems borrow a Rattle record that says the target is x86-64 with 4 KiB pages. That isn't true of a
  POWER machine with 64 KiB pages, so this part of Rattle still needs changing.
- On POWER, the function prologue, the return and `Implements` aren't finished against Rattle's own definitions.
- The native backend uses the proved compilers for only part of each program. `native-backend/README.md` has
  the exact share.
- MIPS has only run under emulation, and nothing about it is proved.
- macOS was tested on one M2 with macOS 15.6.
- Network sockets, signals and starting other programs don't work on any target yet. A function that uses a missing
  system call stops the program. `native-backend/results/system-calls.txt` lists them.
- For 10 of the 47 programs (`files_more`, `floats`, `pages`, `churn`, `calls`, `kinds`, `atomics`, `hello_line`,
  `panic_unwrap`, `deep`), the expected output comes from our own x86-64 build of the same source. One more, `divz`,
  stops with a different signal than on x86-64, on purpose.

## Folders

| Folder | What it holds |
|---|---|
| `native-backend/` | The backend that builds real programs for all four targets |
| `ppc64-model/` | The POWER model, compiler, proofs and the patches to Rattle |
| `a64-model/` | The ARM model, compiler and proofs |
| `neutral/` | Proofs shared by POWER and ARM |
| `harness/` | The test program that compares the models with real processors |
| `patches/` | One small fix for AnTT |

The README in each folder is a detailed lab log. Later rounds correct earlier ones. Paths such as
`/path/to/build` stand for folders on our own machines, so some test scripts need editing before they run.

## Check the proofs

You need an x86-64 Linux machine, and a checkout of Rattle at commit
`3237c1496bb7566637d2bacf51c67d8c984d4e56` whose bootstrap has run (it makes `rattle/build/mounts` and the
`antt` program).

```sh
./setup.sh /path/to/rattle
ANTT=/path/to/antt ./check.sh
```

This covers the proofs that use an unmodified Rattle. The ARM `Implements` proofs need our patches. This makes
a patched copy in a scratch folder, leaves your checkout alone, and checks them:

```sh
A64_BUILD=/path/to/scratch ANTT_BIN=/folder/holding/antt sh a64-model/tools/rebase_slice.sh --no-cache
```

The POWER theorems that need the patches work the same way:

```sh
ANTT=/path/to/antt ./check-power-patched.sh /path/to/scratch
```

## Common questions

**Does Rattle run on ARM?** Yes, on 64-bit ARM Linux, with this port. See the [ARM page](docs/ARM.md).

**Does Rattle run on POWER?** Yes, on 64-bit little-endian Linux, with this port. We tested it on a POWER9. See
the [POWER page](docs/POWER.md).

**Does this run on macOS?** Yes, natively on Apple silicon. We tested one Mac, an M2 with macOS 15.6. See the
[macOS page](docs/MACOS.md).

**Does Rattle run on MIPS?** Under emulation, yes: 64-bit little-endian Linux programs run in QEMU. We haven't tried
real MIPS hardware. See the [MIPS page](docs/MIPS.md).

**Is the output formally verified?** Only in part. Whole programs are tested, not proved. See
[the table](#what-is-proved-tested-and-missing).

**Is this an Anthropic project?** No. It's an independent port by Elyan Labs.

## Licence

Our new work is GPL-3.0-or-later. Parts that come from Rattle stay under Apache-2.0. See
[LICENSING.md](LICENSING.md).

## Credits

Rattle and AnTT are by Anthropic. Thanks to RCS for the hardware loan and Integricloud for hosting.
Elyan Labs built this with AI agents doing much of the proof and code writing.
