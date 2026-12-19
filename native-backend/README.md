# Rattle's bootstrap backend, retargeted to ppc64le and aarch64 Linux

**Status: it works, and it is not proved.** Real Rattle source programs, compiled by upstream's
unmodified front end and by this backend, run natively on a POWER9 (Talos II) and on an Apple M2
(aarch64 Linux guest) and return and print what the x86-64 builds made by upstream's own path
do, programs with `std`, the heap and formatted output included. Since round 3 that covers all 26
of upstream's `tests/first_programs`, and threads, files and floating point (see "Round 3").
No theorem covers a whole executable. Part of the code inside each function comes from the lab's
two word compilers, which AnTT has checked against upstream's own definitions; the table below
says exactly how much.

The files here carry no licence header yet: the lab adds its own later (it plans
GPL-3.0-or-later). Files derived from upstream's Apache-2.0 text keep upstream's notice;
`PROVENANCE.md` lists them. `notes/PIPELINE.md` describes upstream's pipeline with file and line
references.

## Layout

| path | what |
|---|---|
| `targets/p64/Machine.antt`, `targets/a64/Machine.antt` | the instructions, registers, ELF machine and system call of one target; one of them is built in as `RattleNative.Machine` |
| `targets/*/Sound.antt` | proofs that the test for using the proved compiler implies its theorem's premises about the command |
| `src/Risc.antt` | words and commands for either target: the proved compiler's code where it applies, new code otherwise |
| `src/Calls.antt` | frame, prologue, calls, return (derived from upstream's, all instructions new) |
| `src/Runtime.antt` | `Start` (upstream's stack sizing and claiming, the program's arguments, the page size), `Overflow`, `Panic`, the report of a panic, pages, futexes, and a routine for each system call of `src/Numbers.antt` |
| `src/Numbers.antt` | the system calls that have a routine, with Linux's number on each target |
| `src/Atomics.antt` | atomic load, swap, add, subtract, compare-and-swap and fence |
| `src/Floats.antt` | floating point (round 3): arithmetic, comparisons, square root, rounding to a whole number, conversions between the precisions and to and from integers |
| `src/Abi.antt` | the open flags and `struct stat` of each target (round 3) |
| `patches/` | the changes proposed to upstream, as patch files, with their own README |
| `src/Base.antt`, `src/Stats.antt` | marks around proved code, and the count of bytes between them |
| `derive/derive.py`, `derived/` | makes the copies of `Control`, `Program`, `Linker*`, `Survey`, `assemble.sh`, `imports`; `derived/` is its output, for reading |
| `scripts/` | `setup.sh`, `x86-build.sh` (upstream's own path), `build-native.sh`, `stats.sh`, `make-suite.sh` |
| `siblings/` | snapshots of the lab's two proved compilers, with hashes |
| `tests/` | `machine_integers.rt` (upstream's `machine.rt` without floating point); `tests/lab/`: the lab-written control programs (stack depth, division by zero, panics, atomics) |

Build area (large files): `/path/to/build/rattle-native-backend/`
(`upstream/` copy, `x86/` baselines, `native/{p64,a64}/` projects, work folders and executables).

## How to build

```
scripts/setup.sh                      # projects for both targets under the build area
<build area>/x86/build.sh NAME        # upstream's unmodified stage0.sh on progs/NAME (about 15 minutes)
scripts/build-native.sh p64 NAME      # reuses that run's MIR; only the last step differs
scripts/build-native.sh a64 NAME
scripts/stats.sh p64 NAME             # bytes from the proved compiler
```

The suite: `EXCLUDE="programs/macros/promotion.rt programs/operators/machine.rt" scripts/make-suite.sh`
writes `progs/suite`, then build it as `NAME=suite`. The antt cache is one folder for each target
(`antt-cache`, `antt-cache-p64`, `antt-cache-a64`), because AnTT keys it by module name and
`RattleNative.Machine` is a different text for each. Never run `setup.sh` during a build: it
replaces the project folders.

## What is the same as upstream and what is not

The front end, the MIR, the statement compiler (`Simple`, `Operands`, `Objects`, `Arithmetic`, …),
the frame plan, the survey, the layout and the linker's checks are upstream's. `Control`,
`Program`, `Linker`, `Survey` differ from upstream's only in import lines and the constants listed
in `PROVENANCE.md`. New: instruction selection, calls, the runtime.

| | x86-64 (upstream) | ppc64le | aarch64 |
|---|---|---|---|
| ELF | `ET_DYN` static PIE, machine 62, flags 0 | machine 21, flags 2 (ELFv2) | machine 183, flags 0 |
| section and segment alignment | 4096 | 65536 | 65536 |
| stack / frame / image / thread / limit | rsp / rbp / rip-relative / r14 / r15 | r1 / r31 / r30 / r13 / r29 | sp / x29 / x27 / x28 / x26 |
| work registers | rax, rcx, rdx, rsi, rdi, r8–r10 | r3–r10 | x1–x8 (proved code: x1–x15, x16, x17) |
| arguments, result | six registers, rax | r3–r8, r3 | x0–x5, x0 |
| call | `call rax`, result address in r11 | `mtctr r12; bctrl`, result address in r11 | `blr x9`, result address in x10 |
| return address | pushed by `call` | LR, saved at `[fp+8]` | x30, saved at `[fp+8]` |
| system call | `syscall`, number in rax, error as a negative answer | `sc`, number in r0; an error comes as a positive number with a flag, which the routine turns negative (`bns; neg`) | `svc #0`, number in x8, error as a negative answer |
| atomics | `lock` instructions | `sync`, then a loop of `l?arx` / `st?cx.`, then `sync` | LDAR; loops of LDAXR / STLXR |
| temporaries of a statement | below rsp (the red zone) | 256 bytes **above** the stack pointer, inside the frame | the same |
| stack overflow, uncompiled function | breakpoint → SIGTRAP | `tw 31,0,0` → SIGTRAP | `brk #0` → SIGTRAP |
| panic | `ud2` → SIGILL | the word 0 → SIGILL | `udf #0` → SIGILL |

The POWER code uses no TOC: every address is the image register plus a constant, so the ELFv2
global entry point and local entry point are the same and r2 is never read. The image register
is set once, by `Start`, from its own address (`bl .+4; mflr` on POWER, `adr` on aarch64). Frames
are as in upstream's `Frames.antt`, but the word at depth 8 (upstream: the image's address) is
unused, and `[fp]`/`[fp+8]` hold the caller's frame pointer and the return address. Constants are
always loaded by a sequence of fixed length (5 instructions on POWER, 4 on aarch64), because the
survey measures code before any address is known.

## The runtime, and what upstream's does (read from its x86-64 listing)

Upstream's runtime is x86-64 assembly (`compiler/backend/runtime`, listed in
`build/mounts/listing/src/Launch.antt` and `Routines.antt`). Its `Start` does this, and
`src/Runtime.antt` now does the same on both targets (seen with `strace` on the M2 guest: the
same four calls in the same order as the x86-64 build makes):

1. It walks the addresses of the arguments and of the environment that Linux leaves above the
   stack pointer, keeps the highest, and skips the texts there. 9216 bytes past the third text,
   rounded down to 4096, is taken as the stack's top. It records where the arguments and the
   environment are in a static (`std::env` reads it).
2. `sysinfo`: the machine's memory and swap space bound the stack, but never below the usual
   size (the `stack_size` of the build) and never above 23,437,993,394,858 bytes.
3. The limit on stacks (`getrlimit(RLIMIT_STACK)` upstream; `prlimit64(0, RLIMIT_STACK, …)`
   here, since AArch64 has no `getrlimit`). The stack's size is the smaller of the two.
4. It claims the stack: Linux grows the first stack only as it is touched, so the runtime asks
   Linux to read eight bytes at the lowest address with a call that fails with `EINVAL` if they
   can be read (`rt_sigprocmask` with a request that doesn't exist) and otherwise with `EFAULT`.
   If they can't be read it halves the size and tries again.
5. The stack's limit, which every function's first instructions compare with, is 4096 + 4112
   bytes above that lowest address. A write to a closed pipe is made an error, not a signal
   (`SIGPIPE` ignored). Then `main`, and `exit_group` with its answer.

The first version here guessed "4 MiB below the stack pointer". That is gone.

Differences that remain, on purpose: the page size is read from the auxiliary vector and kept
(upstream has 4096 written in); `UnmapPages` unmaps only the whole pages of Linux's inside the
range and `RemapPages` fails on a range that isn't whole pages, because `library/heap` works in
4096-byte pages and the Talos II has 64 KiB pages (on 4096-byte pages both do what upstream's
do); no fast path for the clock; no advice about huge pages; no cache of thread stacks (round 3
added `Spawn` itself, without that cache).

**Temporaries and signals.** Upstream keeps a statement's temporaries below `rsp`, and so did the
first version here. Linux puts a signal handler's frame below the stack pointer (below a
288-byte red zone on x86-64 and, inferred from the ABI, on 64-bit POWER; AArch64 has no red
zone), so on AArch64 a handler would have overwritten them. Now each frame is 256 bytes larger
and the temporaries are the 256 bytes just above the stack pointer; nothing is read or written
below it, except by the sibling's proved code, which the sibling says uses registers only
(inferred: its sources say so; not audited here). No program here installs a handler, so this
was exercised only by the ordinary tests passing with the larger frames.

### Routines and system calls added (all unproved)

| routine | what | Linux call: number on ppc64le / aarch64 |
|---|---|---|
| `Start` | above | `sysinfo` 116 / 179, `prlimit64` 325 / 261, `rt_sigprocmask` 174 / 135, `rt_sigaction` 173 / 134, `exit_group` 234 / 94 |
| `SystemCall "report"` | a panic's text to the standard error | `write` 4 / 64 (upstream: `pwritev2`) |
| `MapPages`, `UnmapPages`, `RemapPages` | pages for the heap | `mmap` 90 / 222, `munmap` 91 / 215, `mremap` 163 / 216 |
| `Wait`, `Wake` | futexes, for locks | `futex` 221 / 98, `sched_yield` 158 / 124 |
| `Settings`, `IgnoreAction` | data: the runtime's settings, the `SIG_IGN` action (upstream's bytes) | |
| one routine for each call in `src/Numbers.antt` | arguments narrowed as upstream's table says, then the call | `read`, `write`, `close`, `lseek`, `pread64`, `pwrite64`, `readv`, `writev`, `exit_group`, `getpid`, `gettid`, `getppid`, `getuid`, `geteuid`, `getgid`, `getegid`, `clock_gettime`, `clock_getres`, `nanosleep`, `clock_nanosleep`, `getrandom`, `dup`, `dup3`, `pipe2`, `fsync`, `fdatasync`, `ftruncate`, `getcwd`, `chdir`, `fchdir`, `uname`, `umask`, `sync`, `getdents64`, `mkdirat`, `unlinkat`, `symlinkat`, `readlinkat`, `linkat`, `renameat2`, `fchmod`, `prlimit64` |

