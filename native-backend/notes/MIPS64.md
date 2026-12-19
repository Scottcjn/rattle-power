# 64-bit MIPS (`mips64`)

One of the native backend's four targets: 64-bit little-endian MIPS, Linux, the n64 system-call
interface. Nothing about it is proved. What has run has run under emulation (`qemu-mips64el`) only;
no MIPS hardware has run any of it. A Nintendo 64 target is meant to follow, so the code stays within
MIPS III, the level of that machine's VR4300.

(The short name is `mips64`, because `m64` is the macOS target's.)

## What is shared and what is new

| shared with the other Linux targets | new |
|---|---|
| upstream's front end, MIR and statement compiler | `targets/mips64/Encode.antt`: MIPS III instructions as numbers |
| `src/Risc.antt`, `Calls`, `Atomics`, `Floats`, `Runtime` | `targets/mips64/Machine.antt`: registers, operators, jumps, atomics, floats, system call |
| the derived `Control`, `Program`, `Linker`, `Survey` | `targets/mips64/Sound.antt`: says that no command goes to a proved compiler |
| the linker's layout, with 64 KiB pages (Loongson kernels use 16 KiB, others 4 or 64) | `src/Order.antt`: the byte order of what the backend writes into the file |

There is no proved compiler for MIPS, so every command takes the general path in `Risc`
(`plainly`, `into`), which the other targets use only for what their provers don't cover.

What this target brought to the shared files: a third column in `Numbers` and `Abi`, a third argument of `M.pick`, and
three names that every `Machine` now has:

- `late_constant`: a number that isn't known when the survey measures code, so its code has one
  size. `constant` on POWER and ARM has one size anyway. On MIPS it is as short as the number allows.
- `answer`: what stands after a program's own system calls. Nothing on POWER and ARM.
- `big_endian`: see "Byte order".

The executables for POWER, ARM and macOS didn't change by a byte (`results/merge-identity.txt`).

## Registers

| register | use |
|---|---|
| `$4` to `$11` | work registers; a word is computed in `$4`, an operator's second operand is in `$5` |
| `$4` to `$9` | arguments, as Linux takes them |
| `$2` | result, and the number of a system call |
| `$25` | a call goes through it |
| `$12` | address of a result that goes by address |
| `$13`, `$14` | free at a function's entry (the prologue's) |
| `$1`, `$3`, `$24`, HI, LO | scratch inside one operation |
| `$10`, `$11`, `$25` | also scratch inside an atomic |
| `$29`, `$30`, `$31` | stack pointer, frame pointer, return address |
| `$23`, `$22`, `$21` | the executable's first byte, the thread pointer, the stack limit; never written by compiled code |
| `$f0`, `$f2`, `$f4`, `$f6` | floats, inside one operation; only even ones, so it doesn't matter whether odd ones exist |

The calling convention is the backend's own, the same shape as on the other targets (`Calls.antt`
draws the frame). Values pass as bit patterns in the general registers. It isn't n64's C convention.

The thread pointer is a plain register that the runtime sets, so nothing needs `rdhwr`, which is a
release 2 instruction (Linux emulates it on older processors).

## Where MIPS differs

- **Delay slots.** Every jump and call has a `nop` after it, and the pair counts as one jump of 8
  bytes. Filling the slots is left for later.
- **Reach.** A conditional branch reaches 128 KiB each way, and jumps inside a function use the same
  instruction. A function that needs more is left uncompiled and the build lists it as a stub.
- **No flags.** Comparisons give 0 or 1 in a register, which is what `Words` asks for. Carries in
  128-bit sums come from comparisons in upstream's words.
- **HI and LO.** MIPS III asks for two instructions between a read of them and the next multiply or
  divide; two `nop`s follow each read. A divide doesn't trap on 0; `Risc` tests for it first.
- **32-bit values** are kept with zeros above them, as `Words` wants, so a load of 32 bits clears
  the sign that `lw` copies. `sc` and the shifts of 32 bits get what they need inside the atomics.
- **Unaligned addresses.** `Risc`'s copy loops move 8 bytes at a time between places of any
  alignment. MIPS faults on that (Linux may repair it, slowly), so every access that isn't to a spill
  slot uses `ldl`/`ldr`, `lwl`/`lwr` and their stores, or single bytes. Spill slots use `ld` and `sd`.
- **Atomics.** `ll`/`sc` exist for 4 and 8 bytes. One and two bytes change part of the word that they
  lie in. A `sync` stands before each `ll` in the loop and after the loop, which also is what some
  Loongson processors need.
