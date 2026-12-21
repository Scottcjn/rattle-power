# Rattle's bootstrap backend for POWER, ARM, MIPS and macOS

This takes the MIR of real Rattle source programs, made by upstream's unmodified front end, and writes native
executables for four targets. One set of sources serves all four.

| target | what it makes | where its programs ran |
|---|---|---|
| `p64` | ELF for 64-bit little-endian POWER Linux (ppc64le, ELFv2) | a POWER9 (Talos II, 64 KiB pages), and **under emulation** (qemu) |
| `a64` | ELF for 64-bit ARM Linux (aarch64) | an ARM Linux guest on an Apple M2 |
| `mips64` | ELF for 64-bit little-endian MIPS Linux (n64, MIPS III instructions) | **under emulation** (qemu) only; no MIPS hardware has run any of it |
| `m64` | Mach-O for macOS on Apple silicon (arm64) | natively on one Mac, an M2 with macOS 15.6 |

**Tested:** 47 programs, the same ones on each target, give the expected output and status on all four, built from
one set of sources on 2026-12-19. All 26 of upstream's `tests/first_programs` are among them. The others cover threads,
files, floating point, the heap, clocks, errors and panics. The table is in "Results: the four targets".

**Proved:** no whole program, on any target. On POWER and ARM, part of the code inside each function comes from the
lab's two word compilers, which AnTT has checked against upstream's own definitions ("Where each byte comes from"
says how much). macOS uses ARM's. For MIPS there is no proved compiler, so none of its code is covered.

Marks in this file: **ran** (seen on the machine named), **read**, **inferred**. `PROVENANCE.md` says where
each file comes from and under which licence. `notes/PIPELINE.md` describes upstream's pipeline, with file and line
references.

## Layout

| path | what |
|---|---|
| `targets/{p64,a64,mips64}/Machine.antt` | the instructions, registers, ELF machine and system call of one processor; one of them is built in as `RattleNative.Machine`. macOS uses `a64`'s |
| `targets/*/Sound.antt` | proofs that the test for using the proved compiler implies its theorem's premises about the command. For `mips64` it only says that no command passes |
| `targets/mips64/Encode.antt` | MIPS III instructions as numbers |
| `targets/m64/` | what macOS has of its own: the Mach-O header and the list of imports, the runtime over libSystem, the calls and their translation |
| `src/Risc.antt` | words and commands for any target: the proved compiler's code where it applies, new code otherwise |
| `src/Calls.antt` | frame, prologue, calls, return (derived from upstream's, all instructions new) |
| `src/Runtime.antt` | Linux's runtime: `Start` (upstream's stack sizing and claiming, the program's arguments, the page size), `Spawn`, `Overflow`, `Panic`, the report of a panic, pages, futexes, and a routine for each system call of `src/Numbers.antt`. The macOS one uses the parts that don't depend on the system |
| `src/Numbers.antt` | the system calls that have a routine, with Linux's number on each target, and the older calls that are rewritten to newer ones |
| `src/Abi.antt` | the open flags and `struct stat` of each Linux target |
| `src/Order.antt` | the byte order of what the backend writes into the file. Every target is little-endian today |
| `src/Atomics.antt`, `src/Floats.antt` | atomic operations; floating point |
| `src/Base.antt`, `src/Stats.antt` | marks around proved code, and the count of bytes between them |
| `derive/`, `derived/` | `derive.py` makes the copies of upstream's `Control`, `Data`, `Program`, `Linker*`, `Survey`, `assemble.sh`, `imports`, and `m64.py` turns the linker's into Mach-O's. `derived/` is `derive.py`'s output, for reading |
| `patches/` | the changes proposed to upstream, as patch files, with their own README |
| `scripts/` | `setup.sh` (runs `setup-macos.sh`), `full-front.sh`, `build-full.sh`, `build-native.sh`, `stats.sh`, `make-suite.sh` |
| `siblings/` | snapshots of the lab's two proved compilers, with hashes |
| `tests/` | `lab/`: control programs; `abi/`: Linux's numbers, flags and structs against its headers and kernel; `mips/`: instructions and operators against LLVM and a model; `macos/`: facts of macOS and an independent Mach-O writer; `signals/`, `addresses/` |
| `results/` | what ran, and the runners. `four-targets.txt` is today's table |
| `notes/` | `CONVENTIONS.md` (registers, frames), `FULL-COMPILER.md` (the front end), `MIPS64.md`, `MACOS.md`, `PIPELINE.md`, `SELF-HOSTING.md` |

The build area, `$NATIVE_BUILD`, holds the large files: a copy of upstream, `full/` (MIR), `native/TARGET/`
(projects, work folders and executables).

## How to build

```
scripts/setup.sh                        # the four projects. Never during a build: it replaces them
scripts/full-front.sh NAME MAIN.rt      # the MIR of one program, from the full compiler's front end; the same for all targets
scripts/build-full.sh TARGET NAME       # p64, a64, mips64, m64, or x86 for upstream's own backend
codesign -s - FILE                      # on a Mac, for m64. An ad-hoc signature needs no account
results/run-set.sh FOLDER [EMULATOR]    # runs a folder of programs against their expected output
```

`scripts/build-native.sh TARGET NAME` does the same from the MIR of upstream's `stage0.sh` (`x86/build.sh NAME` in the build
area, about 15 minutes), for programs without the full front end. Each target has its own antt cache, because AnTT keys
it by module name and `RattleNative.Machine` is another text for each. The MIR of the full front end needs no stage 0 run.