In rounds 1 and 2 only `Start`, `report`, `write`/`writev` (whichever `print!` uses), the atomics
and whatever else `hello` calls had run. Round 3's programs also run the page routines (`pages`,
`churn`), threads (`threads`, `generic_threads`) and the file calls (`files`, `files_more`).
The rows of the table that no program here calls are well typed and **inferred** to work, not
run.

## Left out, on purpose

- (Rounds 1 and 2 left out threads, floating point, `openat` and the `stat` family. Round 3
  added all four: see "Round 3" below.)
- **System calls outside `src/Numbers.antt`**: 234 of the 302 call names in the libraries' MIR have no routine (68 have: 53 rows, 14 older calls rewritten, and `report`).
- **`mul_add`** and the floats of the 128-bit integers: not compiled, as in upstream's small
  backend.
- **Division by zero.** The x86-64 `div` faults (SIGFPE), and upstream's word language gives the
  division no meaning then (`CanApply divide b = 0 < b`, `bootstrap/proof/src/Machine/Meaning.antt:67`).
  `divdu` and `udiv` fault on nothing, so `Risc.operate` tests the divisor and traps (SIGTRAP),
  and a command that divides never takes the proved compiler's code, which has no such test. The
  128-bit division loop has no test for a zero divisor.
- A function that cannot be compiled, or that names a runtime routine this runtime lacks, becomes
  a stub that traps if it is called, as in upstream; `build-native.sh` prints how many
  (`<work>/stubs`).