- **Linux.** Numbers start at 5000. An error is a positive number with `$7` set. The numbers of
  errors, 8 of the flags of `open`, `MAP_ANONYMOUS`, the requests of `rt_sigprocmask` (1 to 3), the
  size of a signal set (16), `struct sigaction` and `struct stat` are MIPS's own. The runtime turns
  all of them into x86-64's on the way back, since the libraries know those. Linux keeps none of `$1`,
  `$3`, `$8` to `$15`, `$24`, HI and LO across a system call; the runtime reads none of them after one.
- **Floats.** A NaN is quiet on these processors where it is signalling elsewhere, so an operation
  that makes one gives the other targets' positive quiet NaN. Conversions to integers test the range
  first and don't rely on the hardware's answer outside it. There is no fused multiply-add in the
  backend on any target (`mul_add` is uncompiled).

## Checks

- `tests/mips/encoder.sh`: random uses of each instruction in `Encode.antt` against
  `llvm-mc -mcpu=mips3`.
- `tests/mips/level.py`: every word of an executable's code must decode as MIPS III, and no two instructions may
  stand closer than MIPS III allows (compare and branch, moves to and from float registers, HI and LO).
- `tests/mips/operators.sh`: each operator, load, store, atomic and float operation of `Machine`, on
  edge cases and random values, against a model in Python.
- The programs themselves, under qemu's default processor and under `-cpu R4000`, which has nothing
  newer than MIPS III.

## Results, under emulation (qemu) only

All 47 programs that every target runs, upstream's 26 `first_programs` among them, give the expected output and status, under qemu's
default processor and under `-cpu R4000` (`results/four-targets.txt`; the first runs are in `results/*-qemu-mips64el*.txt`). What a program writes to
the standard error, a panic's message for one, is the same as on the other targets. `bank` has one function that isn't compiled, the same one as on POWER.
`results/mips64-level.txt` has the level check of all 48 executables (those and `entries`).

`files` and `floats`, built for POWER and ARM from these sources, are byte for byte what the sources before this target
give. AnTT admits every declaration of this project without its cache (`--no-cache`, 2026-12-19): 607 (`results/nocache-check.txt` has all
four targets). That means that the code generator is well-typed, and no theorem about it.

Code is 1.6% larger than POWER's for `floats` (1,274,844 bytes and 1,255,280). `pages`, which is mostly loads and stores
through pointers, took 5 min 29 s beside 1 min 51 s for POWER's build under qemu on the same laptop. The unaligned pairs, `ldl` and `ldr`,
are the likely reason, and that wasn't measured. Release 2 instructions would not change that.

## What qemu doesn't show

User-mode emulation is kinder than a processor. These need real hardware:

- **Unaligned accesses** succeed under qemu. A place that should have used `ldl`/`ldr` and didn't
  would only be slow on Linux, and would stop a machine without Linux's repair.
- **Pipelines.** qemu has no hazards: not HI/LO, not a compare followed at once by `bc1t`, not a move
  to or from a float register followed by its use. `Machine` puts `nop`s there, and `level.py` looks for places without.
- **Memory order** and `ll`/`sc` between processors. qemu runs `sc` as a compare-and-swap, on an
  x86-64 host, whose order of memory is strong. The thread programs say little about a missing `sync`.
- **System calls** leave `$1`, `$3`, `$8` to `$15`, `$24`, HI and LO alone in qemu. Linux doesn't promise it.
- **Pages** are 4 KiB here. 16 and 64 KiB are not tested.
- **The stack.** qemu maps all of it at the start, so `ClaimsStack` never finds a part that Linux
  would refuse, and how Linux grows it is not tested.
- **Invalid `how`.** `ClaimsStack` relies on `rt_sigprocmask` reading the set before it looks at the
  request, as Linux does. qemu translates the call, so its answer says nothing about Linux's.
- **Floats.** Processors may hand numbers below the smallest normal one, and large conversions, to
  Linux, which finishes them. qemu does all of it itself.
- **Instruction cache.** Nothing here writes code while it runs, so nothing should depend on it.
- **NaNs.** The executables say that they have the older encoding. A kernel or processor with only the
  2008 one refuses them, as qemu's `I6400` does. Release 6 dropped instructions that are used here too.

## Byte order

`Machine.big_endian` is the parameter. The ELF header, the list of pointers, the digits of constants
and the words of instructions follow it through `src/Order.antt` and `Machine.stored`. All targets
set `false`, and nothing has been built or tested with `true`. It isn't enough for a big-endian
executable. What is missing, from reading upstream (paths below `rattle/`):