## What is the same as upstream and what is not

The front end, the MIR, the statement compiler (`Simple`, `Operands`, `Objects`, `Arithmetic`, …),
the frame plan, the survey, the layout and the linker's checks are upstream's, on every target. `Control`,
`Program`, `Linker`, `Survey` differ from upstream's only in import lines and the constants listed
in `PROVENANCE.md`. New: instruction selection, calls, the runtime.

| | x86-64 (upstream) | ppc64le | aarch64 | mips64 |
|---|---|---|---|---|
| ELF | `ET_DYN` static PIE, machine 62, flags 0 | machine 21, flags 2 (ELFv2) | machine 183, flags 0 | machine 8, flags 0x20000006 (MIPS III, n64) |
| section and segment alignment | 4096 | 65536 | 65536 | 65536 |
| stack / frame / image / thread / limit | rsp / rbp / rip-relative / r14 / r15 | r1 / r31 / r30 / r13 / r29 | sp / x29 / x27 / x28 / x26 | $29 / $30 / $23 / $22 / $21 |
| work registers | rax, rcx, rdx, rsi, rdi, r8–r10 | r3–r10 | x1–x8 (proved code: x1–x15, x16, x17) | $4–$11 |
| arguments, result | six registers, rax | r3–r8, r3 | x0–x5, x0 | $4–$9, $2 |
| call | `call rax`, result address in r11 | `mtctr r12; bctrl`, result address in r11 | `blr x9`, result address in x10 | `jalr $25`, result address in $12 |
| return address | pushed by `call` | LR, saved at `[fp+8]` | x30, saved at `[fp+8]` | $31, saved at `[fp+8]` |
| system call | `syscall`, number in rax, error as a negative answer | `sc`, number in r0; an error comes as a positive number with a flag, which the routine turns negative (`bns; neg`) | `svc #0`, number in x8, error as a negative answer | `syscall`, number in $2; an error comes as a positive number with $7 set, and is turned into x86-64's, negative |
| atomics | `lock` instructions | `sync`, then a loop of `l?arx` / `st?cx.`, then `sync` | LDAR; loops of LDAXR / STLXR | `sync` and loops of `ll` / `sc`; 1 and 2 bytes inside their word |
| temporaries of a statement | below rsp (the red zone) | 256 bytes **above** the stack pointer, inside the frame | the same | the same |
| stack overflow, uncompiled function | breakpoint → SIGTRAP | `tw 31,0,0` → SIGTRAP | `brk #0` → SIGTRAP | `break` → SIGTRAP |
| panic | `ud2` → SIGILL | the word 0 → SIGILL | `udf #0` → SIGILL | the word 0xEC000000 → SIGILL |

