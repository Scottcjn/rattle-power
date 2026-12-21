# Provenance of every file here

Upstream is Rattle at commit 3237c1496bb7566637d2bacf51c67d8c984d4e56 (Apache-2.0, "Copyright
2026 Anthropic PBC" notices). No upstream file is modified in place: the checkout was only read,
and the working copy under `/path/to/build/rattle-native-backend/upstream/`
is an `rsync` of it without `.git`, `rattle/build` and images. (Upstream's own `generate.sh`
scripts, run by upstream's `stage0.sh`, wrote `rattle/build/{mounts,x86-model,call-table}` inside
that copy.)

There are four targets: `p64` (ppc64le Linux), `a64` (aarch64 Linux), `mips64` (little-endian MIPS Linux) and `m64` (macOS on
Apple silicon). Sections A to D are about the parts that they share and about POWER and ARM; what was added for MIPS is at
the end of A, and macOS's files are in E.

Nothing here was taken from the Power ISA, Arm or MIPS specification texts, from QEMU, Linux, binutils, Sail,
CompCert, LLVM or GCC, or from another port of Rattle. Instruction encodings come from the lab's own sibling
projects (below); the few written here (`targets/a64/Machine.antt`: load/store with offset,
STR/LDR at SP, BLR/BR/RET, BRK, UDF, ADR, B, CBZ, SVC, and for atomics LDAR, LDAXR, STLXR, CBNZ,
ADD, EOR, DMB; `targets/p64/Machine.antt`: the trap word, `bns`, `neg`, and for atomics `sync`,
`lbarx`/`lharx`/`lwarx`/`ldarx`, `stbcx.`/`sthcx.`/`stwcx.`/`stdcx.`, `add`, `cmpd`, `bne`) were
written from memory of the public instruction formats and checked only by running them.

Additional encodings in `targets/a64/Machine.antt` for both precisions:
FNEG, FABS, BFXIL, FMADD and FMOV from X3 to D2 or W3 to S2. I assembled the
mnemonics with GNU `as` and compared the words with `objdump -d` on AArch64 Linux.
BFXIL inserts the low 63 or 31 bits and preserves the sign in the destination.

Linux's system-call numbers (`src/Numbers.antt` and the numbers in
`src/Runtime.antt`) are facts read from installed header files
(`/usr/include/asm-generic/unistd.h` for aarch64, the `powerpc64le-linux-gnu` cross
headers' `asm/unistd_64.h`, and for MIPS the crate `linux-raw-sys`, which is made from the kernel's headers); no text of those
files is copied. `tests/abi/calls.py` compares the whole table with them. The numbers 6 (`AT_PAGESZ`), 3
(`RLIMIT_STACK`), 13 (`SIGPIPE`), the `mmap` and `futex` flag values and the error number 22 are
from memory, the same as upstream's x86-64 listing uses.

## A. Original lab work (GPL-3.0-or-later)

| file | notes |
|---|---|
| `targets/p64/Machine.antt`, `targets/a64/Machine.antt` | new |
| `targets/p64/Sound.antt`, `targets/a64/Sound.antt` | new (proofs) |
| `src/Base.antt`, `src/Numbers.antt`, `src/Stats.antt`, `src/Lib.antt` | new (`src/Absent.antt` of rounds 1 and 2 is gone; `src/Floats.antt`, in B, took its place in round 3). `Numbers` uses upstream's names for system calls (they are Linux's) |
| `patches/*.patch`, `patches/README.md` | new: the lab's proposed changes to upstream. As diffs they quote lines of upstream's Apache-2.0 files; patch 0001 changes a file that upstream keeps under `third_party/minirust` (`LICENSE-APACHE` and `LICENSE-MIT` there) |
| `src/Risc.antt` | new. Two short definitions follow upstream's `Commands.antt` in name and shape: `jump_over` (3 lines) and the `branch` clause of `command_code`. If that matters for licensing, treat this file like group B |
| `derive/derive.py`, `scripts/*.sh`, `scripts/env.sh` | new |
| `notes/PIPELINE.md`, `README.md`, `PROVENANCE.md` | new |
| `tests/lab/*.rt` | new (control programs: `deep`, `divz`, `oob`, `neg-main`, `panic_explicit`, `panic_slice`, `panic_unwrap`, `panic_std`, `atomics`, `hello_line`, `print_number`) |
| the harness `main` that `scripts/make-suite.sh` writes | new |