- Nothing checks that the MIR was made for this target: the front end knows one `Target`,
  `x86_64`. Both new targets are 64-bit little-endian with the same sizes and alignments for the
  types the libraries use, which is why the same MIR works; `Target.page_size` (4096) is not read
  by the backend.

## Panics, and why `oob` returns 0

`reference/RULES.md:52`, about the reference front end that `stage0.sh` runs: "Overflow, division
by zero, an index past the end and a cast that changes an integer's value are undefined." Its
MIR for `a[7]` is a plain `element_of` with no test (seen in the MIR of `oob`), so the x86-64
build reads whatever is in the frame there and returns it. It is not optimised away and the test
was not wrong about the program; the program has no defined behaviour in this front end. The
same holds for an index into a slice (`panic_slice`: 0 on all three). (`core` has a lang item
`failed_operator` for checked operators, `library/core/src/panicking.rt:107`; the reference front
end doesn't call it.)

What does panic, in a `core`-only program: `core`'s own checks. `panic!` in `core` prints
nothing by design (`library/core/src/macros.rt:5`: "These panics print nothing") and aborts;
`unwrap` on `None` goes through `core::panicking::abort_at`, which writes the text with the
system call "report" and aborts. Abort is the `Panic` routine: an illegal instruction.

## Results

Every line below was run on the machine named, on 2026-12-19 at 07:39 UTC, with the final
sources (`run.sh` in the build area's `tmp/` prints the status, the standard output and the
standard error of each). Emulators were used only for smoke tests and are not evidence. The
x86-64 column is upstream's own path (`stage0.sh`, unmodified) on the laptop.

Talos II: `Linux 7.3.4+deb13-powerpc64le-64k`, POWER9, 64 KiB pages. M2 guest:
`Linux 7.0.0-44-generic aarch64`, 4 KiB pages.

| program | source | x86-64 | Talos II | M2 guest |
|---|---|---|---|---|
| `const4` | upstream `program/constant_calls_core.rt`, unmodified | exit 4 | exit 4 | exit 4 |
| `casts` | upstream `operators/casts.rt`, unmodified | exit 142 | exit 142 | exit 142 |
| `suite` | 52 of upstream's test programs + `tests/machine_integers.rt`, under a lab-written `main` that returns 0 if every case returns its `//= returns` value | exit 0 | exit 0 | exit 0 |
| `neg` | the same harness with one wrong expectation (control: the harness can fail) | exit 2 | exit 2 | exit 2 |
| `deep` | lab: endless recursion (control: the stack limit that `Start` computes) | SIGTRAP (133) | SIGTRAP (133) | SIGTRAP (133) |
| `divz` | lab: `9 / 0` on `u8` (undefined in this front end) | SIGFPE (136) | SIGTRAP (133) | SIGTRAP (133) |
| `oob` | lab: `a[7]` on an array of two (undefined in this front end) | exit 0 | exit 0 | exit 0 |
| `panic_slice` | lab: `s[7]` on a slice of two (undefined in this front end) | exit 0 | exit 0 | exit 0 |
| `panic_explicit` | lab: `panic!` in a `core`-only program | nothing printed, SIGILL (132) | nothing printed, SIGILL (132) | nothing printed, SIGILL (132) |
| `panic_unwrap` | lab: `200u8.checked_add(56).unwrap()` | stderr ``panicked: called `Option::unwrap()` on a `None` value``, SIGILL (132) | the same text, SIGILL (132) | the same text, SIGILL (132) |
| `atomics` | lab: load, store, swap, add, subtract, compare-and-swap at 8, 16, 32, 64 bits and `bool`, fence; returns the number of the first wrong answer | exit 0 | exit 0 | exit 0 |
| `hello` | upstream `tests/dialect/early_return/src/main.rt`, unmodified (`print!("done")`; its `expected.txt` is `done`) | stdout `done`, exit 0 | stdout `done`, exit 0 | stdout `done`, exit 0 |
| `hello_line` | lab: a line by `print!`, a line by `eprint!`, returns 3 | both lines, exit 3 | both lines, exit 3 | both lines, exit 3 |
| `print_number` | lab: `println!("{} and {}", 5u8, 70_000u32)` | `5 and 70000`, exit 0 | the same | the same |
| `rpn_wrapped` | upstream `tests/first_programs/rpn/src/main.rt` with `main` renamed `run` and a three-line `main` that calls it (`tests/rpn_wrapped.rt`) | stdout equal to upstream's `expected.txt` (259 bytes), exit 0 | equal to `expected.txt`, exit 0 | equal to `expected.txt`, exit 0 |
| `panic_std` | lab: `println!`, then `panic!("… {} …", n)`, in a program with `std` (run at 07:45 UTC) | stdout `before the panic`, nothing on stderr, SIGILL (132) | the same | the same |

`divz` differs on purpose in the signal only: see "Division by zero" above.

**How far toward `std` and `tests/first_programs`.** `hello` is the smallest upstream test found
that prints. `std`, `alloc`, the heap (`library/heap`, `global`), `os` and `access` are in every
program from `hello` down in the table, compiled from upstream's unmodified sources; `rpn` allocates
(`strace` on the M2 guest shows two `mmap` calls and eight `write`s).

**`bank` was not reached by this route; round 3's route reaches it, and the other 25.** What
follows is about rounds 1 and 2, which used upstream's reference front end. That front end, not
this backend, was the blocker.
Upstream's own unmodified `stage0.sh` for x86-64 fails on `tests/first_programs/bank` from an
empty work folder: "the program needs, and has no MIR or layout for, function_item (callee
57896…19968 C.no_args)". The same happens for every program tried whose `main` returns `()` or a
`Result` (`rpn` as it stands, `bank`, two lab programs); with a `main` that returns `u8` the same
bodies build (**inferred** cause, from seven cases). With `bank`'s `main` wrapped the same way it
then fails on `core::any::outline::table`, which the reference front end skips ("a bound is
ambiguous") and `Box<dyn Error>` needs. Round 3 goes around it with the full compiler's front
end, an x86-64 program, whose MIR this backend takes. `bank` then builds and prints upstream's
`expected.txt` on both machines.

### How the x86-64 baselines were made

`const4` and `casts` on x86-64 are complete runs of upstream's `stage0.sh` from an empty work
folder. The first `suite` run was too, and stopped at the missing item named below; the later
`core`-only x86-64 runs (`suite`, `neg`, `deep`, `divz`, `oob`, the panic controls, `atomics`) are
upstream's unmodified `stage0.sh` restarted in that work folder after the files of the `app`
crate were deleted from it by hand, so that the 15 minutes for `core` are not repeated. Their MIR
for `core` is the first run's. `hello` and `bank` were complete runs with `core`, `os`, `access`,
`heap`, `global`, `alloc` and `std` (about 20 minutes each; `bank`'s ended in the error above). The
other programs with `std` are `stage0.sh` restarted in a copy of `hello`'s work folder in the same
way.

Not in the suite: `macros/promotion.rt` (upstream's own x86-64 path fails on it in this
`core`-only harness: "the program needs, and has no MIR or layout for, function_item (callee 0
…)") and `operators/machine.rt` (floating point; its integer part is `tests/machine_integers.rt`).
The other 12 of upstream's 66 `//= returns` programs need `std`, `alloc` or helper crates.

## Round 3: the full front end, threads, files, floating point

Marks: **ran** (seen on the machine named), **read**, **inferred**. All of it is unproved.

**What was added**

| what | where |
|---|---|
| The full compiler's front end in place of stage 0's reference front end: `fn main()` that returns unit or a `Result`, traits, closures, collections, `format!`, real panic messages, overflow checks | `scripts/full-front.sh`, `scripts/build-full.sh`, `tools/listing-all/main.rt`; how in `notes/FULL-COMPILER.md` |
| Threads: `Spawn`, with a mapped stack and its own copy of the thread locals | `src/Runtime.antt` |
| Files: `openat`, `fstat`, `newfstatat` and 14 older calls rewritten to the newer ones; each target's open flags and `struct stat` | `src/Abi.antt`, `src/Numbers.antt`, `tests/abi/` |
| Floating point: upstream's small set, and four kinds that upstream's small backend leaves out (integer to float, float to integer, square root, rounding to a whole number) | `src/Floats.antt` |
| Nothing is stored below the stack pointer at any instruction, tested with signals arriving | `src/Calls.antt`, `tests/signals/sigload.c`, `notes/CONVENTIONS.md` |

The front end itself is upstream's x86-64 program, run on the laptop. Only the code that it
leads to runs on the two machines.

**All 26 of upstream's `tests/first_programs`** (**ran**, 2026-12-19; `results/first-programs-*.txt`,
runner `results/first-programs-run.sh`). Sources unmodified. On both machines the standard output
is equal to upstream's `expected.txt` for 26 of 26, and the statuses are the same on both:

| status | programs |
|---|---|
| 0 (20) | `bank`, `fraction_arithmetic`, `game_of_life`, `generic_search_tree`, `grades`, `library_loans`, `life`, `lunar_lander`, `maze`, `maze_solver`, `prime_explorer`, `rpn`, `search_tree`, `sequences`, `settings_parser`, `shape_report`, `shapes`, `tic_tac_toe`, `todo`, `word_frequency` |
| 132, a panic (6, the ones that upstream documents as panicking) | `bowling_night`, `dungeon_crawl`, `grocery_receipt`, `matrix_product`, `meter_ring_buffer`, `weekly_timesheet` |

**Nine more programs** (**ran**, 2026-12-19, about 15:53 UTC; `results/round3-nine-*.txt`, runner
`results/round3-nine-run.sh`). Status and standard output are as expected for 9 of 9 on both
machines, with nothing on the standard error. The four with threads or thread-shared data ran 20
times each on each machine, without a difference:

| program | source | expected from | status | Talos II | M2 guest |
|---|---|---|---|---|---|
| `threads` | upstream `tests/dialect/threads` | its `BUILD.bazel` | 42, no output | 20 of 20 | 20 of 20 |
| `generic_threads` | upstream `tests/dialect/generic_threads` | its `BUILD.bazel` | 42, no output | 20 of 20 | 20 of 20 |
| `shared_statics` | upstream `tests/dialect/shared_statics` | its `BUILD.bazel` | 42, no output | 20 of 20 | 20 of 20 |
| `locals` | upstream `tests/dialect/locals` | its `BUILD.bazel` | 42, no output | 20 of 20 | 20 of 20 |
| `files` | upstream `tests/files` | its `output`, 1,017 bytes | 0 | same, 1.2 s | same, 0.3 s |
| `files_more` | `tests/lab/files_more.rt` | x86-64 build, 487 bytes | 0 | same | same |
| `floats` | `tests/lab/floats.rt` | x86-64 build, 11,507 bytes | 0 | same | same |
| `pages` | `tests/lab/pages.rt` | x86-64 build, 107 bytes | 0 | same, 42.4 s | same, 11.4 s |
| `churn` | `tests/lab/churn.rt` | x86-64 build, 1,631 bytes | 0 | same, 6.8 s | same, 1.9 s |

The x86-64 builds are the full compiler's own (`rattle build --unproved`), run again on the laptop
the same day. Times are of one run each, on a Talos that had other work; they are not a
benchmark. `floats` prints every NaN as `nan`, because the bits of a NaN may differ by processor.

**Functions that aren't compiled** ("stubs": they trap if called), counted in the build folders:

| build | ppc64le | aarch64 |
|---|---|---|
| `bank` | 1 | 1 |
| the other 25 `first_programs` and the nine above | 0 | 0 |
| `listing_tool` (the whole front end as a program, 79 crates) | not built | 4 |

`bank`'s one is also left out by upstream's own small backend for x86-64 (**ran**: the same
function, `callee 13897609943367572646` with the same arguments), and `bank` never calls it on
the way to its expected output. Two of `listing_tool`'s four use floats (one of them with a 128-bit
integer) and the other two are `mul_add`, for `f64` and `f32`.

