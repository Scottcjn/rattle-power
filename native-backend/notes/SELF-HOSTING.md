# Bootstrapping Rattle itself on ppc64le and aarch64: a sized plan

Written 2026-12-19, round 3. A plan, not a result: no multi-hour job was started. Marks:
**ran**, **read**, **inferred**, **unknown**. Nothing is proved.

## What "self-hosting" can mean here, and what blocks each meaning

Upstream's bootstrap (`bootstrap.sh`) has these stages (**read**):

| Stage | What runs | What it makes |
|---|---|---|
| 0 | cargo builds AnTT; AnTT checks the logic, the x86 model and the small backend | the tools |
| 1 | the reference front end (AnTT steps) reads the compiler's source; the **small backend** (AnTT terms) compiles its MIR | `stage1/bootstrap`: the compiler, as slow one-pass code |
| 2 | `bootstrap` compiles the compiler with the compiler's **own** baseline generator | `stage2/rattle` |
| 3 | stage 2 compiles it again, dev preset | `stage3/rattle` |
| 4, 5 | each compiles the next at O3 with a profile; 4 and 5 must be equal | `build/rattle` |

Only stage 1 uses the backend that this folder retargets. Stages 2 to 5 use the compiler's own
generators, which write x86-64 only (notes/FULL-COMPILER.md). So:

- **Level A, "the compiler runs on POWER/ARM"**: stage 1 with this backend gives a `bootstrap`
  executable for ppc64le or aarch64. It is a real Rattle compiler that runs natively, but the
  code *it* writes is x86-64. It can do everything except make programs for its own machine:
  check sources, write MIR, interpret (`rattle interpret`), check proofs if AnTT is there.
  **This is within reach now** (sizes below).