Added in round 3 (2026-12-19), all new lab work: `src/Abi.antt`; `scripts/full-front.sh`,
`scripts/build-full.sh`; `tests/abi/abi_values.c`, `tests/abi/abi_behaviour.c` and the `.txt`
files that they printed (the C files include only the kernel's and the C library's headers and
copy nothing from them; the numbers in `src/Abi.antt` and `src/Numbers.antt` are facts of Linux's
interface, first written from memory and then compared with those headers and with the kernel's
behaviour); `tests/signals/sigload.c`; `tests/addresses/low.c` and the two `.txt` files that it printed;
`tests/lab/pages.rt`, `churn.rt`, `files_more.rt`, `floats.rt`;
`notes/FULL-COMPILER.md`, `notes/SELF-HOSTING.md`, `notes/CONVENTIONS.md` (its table of the
proof siblings' convention restates facts read in `a64-model/README.md`; no text copied);
`patches/INDEX.md` (it names the siblings' patch files and does not contain them); `patches/0005-*.patch` (a diff, so it quotes
lines of upstream's files; the new file in it, `library/std/src/fs/target.rt`, is lab text and
carries no header yet, which upstream's tree would need before it could be offered).

The additional regression programs `tests/lab/arm_float.rt` and `tests/lab/affinity.rt`
are original tests under GPL-3.0-or-later.

Added when MIPS and macOS were merged (2026-12-19), all new lab work, GPL-3.0-or-later: `tests/abi/calls.py` (it reads upstream's table
of calls and Linux's headers when it runs, and contains neither), `results/run-set.sh`, `results/four-targets.py`,
`results/four-targets.txt`, `results/entries.txt`, `results/merge-identity.txt`, `results/system-calls.txt`, `results/nocache-check.txt`.

Added for 64-bit MIPS (2026-12-19), all new lab work, GPL-3.0-or-later: `targets/mips64/*.antt`,
`src/Order.antt`, `tests/mips/*`, `results/qemu-mips64el-run.sh`, `notes/MIPS64.md`. The instruction
encodings were written from memory of the public formats and then compared with LLVM 20's assembler, held to
MIPS III (`tests/mips/encoder.sh`); no text of a manual, of LLVM, of GCC or of another port of Rattle was used.
The n64 system-call numbers, error numbers, open and `mmap` flags, and the layouts of `struct stat`,
`struct sigaction` and the signal set are facts of Linux's interface, compared with the crates
`linux-raw-sys` 0.12.1 (generated from the kernel's user headers) and `libc` 0.2.191; no text of
either is copied. The findings on byte order in the note are readings of upstream, with file references.

## B. Derived from upstream's Apache-2.0 text (upstream's notice kept, change notice added)

| file | derived from | how |
|---|---|---|
| `src/Calls.antt` | `rattle/bootstrap/backend/src/Statements/Calls.antt` | by hand: structure, names and comments kept; every emitted instruction sequence rewritten |
| `src/Runtime.antt` | `rattle/bootstrap/backend/src/Runtime.antt`, and the behaviour of `rattle/compiler/backend/runtime` as listed in `build/mounts/listing/src/{Launch,Routines}.antt` | by hand: five small definitions kept (`reserve`, `table_space`, `definition`, `defines`, `are_distinct`). `Start` and the routines do, step for step, what upstream's x86-64 listing does (the order of the steps, the constants 9216, 4096, 4112, 128 and 23_437_993_394_858, the layout of the bounds static and of `Settings`), written as this backend's words and instructions; no line of the listing is copied, and the comments are new |
| `src/Floats.antt` | `rattle/bootstrap/backend/src/Statements/Floats.antt` | by hand, round 3: the interface (`float_code`), the cases and their order kept; the instructions are `Machine`'s words, which the GNU assembler made from mnemonics that I wrote (facts of the instruction sets; no text of a specification or of another project copied); added beyond upstream's cases: integer to float, float to integer, square root, rounding to a whole number. Upstream's notice kept, change note added |
| `src/Atomics.antt` | `rattle/bootstrap/backend/src/Statements/Atomics.antt` | by hand: the names, types and shape of `atomic_width`, `at_pointer`, `load_code`, `update_code`, `exchange_code`, `fetch_code`; every instruction new |
| `derived/src/Control.antt` | `…/backend/src/Control.antt` | `derive.py`: import lines only |
| `derived/src/Data.antt` | `…/backend/src/Data.antt` | `derive.py`: imports; the digits of a number in the target's byte order |
| `derived/src/Program.antt` | `…/backend/src/Program.antt` | `derive.py`: imports; the runtime takes the places and the pointer list's size |
| `derived/src/Linker.antt` | `…/backend/src/Linker.antt` | `derive.py`: imports; `8 * 4096` → `8 * 65536` |
| `derived/src/Linker/Directory.antt` | `…/backend/src/Linker/Directory.antt` | `derive.py`: 4096 → 65536 (7 places) |
| `derived/src/Linker/Header.antt` | `…/backend/src/Linker/Header.antt` | `derive.py`: imports; `e_machine`, `e_flags`; alignment and header size 65536; numbers in the target's byte order |
| `derived/src/Linker/Slots.antt` | same name upstream | `derive.py`: import lines; numbers in the target's byte order |
| `derived/src/Linker/Quick.antt` | same name upstream | `derive.py`: import lines only |
| `derived/src/Survey.antt` | `…/backend/src/Survey.antt` | `derive.py`: imports; the call of `runtime_definitions` |
| `derived/scripts/assemble-native.sh` | `rattle/bootstrap/assemble.sh` | `derive.py`: pages 65536; the two theorem checks removed; `modules.sh` found through `UPSTREAM_BOOTSTRAP` |
| `tests/machine_integers.rt` | `rattle/reference/tests/programs/operators/machine.rt` | by hand: the floating-point answers removed; notice kept, change notice added |
| `tests/rpn_wrapped.rt`, `tests/bank_wrapped.rt` | `rattle/tests/first_programs/{rpn,bank}/src/main.rt` | by script: `main` renamed `run`, a new `main` appended that calls it and returns a number; notice kept, change notice added. (`bank_wrapped` does not build with the reference front end; kept as the evidence) |
| `tools/listing-all/main.rt` | `rattle/compiler/cli/listing/src/main.rt` | by hand, round 3: `file` and `terms` take `all` in place of a file of crate names (9 lines in `cut`). Upstream's notice kept, "Modified by Elyan Labs, 2026-12-19" added. The built tool is `…/rattle-native-backend/full/listing`. |
| `derived/scripts/imports` | `rattle/bootstrap/imports` (no notice of its own upstream) | `derive.py`: four import lines |

`derived/` is a copy for reading of what `derive.py` writes into the build area; `derive.py` is
the source. It stops if upstream's text no longer matches a replacement exactly.

## C. Copied unchanged

| what | from |
|---|---|
| `…/rattle-native-backend/progs/const4/main.rt` | `rattle/reference/tests/programs/program/constant_calls_core.rt` |
| `…/progs/casts/main.rt` | `rattle/reference/tests/programs/operators/casts.rt` |
| `…/progs/slices/main.rt` | `rattle/reference/tests/programs/operators/slices.rt` |
| `…/progs/hello/main.rt` | `rattle/tests/dialect/early_return/src/main.rt` (expected output `done`, from its `expected.txt`) |
| `…/progs/bank/main.rt`, `expected.txt` | `rattle/tests/first_programs/bank/` |
| `…/progs/rpn/main.rt`, `expected.txt` | `rattle/tests/first_programs/rpn/` |
| `…/progs/suite/cases/case<N>.rt` | 52 files of `rattle/reference/tests/programs/*/`, each through the one `sed` line of upstream's `reference/tests/run.sh` (it makes `main` public and renames `crate::` paths); `…/progs/suite/list` names them |
| `…/bin/antt` | the `antt` that the sibling ppc64 agent built from the same commit (sha256 f837957e…e0bf, identical to the bootstrap's `build/cargo/release/antt`) |
| upstream modules mounted as they stand | `RattleMini` (`Words`, `Item`, `Frames`, `Numbers`, `Arithmetic`, `Objects`, `Layouts`, `Operands`, `Simple`, `Chunks`, `Data`, `Symbols`, `Source`, the tree half of `Code`), the reference front end, `bootstrap/modules.sh`, `reference/stage0/stage0.sh` |

Round 3 also uses, unchanged and not copied into this folder: the full compiler
`rattle/build/rattle` from the finished x86-64 bootstrap (copied to `…/rattle-native-backend/full/rattle`,
sha256 f33002fb…47e0) and the generated crates of `rattle/build/compiler` (copied into the work tree
`…/full/tree/`); upstream's `bootstrap/recheck/quote.awk`, `without-antt.sh` and the functions of
`bootstrap/crates.sh` (run from the copy of the checkout); the sources of 26 `tests/first_programs`,
`tests/files`, `tests/dialect/{threads,shared_statics,locals,generic_threads}` (read from the copy,
compiled as they are).

## D. The lab's sibling projects (snapshots; lab work, not upstream's)

`siblings/a64` (snapshot 3, 2026-12-19T06:16:55Z, of `a64-model`) and
`siblings/ppc64` (the same minute, of `ppc64-model`: `model`,
`compiler`, `proof`, `words`, `rattle64`). `siblings/SNAPSHOT.sha256` lists the sha256 of each of
the 109 files (the list's own sha256 starts 633c6d31). Snapshot 2 (05:18Z, 91 files) was what the
first results used. For building, `scripts/setup.sh` copies them to the build area and rewrites the
upstream paths in their `antt-project.json` files to this folder's copy of upstream, so that
`RattleMini.Words` is one module in a build; no source file of theirs is changed.

A first snapshot (04:48:26Z) caught the a64 project in the middle of an edit: `move_runs` was
rejected and so `command_runs` was not checked. It was replaced by the second one. In the third, AnTT admits everything
(README, "What AnTT checked").

Added later on 2026-12-19, all lab work: `scripts/front-pack.sh`, `scripts/front-run.sh`,
`results/round3-nine-run.sh`, `results/round3-nine-m2.txt`, `results/round3-nine-talos.txt`. Also
`results/front-native-m2.txt` and `results/round3-nocache-check.txt`.

## E. The macOS target (added 2026-12-19)

| file | origin |
|---|---|
| `targets/m64/Runtime.antt` | derived in part from upstream's `bootstrap/backend/src/Runtime.antt`, as `src/Runtime.antt` is; carries upstream's notice and ours. The rest is lab work |
| `targets/m64/Numbers.antt`, `targets/m64/Linker/Header.antt`, `derive/m64.py`, `scripts/setup-macos.sh`, `results/macos-run.sh`, `tests/macos/*`, `notes/MACOS.md` | lab work |

Other public ports of Rattle to macOS exist. None of their code was read, copied or adapted.

Facts were taken from these headers of Apple's macOS 15.5 SDK (Command Line Tools, `ld` 1167.5). Only numbers,
names and documented behaviour were used, and no text of the headers is in this folder:
`mach-o/loader.h` (load commands, flags, bind opcodes), `sys/errno.h`, `sys/mman.h`, `_time.h`, `os/clock.h`,
`os/os_sync_wait_on_address.h`, `sys/fcntl.h`, `sys/stat.h`, `sys/attr.h` (what `getattrlistbulk` takes and gives),
`sys/vnode.h` (the kinds of files), `sys/stdio.h` (`renameatx_np`), `sys/unistd.h`, `sys/dirent.h`. The layout was also compared with a
program that Apple's `clang` and `ld` linked (`otool -l`). Linux's error numbers are from
`asm-generic/errno.h` and `errno-base.h`.

What Apple's tools do here: `codesign` signs the finished file on the Mac. `clang` was used for
`tests/macos/facts.c`, `facts-files.c` and `entries.c`, to check eight instruction encodings, and to assemble the 36 words of `entries_code` in
`targets/m64/Runtime.antt` from the lab's own `tests/macos/entries.s`. No Apple tool makes any other byte of an
executable of this target.