The POWER code uses no TOC: every address is the image register plus a constant, so the ELFv2
global entry point and local entry point are the same and r2 is never read. The image register
is set once, by `Start`, from its own address (`bl .+4; mflr` on POWER, `adr` on aarch64, `bal` on MIPS). Frames
are as in upstream's `Frames.antt`, but the word at depth 8 (upstream: the image's address) is
unused, and `[fp]`/`[fp+8]` hold the caller's frame pointer and the return address. The
survey measures code before any address is known, so a number that depends on one has code of a fixed length
(`Machine.late_constant`): 5 instructions on POWER and 4 on aarch64, which load every constant that way, and 2 on
MIPS, where other constants are as short as they can be.

**macOS** (`m64`) has aarch64's column but for this: the file is Mach-O with Apple's loader filling in the imports; the stack is
8 MiB that the runtime maps; every call goes to a function of libSystem, through a slot, and never to the kernel by
number; X18 is never used. `notes/MACOS.md` has the design, `notes/MIPS64.md` that of MIPS.

## The runtime, and what upstream's does (read from its x86-64 listing)

Upstream's runtime is x86-64 assembly (`compiler/backend/runtime`, listed in
`build/mounts/listing/src/Launch.antt` and `Routines.antt`). Its `Start` does this, and
`src/Runtime.antt` does the same on every Linux target (seen with `strace` on the M2 guest: the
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

On MIPS the runtime also turns the numbers of errors, the open flags, `struct stat` and the like between MIPS Linux's and
x86-64's, which the libraries know. On macOS another runtime with the same names calls libSystem and does that for
macOS's (`notes/MACOS.md`).

**Temporaries and signals.** Upstream keeps a statement's temporaries below `rsp`, and so did the
first version here. Linux puts a signal handler's frame below the stack pointer (below a
288-byte red zone on x86-64 and, inferred from the ABI, on 64-bit POWER; AArch64 has no red
zone), so on AArch64 a handler would have overwritten them. Now each frame is 256 bytes larger
and the temporaries are the 256 bytes just above the stack pointer; nothing is read or written
below it, except by the sibling's proved code, which the sibling says uses registers only
(inferred: its sources say so; not audited here). No program here installs a handler, so this
was exercised only by the ordinary tests passing with the larger frames.

### Routines and system calls added (all unproved)

| routine | what | Linux call: number on ppc64le / aarch64 (`src/Runtime.antt` has MIPS's) |
|---|---|---|
| `Start` | above | `sysinfo` 116 / 179, `prlimit64` 325 / 261, `rt_sigprocmask` 174 / 135, `rt_sigaction` 173 / 134, `exit_group` 234 / 94 |
| `SystemCall "report"` | a panic's text to the standard error | `write` 4 / 64 (upstream: `pwritev2`) |
| `MapPages`, `UnmapPages`, `RemapPages` | pages for the heap | `mmap` 90 / 222, `munmap` 91 / 215, `mremap` 163 / 216 |
| `Wait`, `Wake` | futexes, for locks | `futex` 221 / 98, `sched_yield` 158 / 124 |
| `Settings`, `IgnoreAction` | data: the runtime's settings, the `SIG_IGN` action (upstream's bytes) | |
| one routine for each call in `src/Numbers.antt` (55) and each older call that it rewrites (14) | arguments narrowed as upstream's table says, then the call | the table there has the numbers |