**The front end runs natively on ARM** (**ran**, M2 guest; `results/front-native-m2.txt`).
`listing_tool` is upstream's whole front end, 79 crates, compiled by this backend to a 118 MB aarch64
executable. Given the same input as the x86-64 tool, its output is the same byte for byte: the
MIR of two programs (16 MB each), the MIR of its own source (71 MB), the AnTT terms of one
program (94 MB), and the messages and status for a program with two errors. It is slow: 95 s
where the x86-64 tool took 1.4 s, and 8 minutes against 12 s for its own source. Two causes are
mixed there and were not separated: this backend's one-pass code, and another processor. It
is the front end only: it makes MIR, not ARM code. See `notes/SELF-HOSTING.md`.

**What is proved in round 3: nothing new.** Upstream's theorem is about x86-64 only. For
ppc64le and aarch64 no statement covers a whole native program, nor a function, a call, the
runtime, threads, the file tables or a float instruction. What there is, is what the next two
sections say: theorems of the sibling projects about single commands on the lab's own models of
the processors, and `Sound.antt`. The front end was an unproved build too, on x86-64 and on ARM, and equal output on four
inputs is a test, not a proof. These
programs are as trustworthy as the tests above, and a test of a thread program is weak evidence
about its races. The byte counts in the next section are of round 2's sources and were not
taken again.