**The language and the logic are ready.** Byte order is a field of `Target`
(`third_party/minirust/logic/semantics/language/src/Target.antt:33`), numbers in memory follow it
(`Bytes.antt:74`), a 64-bit big-endian target is among the tests
(`logic/semantics/language/tests/src/Targets.antt:22`), and crates are proved for every valid target
(`logic/README.md:42`; `core` needs 64-bit pointers, which this target has).

**The backend, shared code:**

1. A narrow value lies in a home of 8 bytes and moves as 8 bytes: `bootstrap/backend/src/Statements/Calls.antt:50`,
   `:52`, `:56`, `:59-62`, `:119-120`, and the same in our `src/Calls.antt` (`put`, `word_in`,
   `keep_result`, `receive`, `as_word`). Little-endian, the value is the low bytes of that word, and what is
   above them doesn't count. Big-endian it would be the high ones, and the wrong bytes are read **with
   no error**. Each needs the value's width. The status that `main` returns is one case: today it has
   leftovers above its low byte, which Linux drops.
2. Integers of 128 bits put the low half first: `bootstrap/backend/src/Objects.antt:81`,
   `Commands.antt:144-148`, our `Risc.plainly` (`store_long`).
3. `bootstrap/backend/src/Data.antt:35-37`, `:71`, `:114`, `:179` lay constants out low byte first.
   The derived `Data` follows `Machine`. `by_semantics` (`:92-95`, `:117`) follows the MIR's own target,
   so both have to agree.
4. The pointers' records and the ELF header (`Linker/Slots.antt:79-83`, `Linker/Header.antt:17-40`):
   done in the derived copies.

**The front end.** It only knows x86-64:

5. The target is fixed in `bootstrap/backend/src/Index.antt:37`, `bootstrap/assemble.sh:96-97`,
   `reference/src/Program/Linking.antt:31` and `reference/stage0/src/Lib.antt:368`, and
   `target_endian = "little"` in `compiler/syntax/expand/src/conditions.rt:149`.
6. Constants are evaluated low byte first: `compiler/interpreter/src/language/bytes.rt:73-94`. A constant
   that looks at a number's bytes would be wrong in the MIR already, with no error.

**The libraries:**

7. `library/core/src/num/endian.rt:4` and on: `to_ne_bytes`, `to_le`, `from_be` and the rest are
   written, and have contracts, for little-endian ("Every target that has a backend puts the least
   significant first"). `num/float_parts.rt:53-77` and `num/wrappers/methods.rt` follow it.
8. `std` reads Linux's structs a byte at a time, low first: `library/std/src/fs/status.rt` (and
   `specs/System/Fs/Status.antt:30`), `fs/times.rt:82-83`, `time/clock.rt:114`, `:127-128`, `io/pipe.rt:27-28`,
   `signal.rt:163-171`, `net/encoding.rt:23-47`, `net/socket/address.rt:35`, about 30 clauses in
   `os/linux.rt`, and in `library/third_party/rust/std/src`: `fs/directory.rt:109`, `:245`, `net/socket.rt:102-103`, `:140`,
   `:204-205`, `:227`, `:237`, `:305`, `net/socket/options.rt:131-250`, `net/udp.rt:278`. A machine with no Linux
   needs none of these.

**The optimizing compiler** (not used here, and it would come later): `compiler/backend/link/src/elf/format.rt:21-22`, `:105-124`,
`compiler/backend/link/specs/Internal/Elf.antt:46-60`, `compiler/backend/object/specs/Code.antt:21-23`, `:59`,
`compiler/backend/object/src/relocation.rt:247`, `stubs.rt:167`, `compiler/backend/x86/assembler/specs/Machine.antt:76`,
`compiler/backend/codegen/optimizing/passes/simplify/src/walk/memory/parts.rt:60-92`, `walk/bytes.rt`.

**Fine as they are:** the format of MIR files (low byte first on any target), hashing, searching and
sorting through `library/core/src/slice/loading.rt`, `num/bits.rt:63-113`, `num/wide.rt:80-98` and
`simd/bytes.rt:42-56`, and `bootstrap/backend/src/Statements/Bulk.antt:34-35`.

No document promises little-endian memory to programs; `docs/REFERENCE.md:44` only says that x86-64
Linux is the target. The third-party crates, `compiler/lower` and the driver were sampled, not read
through. So: big-endian is sound for the language, and not for today's backend, front end and `num`.
The first tests should be a `u8` result of a constant call, a `u32` constant argument, a static with a
`u32` and an `f32` in a struct, a `u128` static, and `[1u8, 0]` read as a `u16`, both in a constant and
at run time (256, not 1).

## Nintendo 64

