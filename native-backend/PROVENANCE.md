# Provenance of every file here

Upstream is Rattle at commit 3237c1496bb7566637d2bacf51c67d8c984d4e56 (Apache-2.0, "Copyright
2026 Anthropic PBC" notices). No upstream file is modified in place: the checkout was only read,
and the working copy under `/path/to/build/rattle-native-backend/upstream/`
is an `rsync` of it without `.git`, `rattle/build` and images. (Upstream's own `generate.sh`
scripts, run by upstream's `stage0.sh`, wrote `rattle/build/{mounts,x86-model,call-table}` inside
that copy.)

Nothing here was taken from the Power ISA or Arm specification texts, or from QEMU, Linux,
binutils, Sail, CompCert, LLVM or GCC. Instruction encodings come from the lab's own sibling
projects (below); the few written here (`targets/a64/Machine.antt`: load/store with offset,
STR/LDR at SP, BLR/BR/RET, BRK, UDF, ADR, B, CBZ, SVC, and for atomics LDAR, LDAXR, STLXR, CBNZ,
ADD, EOR, DMB; `targets/p64/Machine.antt`: the trap word, `bns`, `neg`, and for atomics `sync`,
`lbarx`/`lharx`/`lwarx`/`ldarx`, `stbcx.`/`sthcx.`/`stwcx.`/`stdcx.`, `add`, `cmpd`, `bne`) were
written from memory of the public instruction formats and checked only by running them.

Linux's system-call numbers for the two targets (`src/Numbers.antt` and the numbers in
`src/Runtime.antt`) are facts read from the header files installed on the laptop
(`/usr/include/asm-generic/unistd.h` for aarch64, and the `powerpc64le-linux-gnu` cross
headers' `asm/unistd_64.h`); no text of those files is copied. The numbers 6 (`AT_PAGESZ`), 3
(`RLIMIT_STACK`), 13 (`SIGPIPE`), the `mmap` and `futex` flag values and the error number 22 are
from memory, the same as upstream's x86-64 listing uses.

## A. Original lab work (no licence header yet; the lab adds its own later)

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

## B. Derived from upstream's Apache-2.0 text (upstream's notice kept, change notice added)

| file | derived from | how |
|---|---|---|
| `src/Calls.antt` | `rattle/bootstrap/backend/src/Statements/Calls.antt` | by hand: structure, names and comments kept; every emitted instruction sequence rewritten |
| `src/Runtime.antt` | `rattle/bootstrap/backend/src/Runtime.antt`, and the behaviour of `rattle/compiler/backend/runtime` as listed in `build/mounts/listing/src/{Launch,Routines}.antt` | by hand: five small definitions kept (`reserve`, `table_space`, `definition`, `defines`, `are_distinct`). `Start` and the routines do, step for step, what upstream's x86-64 listing does (the order of the steps, the constants 9216, 4096, 4112, 128 and 23_437_993_394_858, the layout of the bounds static and of `Settings`), written as this backend's words and instructions; no line of the listing is copied, and the comments are new |
| `src/Floats.antt` | `rattle/bootstrap/backend/src/Statements/Floats.antt` | by hand, round 3: the interface (`float_code`), the cases and their order kept; the instructions are `Machine`'s words, which the GNU assembler made from mnemonics that I wrote (facts of the instruction sets; no text of a specification or of another project copied); added beyond upstream's cases: integer to float, float to integer, square root, rounding to a whole number. Upstream's notice kept, change note added |
| `src/Atomics.antt` | `rattle/bootstrap/backend/src/Statements/Atomics.antt` | by hand: the names, types and shape of `atomic_width`, `at_pointer`, `load_code`, `update_code`, `exchange_code`, `fetch_code`; every instruction new |
| `derived/src/Control.antt` | `…/backend/src/Control.antt` | `derive.py`: import lines only |
| `derived/src/Program.antt` | `…/backend/src/Program.antt` | `derive.py`: imports; the runtime takes the places and the pointer list's size |
| `derived/src/Linker.antt` | `…/backend/src/Linker.antt` | `derive.py`: imports; `8 * 4096` → `8 * 65536` |
| `derived/src/Linker/Directory.antt` | `…/backend/src/Linker/Directory.antt` | `derive.py`: 4096 → 65536 (7 places) |
| `derived/src/Linker/Header.antt` | `…/backend/src/Linker/Header.antt` | `derive.py`: imports; `e_machine`, `e_flags`; alignment and header size 65536 |
| `derived/src/Linker/Slots.antt`, `derived/src/Linker/Quick.antt` | same names upstream | `derive.py`: import lines only |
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