**Known limits.** 234 of the 302 system-call names in the libraries have no routine; no `mul_add`
and no floats of 128-bit integers; nothing tested on other machines, page sizes or kernels.

**Older executables.** 15 of the 26 `first_programs` executables were built before the last change
to `src/Floats.antt` and `Machine.antt`. Three of them (`rpn`, `bowling_night`, `game_of_life`) were
rebuilt from the final sources for both targets: all six are byte for byte the old ones, and they
ran again with the same results on both machines (**ran**). For the other 12 it is **inferred**.

## Where each byte comes from

(Round 2's sources and executables.)

For the `suite` executables (`scripts/stats.sh`; "marked" bytes lie between the marks that
`Machine.proved_command` puts around the proved compiler's output), with snapshot 3 of the
siblings and the final sources:

| | ppc64le | aarch64 |
|---|---|---|
| functions compiled | 360, no stub | 360, no stub |
| bytes of function code | 1,513,756 | 1,243,808 |
| (a) from a compiler proved against **upstream's** definitions | 1,350,904 (89.2 %) | 1,110,488 (89.3 %) |
| (b) from a compiler proved against the lab's own model only | 0 | 0 |
| (c) unproved new code inside functions | 162,852 (10.8 %) | 133,320 (10.7 %) |
| (c) unproved runtime (52 routines; `Start` is 5,760 / 4,720 bytes) | 7,960 | 6,256 |
| (d) hand-written wrapper, assembler or C | none | none |
| data, constants, ELF headers | upstream's linker, with the page constant changed (unproved as changed) | same |

For `hello` (157 functions, with `std`): 585,736 of 643,908 bytes (91.0 %) on ppc64le and 480,460
of 529,328 (90.8 %) on aarch64. The first results, with snapshot 2, had 17.6 % on ppc64le.

What (a) means, exactly. The sibling projects prove, for one command of upstream's word language
(`RattleMini.Words`) with upstream's meaning (`RattleMiniProof.Machine.Meaning`), that the code
runs on the lab's model of the processor from the start of the command to its end and leaves
memory as upstream's `after` says: `PPC64Rattle.CommandRuns.command_runs` (POWER, snapshot 3: `skip`, `then`,
`branch`, `store`, `store_long`, `fill_bytes`, `copy`, `move_bytes`, `spread`, over words without
long division and `compare_bytes`) and
`A64.Up.Commands.command_runs` (aarch64: every command; every word but long division). This
backend uses that code only for a command that passes a test, and `Sound.takes_sound` proves that
the test implies the theorem's premises about the command (`PlainCommand c`, `registers c ≤ 10`,
`len < 2^22`; `Compiles c`, `len < 2^18`).

