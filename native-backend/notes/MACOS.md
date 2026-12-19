# macOS on Apple silicon: design

Written 2026-12-19, before the code; only this paragraph and the last three sections were changed after it. All of it was built as described. The target is called `m64`. It is the bootstrap backend of this
folder for native macOS on arm64: a Mach-O file that macOS's own loader starts, with no Linux and no
virtual machine. Nothing about this target is proved beyond what the shared aarch64 word compiler
already has (last section).

Facts marked **M** were measured on an Apple M2 with macOS 15.6 by `tests/macos/facts.c`, `facts-files.c` or
`tests/macos/macho.py`. The rest are from the macOS 15.5 SDK's headers (see `PROVENANCE.md`).

## What differs from Linux

| Matter | Linux aarch64 | macOS arm64 |
|---|---|---|
| File | ELF, static PIE | Mach-O, `MH_PIE`, `__PAGEZERO` of 4 GiB. A fixed low `mmap` fails with ENOMEM (**M**) |
| Signature | none | must be signed; an ad-hoc signature is enough (**M**) |
| Kernel interface | `svc` with stable numbers | libSystem's functions; the numbers are not a public interface |
| Failure | negative errno as the answer | -1 and `errno`, with other numbers from 35 up and for 11 |
| Entry | stack pointer at argc | a C function: argc, argv, envp, apple in X0 to X3 |
| argv, envp | two lists, one after the other | the same, with argc just below argv (**M**) |
| Page | 4, 16 or 64 KiB | 16 KiB (**M**) |
| First stack | grows to the limit | about 8 MiB (soft limit 8,372,224 bytes) (**M**) |
| Wait and wake | `futex` | `os_sync_wait_on_address` and others, public since macOS 14.4 |
| Thread | `clone` | `pthread_create` |
| Moving pages | `mremap` | nothing like it |
| `mmap` flags | private, anonymous: 0x22 | 0x1002 |
| Clock numbers | monotonic is 1 | monotonic is 6; 8 does not count sleep |
| `struct stat`, `open` flags, `AT_` numbers | Linux's | all different |
| X18 | free | reserved |
| `udf`, `brk` | SIGILL 132, SIGTRAP 133 | the same (**M**) |

`os_sync_wait_on_address` fails with EFAULT on a page that is mapped but was never touched (**M**; its
header says that the error can be transient). So the runtime reads the word just before it waits.

## What stays shared with Linux aarch64

- **Machine.** The same file, `targets/a64/Machine.antt`. Its instructions don't depend on the system.
  X26 to X29 and SP, which hold the backend's own values, are kept by every C function, and X18 is not used.
  Its Linux words (`system_call`, `answer`, `exit_code`, `pick`) are not used here.
- **Everything above it**: Risc, Calls, Control, Survey, the pieces, the layout in 65536-byte pages.
- **Of the runtime**: the list of pointers, the search for the arguments and the environment, and the
  helpers that put words in argument registers. `setup-macos.sh`, which `setup.sh` runs, copies `src/Runtime.antt` to the new target
  as `LinuxRuntime`, and the target's own `Runtime` uses those parts of it. A number that the survey can't know yet goes
  through `Machine.late_constant`, as in every runtime here.

## What is new

**Linker** (`Linker/Header.antt` of the target, and one more piece).
The image keeps its layout; each segment is a range of it, at 4 GiB plus its offset:

| Segment | Holds | In the file |
|---|---|---|
| `__TEXT`, r-x | header page, list of pointers, read-only data, text | yes |
| `__DATA`, rw- | variables | yes |
| `__DATA`, the rest | zeros, thread locals, and one page for the imports | no, zeros |
| `__LINKEDIT` | the trailer: the list of imports for dyld, then the signature | yes |

dyld writes each imported function's address in its slot of the page for imports before the program starts
(opcodes of `LC_DYLD_INFO_ONLY`; they may name a slot in zero-filled memory: **M**). The only library is
`libSystem.B.dylib`. The program's own pointers are still filled in by `Start`, so dyld has nothing to
rebase. The file is written unsigned; `codesign -s -` signs it on a Mac.

**Runtime** (`targets/m64/Runtime.antt`). A routine makes a frame record, loads the function's address from
its slot into X16 and calls it. A shared routine turns -1 and `errno` into Linux's negative number, which is
what upstream's library expects. No variadic function is called in this round. (`open`, `openat`, `fcntl`
and `ioctl` are variadic: their last argument goes on the stack.)

- *Start* keeps the arguments, maps a stack of the usual 8 MiB, switches to it and calls `main`.
  Linux's version grows into what `ulimit -s` allows; this one doesn't ask.
- *The reserve* below each stack's limit is 64 KiB, not 4 KiB, since libSystem's functions run there.
- *Spawn* maps a region as on Linux, then starts a detached pthread that switches to it. At the end it goes
  back to the pthread's own stack, unmaps the region and returns.
- *RemapPages* always answers null. Upstream's `remap_pages` may "give null for no reason", and the heap
  then copies.

**Numbers** (`targets/m64/Numbers.antt`): which of Linux's calls have a routine here. A function that names
another has no code and traps as it starts, as on the other targets. This round has only the calls whose
arguments mean the same on both systems, and the clocks.

## Files by path (the second step)

- **Arguments.** Each row of `Numbers` has a list of changes: AT_FDCWD (-100 there, -2 here), a flag word
  moved bit by bit, or an argument put to 0. A flag that is in no table and not on the list to ignore makes the call
  fail with EINVAL, so nothing is dropped in silence but what the list names.
- **`openat`** is variadic in C. Apple's convention puts such arguments on the stack, so the mode is stored at the
  stack pointer.
- **`fstat`, `newfstatat`, `statx`**: the C function fills macOS's struct on the stack, and the routine writes
  the one that upstream's library reads: x86-64's `struct stat`, or `struct statx`, with the time of creation. macOS's device
  number is 8 bits of major and 24 of minor (**M**), and is put in Linux's form.
- **`getdents64`** is `getattrlistbulk`, a public call that goes on where it stopped, as Linux's does, and needs no
  state in the program; `readdir` would need a `DIR` for each descriptor. Each of its entries has 44 bytes before the
  name and Linux's has 19, so the routine rewrites them in place from the first on. Entries of APFS, `devfs` and the
  system's own volume were compared with `readdir`'s.
- **The older calls** (`open`, `stat`, `mkdir`, `unlink`, ...) use the Linux targets' table `olds`.
- **`getcwd`** gives the length with the 0, as Linux does, not an address.

## Left for later

Sockets, signals, processes, `fcntl`, `ioctl`, pipes, a file's times; `ulimit -s`; signing without a Mac; macOS
before 14.4; the CPU kinds that need arm64e.

## Tested and proved

Proved: nothing new. The shared word compiler's theorem is about its A64 model, and it covers the same words
here as on Linux. No model here knows Mach-O, dyld, libSystem, threads or macOS's structs and flags.
Tested: the 47 programs that every target runs, upstream's 26 `first_programs` among them, ran natively on one Mac with macOS 15.6,
with the expected output (`results/four-targets.txt`). The README's section on macOS says what else ran, and what
no test reached.