Which of them has run: `tests/lab/calls.rt`, `kinds.rt`, `files_more.rt` and upstream's `tests/files` call most of the file
routines, the clocks and the errors on each target. A row that no program calls is **inferred** to work.

`tests/abi/calls.py` compares the whole table with Linux's headers, and with what upstream's libraries call:

| | Linux targets | macOS |
|---|---|---|
| names of calls that upstream lets a program make | 301 | 301 |
| with a routine here | 69 | 56 |
| of the 91 that `std` makes itself, with a routine | 44 | 38 |

All 55 rows have the headers' numbers on the three Linux targets. What `std` calls and **no** target has: sockets (36 names), `ioctl`
(2), `flock`, `fcntl_dupfd_cloexec`, `copy_file_range`, `getxattrat`, `setxattrat`, `utimensat` (a file's times), `poll`,
`signalfd4` and `rt_sigprocmask_block` (signals). macOS lacks `sched_getaffinity`, `pipe2`, `preadv`, `preadv2`,
`pwritev` and `pwritev2` too. `results/system-calls.txt` has the full lists. Starting another process isn't in that table.

## Left out, on purpose

- **System calls outside `src/Numbers.antt`**: the section above. A function that names one traps as it starts.
- POWER and MIPS lack floating-point negation, absolute value, `copy_sign` and `mul_add`.
  All targets still lack conversions between floats and 128-bit integers.
- **Division by zero.** The x86-64 `div` faults (SIGFPE), and upstream's word language gives the
  division no meaning then (`CanApply divide b = 0 < b`, `bootstrap/proof/src/Machine/Meaning.antt:67`).
  `divdu`, `udiv` and MIPS's `ddivu` fault on nothing, so `Risc.operate` tests the divisor and traps (SIGTRAP),
  and a command that divides never takes the proved compiler's code, which has no such test. The
  128-bit division loop has no test for a zero divisor.
- A function that cannot be compiled, or that names a runtime routine this runtime lacks, becomes
  a stub that traps if it is called, as in upstream; `build-native.sh` prints how many
  (`<work>/stubs`).
- Nothing checks that the MIR was made for this target: the front end knows one `Target`,
  `x86_64`. All four targets are 64-bit little-endian with the same sizes and alignments for the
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
end doesn't call it. The full front end does, and all of `results/four-targets.txt` but its nine programs
from stage 0 was built with it: there such an index panics (`bowling_night`).)

What does panic, in a `core`-only program: `core`'s own checks. `panic!` in `core` prints
nothing by design (`library/core/src/macros.rt:5`: "These panics print nothing") and aborts;
`unwrap` on `None` goes through `core::panicking::abort_at`, which writes the text with the
system call "report" and aborts. Abort is the `Panic` routine: an illegal instruction.

## Results: the four targets

Every program was built for each target from the same MIR and the same sources, on 2026-12-19, and run by one script,
`results/run-set.sh`. `results/four-targets.txt` has the whole table, and what each target ran on:

| target | machine | programs as expected |
|---|---|---|
| `p64` | a POWER9 (Talos II, Linux 7.3.4, 64 KiB pages) | 38 of 38: all but the last nine of the next table |
| `p64` | qemu-ppc64le 10.1.0, **under emulation** on an x86-64 laptop | 47 of 47 |
| `a64` | Linux 7.0.0 in a virtual machine on an Apple M2, 4 KiB pages | 47 of 47 |
| `mips64` | qemu-mips64el 10.1.0, **under emulation** on the same laptop, with its default processor and with `-cpu R4000` | 47 of 47 on each |
| `m64` | one Mac, an Apple M2 with macOS 15.6, natively | 47 of 47 |