What (a) does **not** mean. The theorems' other premises (the frame fits, the code lies in
memory that cannot be written, the rights) are not established by anything here, the processor
models are the lab's, the POWER encoder is proved against the lab's decoder and the aarch64
encodings against the lab's model, and nothing connects one command's theorem to the next, to the
calls, or to the program. On POWER the instructions outside the marks are also made as values of
the lab's `PPC64.Insn` and encoded by its proved encoder, which is evidence about encoding only.

The first results had 17.6 % on POWER, because the POWER sibling did not yet prove the byte loops
(`copy`, `move_bytes`, `fill_bytes`, `spread`); most of a function is copies of arguments and
values. With snapshot 3 it does, and the two targets are level.

### What it would take for the proved path to cover everything

1. `compare_bytes` on POWER, long division on both targets, and division with a test for zero.
   `Risc.antt` then needs no fallback.
2. A proof for what is new here: control flow (`jump`, `branch_if_zero`), the prologue, calls and
   return (`Calls.antt`), `Start`. Upstream's proof of the same parts for x86-64
   (`bootstrap/proof`, `RattleMiniProof`) is stated over upstream's x86-64 machine
   (`Rattle.x86_processor`, `X86User`) and its calling convention
   (`Rattle.x64_refinement.specs.Convention`), so it cannot be instantiated: it has to be redone
   over a processor model for each target, with a convention for each target.