The machine: a VR4300 (MIPS III, 64-bit registers), big-endian, 4 MB of memory or 8 with the
expansion, and no operating system. Programs run in kernel mode at sign-extended 32-bit addresses from
0xffffffff80000000 (cached). Our toolchain's `n64.ld` puts code at 0x80000400. Nothing has been built for
it. Facts about the processor here that don't come from an experiment are from memory and need checking.

**What fits already**

- The instructions: `tests/mips/level.py`. GNU's disassembler, held to `mips:4300`, also accepts the code.
- No `rdhwr`, no thread pointer from a kernel, no odd float registers, so the FR bit doesn't matter.
- 64-bit operations work in kernel mode whatever KX is, and all addresses come from `$23`, `$29` and
  `$30`, which hold sign-extended values, so sums of them stay so. Nothing builds an absolute address.
- The stack test compares without sign, which is right at those addresses too, as long as the stack
  doesn't end at the top of the address space.

**Sizes.** `hello` has 218 functions, 229,628 bytes of code, 367 of constants, 1,096 of data and 4,320 of zeros,
so about 236 KB of memory and 232 KB of cartridge, plus a stack. It runs (under qemu) with a limit of 32 KiB for the
stack and stops with the overflow trap at 16. Its ELF file is 524,288 bytes only for the 64 KiB
alignment of segments. Programs with threads or a heap are 0.5 to 1.6 MB of code with 121 KB of zeros. The code isn't
optimised: each value goes through the stack.

**What stops a small program in 4 MB with no operating system**

1. *The entry.* `Start` expects Linux's stack: arguments, environment, pairs of numbers. It calls
   `sysinfo`, `prlimit64` and `rt_sigprocmask` to size the stack. It has to be another routine: set
   `$29`, `$21` (the stack's lowest address and 4,112 above it), `$22` (0) and `$23`, fill in pointers,
   clear zeros, call `main`.
2. *The heap.* `library/heap` takes segments of 2 MiB at multiples of 2 MiB (`src/size.rt:7`) and may ask for 4 MiB
   to find one, blocks over 258,048 bytes in multiples of 512 KiB (`src/alloc.rt:20`, `size.rt:23`), and 115 KB of
   statics. One segment fits in 4 MB, if the program, its data and its stack fit below 2 MB; the second never does.
   The target needs a small allocator of its own.
3. *Addresses look negative.* The runtime takes a negative answer for an error (`zero_if_error` in `map_code` and
   `remap_code`, the test in `spawn_code`). Every address on this machine is negative. Those routines
   have to be replaced, and must not test that way. Inside `Risc`, `Calls` and the linker no test of that kind was found.
4. *Layout.* Segments at multiples of 65,536, one page for headers, 64 KiB between zeros and thread locals, and a
   pointer list that is applied at the start. With a fixed address, the linker could fill the pointers in, drop the
   list and use an alignment of 16. The ELF file has to become a raw image for the cartridge.
5. *The stack.* 4,112 bytes are reserved below the limit (`Runtime.reserve`), for panics and the runtime, and
   `Start` takes 2,048. Both fit. A thread would get 64 KiB for its locals alone, but threads aren't needed at first.
6. *Output and the end.* `Panic` writes to file 2, the trap is a `break` that Linux turns into a signal, and
   `exit` has to become a loop. Writing goes to the screen or to a debug port.
7. *Exceptions.* Handlers for `break`, for an address error and for the float unit's "unimplemented operation" are
   ours to write. The VR4300 raises the last one for numbers below the smallest normal one, unless FS in
   FCR31 makes them 0 (then results differ from Rattle's semantics), and for conversions between 64-bit integers and
   floats above about 2^53. `Machine`'s conversions test the range of the integer, not this one.
8. *Byte order*: the section above.

**The layer to replace.** All of Linux is in `src/Runtime.antt`, `src/Numbers.antt`, `src/Abi.antt` and in
`Machine.system_call` and `answer`. The other modules reach it only by the names of routines. A bare
machine needs another `Runtime` with the same names: `Start`, `Overflow`, `Panic`, the report, pages, and no more for a
program that has no threads and no files.

**Open questions**

- `hello` uses `std`. How much of its 218 functions goes away with a `no_std`-style program that writes through
  one function of ours?
- Early VR4300s are said to have an error in a multiplication that follows another float multiplication. Does our code, which
  has moves between them, ever meet it?
- Do `ll`/`sc` work as they should on the machine's uncached addresses, and do we want atomics there at all, with one processor?
- Pointers stay 64 bits wide, which costs memory but needs no change in `core`. Is that worth it in 4 MB?
- Which comes first: big-endian under `qemu-mips64` (Linux, so that everything above can be tested against
  expected outputs), or the bare machine? The first is the cheaper way to find errors of byte order.