| programs | source | what is expected | status |
|---|---|---|---|
| `bank`, `fraction_arithmetic`, `game_of_life`, `generic_search_tree`, `grades`, `library_loans`, `life`, `lunar_lander`, `maze`, `maze_solver`, `prime_explorer`, `rpn`, `search_tree`, `sequences`, `settings_parser`, `shape_report`, `shapes`, `tic_tac_toe`, `todo`, `word_frequency` | upstream's `tests/first_programs`, unmodified | upstream's `expected.txt` | 0 |
| `bowling_night`, `dungeon_crawl`, `grocery_receipt`, `matrix_product`, `meter_ring_buffer`, `weekly_timesheet` | the same | upstream's `expected.txt`, then a panic, as upstream documents | 132 |
| `threads`, `generic_threads`, `shared_statics`, `locals` | upstream's `tests/dialect` | no output; 20 runs each | 42 |
| `files` | upstream's `tests/files` | its `output` | 0 |
| `hello` | upstream's `tests/dialect/early_return` | its `expected.txt` | 0 |
| `floats`, `pages`, `churn`, `files_more`, `calls`, `kinds` | `tests/lab/` | what the full compiler's x86-64 build of the same source prints | 0 |
| `suite`, `casts`, `const4` | 52 of upstream's small test programs in one; two of its programs | no output | 0, 142, 4 |
| `neg` | the suite with one wrong expectation | it has to fail | 2 |
| `atomics`, `hello_line`, `panic_unwrap`, `deep` | `tests/lab/` | the x86-64 build's output | 0, 3, 132, 133 |
| `divz` | `tests/lab/`: `9 / 0` | SIGTRAP here, SIGFPE on x86-64 ("Left out") | 133 |
| `arm_float` | `tests/lab/arm_float.rt` | Checks both signs of zero, sign copying in both directions and single rounding of fused multiply-add for f32 and f64. Only `a64` and macOS (`m64`) support these operations. POWER and MIPS still hit stubs. | 0 on AArch64 |
| `affinity` | `tests/lab/affinity.rt` | Prints the number of CPUs allowed by Linux. Restricting the process to one and then two CPUs with `taskset` should print 1 and then 2. | 0 on Linux |

The two new regression programs use the full front end and are outside the 47-program counts above.
Of the original 47, the nine from `suite` through `divz` use stage 0's front end (`build-native.sh`).
The rest use the full compiler's front end. Standard error matched byte for byte across targets
in the original runs, including panic messages.

**Functions that aren't compiled** ("stubs": they trap if called). One in `bank`, the same on every target, which upstream's own
small backend for x86-64 leaves out too, and which `bank` never calls. The other programs have none.

**The same files on the POWER9.** The 38 programs there are the very files that ran under qemu (equal sha256). The other nine
executables have run only under emulation; all nine programs ran on the POWER9 as built in round 2 ("Record of the earlier rounds").

**Directory listings** depend on the machine, so they have their own check: `tests/lab/entries.rt` and C's `readdir` gave the same numbers,
kinds, names and order on all four targets (`results/entries.txt`; `p64` and `mips64` under emulation).

**What these runs don't show.** They are tests, and no proof. Races in programs with threads may not show in 20 runs, and qemu's memory is
ordered more strongly than a POWER or MIPS processor's. One or two machines stand for each target.

## What is different on macOS (`m64`)

`notes/MACOS.md` has the design. The runtime calls libSystem, whose interface Apple keeps, and not the kernel. No other
public port of Rattle to macOS was read for it.