3. Upstream's top-level statement (`IsCompiledFrom`, `Rattle.linux.specs.Executable`) names the
   x86-64 loader model, 4 KiB pages and `Target ≡ x86_64` (`bootstrap/assemble.sh:97`). A second
   `Target` value and a loader model with the target's page size are upstream changes, not
   something a mount can supply. `patches/` has the first steps as patch files.
4. A proof of the runtime for each target (upstream proves its x86-64 listing), threads, and
   per-target constants in the libraries.

## What AnTT checked

Round 3's sources, 2026-12-19 (`results/round3-nocache-check.txt`), with the same command and
`--no-cache`, exit status 0, nothing rejected and no hole:

```
p64/RattleNative: 20 module(s), 460 declaration(s) admitted, 0 not   (16:45:48Z)
a64/RattleNative: 20 module(s), 452 declaration(s) admitted, 0 not   (16:46:11Z)
```

The modules that these projects use, the siblings' included, were elaborated again in the same
runs (405 and 385). What follows is the record of round 2.

The siblings (snapshot 3) were checked in path-rewritten copies, and the two `RattleNative`
projects after the last source change, all with `--no-cache`, exit status 0, on 2026-12-19 (UTC),
with no declaration rejected and no hole:

```
cd <build area>/native/snap3chk/ppc64/rattle64 && antt check -j 2 --no-cache --process-memory 9GiB --step-limit 400000000000 --memory-limit 256GiB src
  PPC64Rattle: 20 module(s), 283 declaration(s) admitted, 0 not
cd <build area>/native/snap3chk/a64 && antt check -j 2 --no-cache --process-memory 9GiB --step-limit 400000000000 --memory-limit 256GiB src
  A64: 47 module(s), 643 declaration(s) admitted, 0 not
cd <build area>/native/p64/RattleNative && antt check -j 2 --no-cache --process-memory 9GiB --step-limit 400000000000 --memory-limit 256GiB src      (07:46:23Z)
  1 library checked together: 19 module(s), 395 declaration(s) admitted, 0 not
cd <build area>/native/a64/RattleNative && antt check -j 2 --no-cache --process-memory 9GiB --step-limit 400000000000 --memory-limit 256GiB src      (07:46:27Z)
  1 library checked together: 19 module(s), 394 declaration(s) admitted, 0 not
```