- **Level B, "programs for POWER/ARM are built on POWER/ARM"**: on the target, the full front
  end (level A's binary, or `listing`) makes MIR, AnTT evaluates this backend's terms, and the
  result is linked. This needs **AnTT on the target**, a Rust program. On aarch64 it now exists:
  a sibling project built it natively in the M2 guest, `~/rattle-antt-native/antt/target/release/antt`
  (**ran** `--version` and `file`, 2026-12-19: an ARM aarch64 executable; its build needs 2.0 GB
  of that guest's disk with the toolchain). An earlier version of this note said that AnTT was
  absent there; it isn't on the `PATH`, which is all that had been looked at. On ppc64le I know
  of none (the Talos II had none on its `PATH`; not looked for otherwise).
  Code quality is the small backend's (one pass, every value in memory).
- **Level C, "Rattle bootstraps itself there"** (stages 2 to 5 natively, a fixed point): needs
  the full compiler's backend retargeted, at least `codegen/baseline` and `x86/`
  (36 thousand lines of Rattle; notes/FULL-COMPILER.md). **Not within reach of this work.**

## Sizes from the x86-64 bootstrap

From upstream's finished bootstrap on the laptop. I read `logs/bootstrap.log` beside the
checkout and the modification times under `src/rattle/build/` (reading only). JOBS=6, 10 CPUs
allowed.

| Part | Wall time | How I know |
|---|---|---|
| whole `bootstrap.sh` | 4 h 30 m 44 s; 48,103 s user + 5,437 s system (3.3 CPUs on average); largest process 7.65 GB resident | `time -v` lines at the end of the log |
| stage 0 | about 13 min | start 01:48:29Z to `bootstrap.crates` 02:01:53Z |
| stage 1, reference front end (AnTT steps over 76 crates) | about 2 h 35 m | 02:02Z to 04:37Z (`BuiltIn`) |
| stage 1, survey (43 rounds, 89,418 items listed) | 22.5 min | `Whole.antt` 04:38Z to `Layout` 05:00:35Z |
| stage 1, code (418 pieces) and link | 22 min | to `bootstrap` 05:22:57Z; 110.8 MB; 11 functions not compiled (floats, `to_u128`) |
| stage 2 | 43.5 min | to `stage2/rattle` 06:06:31Z (133.8 MB) |
| stage 3 | 8 min | 06:14:20Z |
| stage 4, stage 5 | 3 min, 2 min | 06:17:23Z, 06:19:14Z |
| disk | stage 1: 4.6 GB (1.1 GB of quoted source, 1.3 GB of AnTT cache); stages 2 to 5: 0.33 to 0.38 GB each | `du -sh` |

Which process reached 7.65 GB is **unknown** (the log has one figure for the whole run).

## Measured here, as pieces of the plan

| What | Result | Mark |
|---|---|---|
| The full front end (`listing mir`, 4 threads, x86-64) over the 79 crates of the `listing` tool, which are the bootstrap compiler's 76 crates less `bootstrap`, plus 4 | 9.1 s, 744 MB resident, 71.3 MB of MIR | **ran** |
| The same for a program with the standard library (bank) | under 2 s, 16.5 MB of MIR | **ran** |
| This backend on a library-sized program, per target, 4 jobs | 60 to 70 s; about 1,000 reachable items in about 20 survey rounds | **ran** |
| The front end itself as a native aarch64 program (level A's first step) | see "The experiment" below | |

So the 2 h 35 m reference front end of stage 1 can be replaced by seconds of the full front
end, now that an x86-64 compiler exists. That is not upstream's trust story (stage 1 exists so
that nothing unproved is trusted), but for a port that is unproved anyway it removes the
longest step.

## The plan

### Step 1. Cross-build stage 1 on the laptop (level A)

For each target: `listing mir` over the compiler's crates with `compiler/cli/bootstrap` as the
program → `terms all` → `quote.awk` → this backend. Expected, at 4 jobs on the laptop:

- MIR: 10 to 15 s (**inferred** from 9.1 s for nearly the same crates).
- AnTT reads about 150 to 300 MB of quoted MIR: 5 to 15 min (**inferred**: 35 MB takes 25 s).
- survey + code: upstream needed 45 min at 6 jobs for x86-64. This backend's code for an
  item is 1.5 to 3 times as many instructions (fixed-size RISC instructions, constants of 4 or
  5 instructions), so **60 to 120 min at 4 jobs** (**inferred**, the weakest number here).
- Total per target: **1.25 to 2.5 hours**, about 5 GB of disk, peak memory **unknown** but
  under upstream's 7.65 GB by the same steps (**inferred**).

Known gaps that this step would meet (each is a "not compiled" line at build time and a trap
with status 133 if the compiler reaches it at run time):

- floats (11 functions in upstream's own stage 1, so the compiler doesn't need them to
  compile itself: **inferred** from stage 2 having worked);
- system calls without a routine here. **ran** `strace -c` of the x86-64 compiler building
  hello: futex, madvise, read, openat, munmap, close, fstat, mmap, rt_sigprocmask, clone,
  mprotect, statx, sysinfo, sched_getaffinity, mremap, rt_sigaction, getrlimit, write,
  pwrite64, renameat2. Several of those are made by the *full* runtime (signal handler for the
  stack guard, `sysinfo`, `mprotect`), which a stage-1 binary doesn't have. From the library's
  side, `sched_getaffinity` (the thread count), `madvise` and `getrlimit`/`prlimit64` are the
  likely ones; only `prlimit64` has a routine here. Adding a row to `Numbers.rows` is a line
  each when the arguments are plain numbers and buffers.
- thread stacks: `Spawn` here maps a new stack for each thread and has no cache. Correct,
  slower.

### Step 2. Run it on the machines

- **M2 VM (4 CPUs, 5.9 GB, 2.3 GB of disk free)**: can run a level-A compiler on programs
  (the front end needed 744 MB for the whole compiler's source on x86-64; **inferred** to be
  similar there). It can compile the compiler's own source to MIR natively. It **cannot** hold
  stage 1's work (4.6 GB of files) or run AnTT on the compiler's MIR with any safety margin if
  that step is the 7.65 GB one, so level B is for programs only, not for the compiler. Disk is
  the first limit.
- **Talos II (64 threads, 31 GB, 21 GB free when I looked)**: memory and cores are enough for
  everything in stage 1, AnTT included, if AnTT is built for ppc64le. It is a loaned machine
  under a "tens of MB, one small job" rule for this work, so nothing of this size was run
  there and none should be without its owner's word. On this backend's code one of its
  cores is 3.4 to 3.8 times slower than one of the M2's: `tests/lab/pages.rt` takes 42 s there
  and 11 s in the M2 VM, `tests/lab/churn.rt` 6.8 s and 2.0 s (**ran**; why was not looked
  into: the code loads every constant in five instructions and keeps temporaries in memory,
  which suits neither, and the POWER9 core is the older design). So times measured in the VM
  should not be carried over.

### Step 3. AnTT on the targets (level B)

aarch64: done by a sibling project, see level B above. ppc64le: to be built; Rust's own toolchain
supports it (**inferred**: not tried here).

Then on the target: `listing` (native) + AnTT (native) + `assemble-native.sh` build a program
with no x86-64 machine involved. What that still needs on the M2 guest, beyond a `listing` that
works there:

1. The AnTT sources of upstream and of this backend that the project file mounts, and the
   scripts with their paths changed (`full-front.sh`, `build-full.sh`, `assemble-native.sh`).
2. An AnTT cache for those modules, made there: whether a cache from x86-64 can be used is
   **unknown**.
3. Room: the guest has 1.7 GB of disk free and 5.9 GB of memory (**ran** `df`, `free`).
   One program's build was not measured for either on its own, so whether it fits is **unknown**.

### Step 4. Level C

Retarget `compiler/backend` (notes/FULL-COMPILER.md has the sizes). Until then every stage
after 1 writes x86-64.

## The experiment (within the limits: one sub-hour job)

To test level A's first step without a multi-hour job, the `listing` tool itself (the whole
front end, 79 crates) is built for aarch64 by this backend and run in the M2 VM on the
library's source, and its MIR is compared with what the x86-64 tool writes.

**Built** (**ran** on the laptop, 2026-12-19, 10:53 to 11:35 UTC): 41 min 59 s at 4 jobs, 42 survey
rounds with at most 6,037 items, 425 pieces of code, largest process 1.67 GB; the executable is
118,489,088 bytes with 4 functions not compiled (two use floats, two are `mul_add`). So a program the size of the compiler goes through this backend in well under the
60 to 120 min estimated above for stage 1.

**Runs, with the same output as the x86-64 tool** (**ran** in the M2 guest, 2026-12-19;
`results/front-native-m2.txt` has the hashes). `scripts/front-pack.sh` gives both tools the same
tar and the same arguments; the x86-64 tool gives the same bytes on repeated runs and with 1 and
4 threads, so equality means something.

| input | aarch64, 4 threads | x86-64, laptop | output |
|---|---|---|---|
| `hello` (`tests/dialect/early_return`) | 95.2 s, 359 MB | 1.4 s, 257 MB | 16.4 MB of MIR, the same; also the same with 1 thread (204.5 s) |
| `bank` | 95.3 s, 356 MB | 1.3 s, 263 MB | 16.5 MB of MIR, the same |
| the tool's own source, 79 crates | 485.5 s, 844 MB | 11.8 s, 744 MB | 71.3 MB of MIR, the same |
| a program with a type error and an unknown name | 94.0 s | 1.4 s | the same messages, status 1 |
| `terms all` on `hello`'s MIR | 64 s | not timed | 94.2 MB of AnTT terms, the same |

So the native tool is 40 to 70 times slower than the x86-64 one here. How much is this
backend's code and how much the processor was not measured; with one thread nearly all of the
time is in the program itself, not in Linux (200.9 s user, 0.1 s system).

What each level still needs:

- **Level A** (the compiler runs there): the front end does. What remains is the same build with
  `compiler/cli/bootstrap` as the program in place of `listing`, 76 crates of which 75 are in this
  build already. From the 42 minutes above, about the same again (**inferred**). Not started. The
  code that it writes would still be x86-64.
- **Level B** (programs are built there): on aarch64 the front end and AnTT both exist natively
  now, and the steps between them (`terms`, then `quote.awk`) have their first half shown above.
  Remaining: the three points of step 3 (sources and scripts placed in the guest, a cache made
  there, room), then one program built in the guest and compared with the cross-built one, byte
  for byte. Nobody has run this backend's terms with the aarch64 `antt` yet. On ppc64le: both a
  ppc64le build of the front end (not made) and an AnTT there.
- **Level C**: as in step 4.