**What ran** beside the table above (**ran**; the same M2; `results/macos-m2.txt`, `results/macos-m2-files.txt`): `rpn` and
`word_frequency` with a closed standard output and into a broken pipe, with the statuses and messages of the Linux aarch64
builds; and `tests/lab/entries.rt`, directory listings against C's `readdir` (`tests/macos/entries.c`) in ten directories, with the
same numbers, kinds, names and order in eight. In `/dev`, `readdir` gives no kind for `fd`, and this says directory. `/dev/fd` shows
each process its own descriptors. The header page and the trailer are the bytes that the independent
`tests/macos/macho.py` writes (first step's files).

**What doesn't work yet.** Setting a file's times (`utimensat`), `fcntl`, `ioctl`, `pipe2`, `dup2`, `dup3`,
`gettid`, sockets, signals, processes. A function that names such a call traps as it starts. Whatever the
library reads in `/proc` isn't there. `ulimit -s` is ignored: the first stack is always 8 MiB.

**Where macOS's answer stays its own.** `O_DIRECT`, `O_PATH` and `O_TMPFILE` fail with EINVAL; `O_NOATIME` and
`O_LARGEFILE` are dropped. `sync_all` and `sync_data` are macOS's `fsync`, which doesn't make the drive empty
its cache. A listing has no `.` and `..`, and each entry's position is 0. `getdents64` with a buffer too small for
one entry gives ERANGE, not EINVAL.

**What ran in no test.** `readv`, `dup`, `fchdir`, `umask`, `getppid` and the like, `linkat`'s flag; the other error
numbers; a listing that changes while it is read, or on a file system other than APFS, `devfs` and the
system's own; any macOS but 15.6 (the file asks for 14.4 or later, for `os_sync_wait_on_address`); any Mac
but one M2.

## What is different on MIPS (`mips64`), under emulation

`notes/MIPS64.md` has the register plan, what differs, what qemu can't show (memory order between processors, pipeline
hazards, faults on unaligned addresses, other page sizes), what big-endian would need, and what a Nintendo 64 target would need.
Nothing about this target is proved, and no MIPS hardware has run it. All of its code takes the general path in `src/Risc.antt`.

`tests/mips/` compares the instructions with LLVM's assembler, held to MIPS III, and each operator with a model in Python, and
`tests/mips/level.py` reads every word of an executable. All 48 of today's executables are within MIPS III, with no two
instructions closer than it allows (`results/mips64-level.txt`).

## Where each byte comes from

(Round 2's sources and executables, POWER and ARM only. macOS's function code is ARM's, so what is said of ARM's holds for it inside a
function; its runtime, about which nothing is proved, is another. None of MIPS's code comes from a proved compiler.)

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

The four projects that today's programs were built from, 2026-12-19, with `--no-cache`, exit status 0, nothing rejected and no hole
(`results/nocache-check.txt`):

| target | declarations admitted | not |
|---|---|---|
| `p64` | 502 | 0 |
| `a64` | 494 | 0 |
| `mips64` | 607 | 0 |
| `m64` | 596 | 0 |

That means well-typed, not correct: the theorems among them are only those of `Sound.antt`.

### Earlier checks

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

## Record of the earlier rounds

What follows was written as each round ended. Where it speaks of two targets it means POWER and ARM, and the Talos II is the
POWER9 machine.

### Rounds 1 and 2: stage 0's front end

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

#### How the x86-64 baselines were made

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

### Round 3: the full front end, threads, files, floating point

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
| `listing_tool` (the whole front end as a program, 79 crates) | not built | 4 in round 3 |

`bank`'s one is also left out by upstream's own small backend for x86-64 (**ran**: the same
function, `callee 13897609943367572646` with the same arguments), and `bank` never calls it on
the way to its expected output. The `listing_tool` count records the original round 3 build.
The AArch64 backend now emits FMADD for both `f64` and `f32`, so those two
`mul_add` stubs no longer apply. The other two involved floating-point operations, one with a 128-bit integer.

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

**Known limits at the time of round 3.** 234 of the 302 system-call names in the libraries have no routine; no `mul_add`
and no floats of 128-bit integers; nothing tested on other machines, page sizes or kernels.

**Older executables.** 15 of the 26 `first_programs` executables were built before the last change
to `src/Floats.antt` and `Machine.antt`. Three of them (`rpn`, `bowling_night`, `game_of_life`) were
rebuilt from the final sources for both targets: all six are byte for byte the old ones, and they
ran again with the same results on both machines (**ran**). For the other 12 it is **inferred**.