The executables that were run were built between 07:07Z and 07:44Z, after the first no-cache check
of these sources (07:06Z) and before the last change, which added only a comment header to
`src/Atomics.antt`; the check above is of the files with that header.

### Patches

Each patch of `patches/`, alone on a fresh copy of the unmodified tree, then upstream's backend
proof (`cd rattle/bootstrap/proof && antt check -j 1 --no-cache --process-memory 9GiB
--step-limit 400000000000 --memory-limit 256GiB src/Theorem.antt`), exit status 0 each time:

```
0001-language-targets-power64le-aarch64            src/Theorem.antt: 7 declaration(s) admitted, 0 rejected, 0 with holes   (07:07:20Z)
0002-bootstrap-linker-elf-machine-flags-alignment  src/Theorem.antt: 7 declaration(s) admitted, 0 rejected, 0 with holes   (07:09:21Z)
0003-bootstrap-target-as-parameter                 src/Theorem.antt: 7 declaration(s) admitted, 0 rejected, 0 with holes   (07:11:34Z)
0004-link-spec-name-the-page                       src/Theorem.antt: 7 declaration(s) admitted, 0 rejected, 0 with holes   (07:13:33Z)
```

That is a check that upstream's existing x86-64 proof still holds with each patch, and that the
new definitions are well typed. It proves nothing about a second target. `patches/README.md`
says what was not checked.

For `RattleNative` "admitted" means well typed. The only theorems in it are those of
`Sound.antt`. AnTT's native extensions for numbers, characters and strings were enabled, as in
upstream's own project files, and what they compute is trusted.
