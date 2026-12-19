# AArch64 back end (Linux)

Implemented and run on Linux. macOS is out of scope for now; the notes on
what a macOS port needs are kept at the end.

Files: `arch.c` (state layout, generated code around the test instruction,
header members, fault capture), `tramp.S` (entry), `insn.h` /
`insn_table.c` (declarative table, encoder, text in the syntax of
`objdump -M no-aliases`), `gen.c` (test plans), `selftest.c`.

## State layout

Slots are 64-bit, in this order:

- slots 0..30: X0..X30
- slot 31: SP
- special: `nzcv` (the four flags in bits 31:28, as `mrs x, nzcv` returns
  them; every other bit is zero)

So `hx_arch_ngpr = 32`, `hx_arch_nspecial = 1`. PC is not a slot: the
harness places the instruction itself (see "PC-relative results"). FP/SIMD
state is out of scope for the first milestone.

## Which registers a test may use

All of them, with one floating exception per test:

- **One base register per test**, chosen among X0..X30 and never a
  register the instruction names, holds the address of the shared block
  while the instruction runs. Its value before and after is the block
  address and is recorded like every other register (`"base"`). The parent
  rejects a run in which it changed. **SP is never the base.**
- **SP carries test values**, any 64-bit value: unaligned, zero, all ones.
  That is safe because no test instruction accesses memory (the alignment
  of SP is only checked when SP is the base of a memory access), the
  generated code addresses the block through the base register only, and a
  fault is delivered on the alternate signal stack.
- **X18, X29, X30, X16, X17 carry test values.** For Linux user programs
  X18 is an ordinary register (it is the "platform register" of the
  procedure-call standard and is reserved on macOS and some other
  systems). The thread pointer is in a system register, so, unlike r13 on
  POWER, no general register needs rebuilding before the signal handler's
  C code runs; the signal entry is plain C.
- **No register is excluded on Linux.** A scratch register (X0, or X1 when
  X0 is the base) is used by the generated code before the registers are
  loaded and after they are stored; during the test it holds its test
  value.

The generated code: save the return address, move the block address into
the base, load the flags and SP through the scratch register, load X0..X30
except the base, **the instruction under test**, store X0..X30, then SP and
the flags through the scratch register (none of these instructions changes
the flags), write the completion mark, restore the host SP and return.

## Register 31

In A64 register number 31 means the stack pointer in some operand
positions and the zero register in others. The table says which for every
register field (kinds `K_RD_SP` / `K_RN_SP` against the rest), the text
shows it (`sp`/`wsp` against `xzr`/`wzr`), and it is tested as its own
classes: `reg31-sp` and `reg31-zr` put 31 into one register position at a
time, `reg31-all` into every position at once. Where 31 is the zero
register the recorded SP holds an unrelated value that must be neither
read nor written.

## PC-relative results (ADR)

`adr` produces the address of the instruction plus an offset. So that
traces do not depend on where the code page was mapped, the trace writer
subtracts the address of the instruction under test from the final value
of the destination register and marks the record with
`"pcrel":{"gpr":[n]}`. A replay therefore runs the instruction at PC = 0.
The initial values and all other registers are stored as they were. (With
the zero register as destination nothing is marked.)

## Instruction subset (118 table rows)

X and W forms are separate rows (`_x`, `_w`). add/adds/sub/subs with
immediate, shifted register and extended register; adc/adcs/sbc/sbcs;
madd/msub, smulh/umulh; udiv/sdiv; lslv/lsrv/asrv/rorv;
and/bic/orr/orn/eor/eon/ands/bics with shifted register; and/orr/eor/ands
with bitmask immediate; movn/movz/movk; sbfm/bfm/ubfm; extr;
rbit/rev16/rev/rev32/clz/cls; csel/csinc/csinv/csneg; ccmn/ccmp with
register and immediate; adr; mrs/msr of NZCV.

Not in the corpus by design: loads and stores, branches, `svc` (nor `hvc`,
`smc`, `brk`), FP/SIMD, system registers other than NZCV. The generator
can only emit table rows and every word passes `a64_valid()`, which
rejects the unallocated encodings inside those rows (shift kind 3 in
add/sub, shift amounts and bit positions of 32 and above in W rows, extend
shifts above 4, bitmask immediates with no element or a full run, N=1 in a
W row, the third and fourth quarter in a W move-wide). The self-test alone
uses four words outside the table (`nop`, the permanently undefined word
0, `brk #0`, `b .`).

Aliases are tested through their real encodings (class `alias-form`):
neg/negs, cmp/cmn, ngc/ngcs, mov/mvn, tst, mov with bitmask immediate,
mul/mneg, cinc/cinv/cneg, cset/csetm, ror by immediate, mov to/from SP.

## Executable memory and cache flush (Linux)

`mmap` read+write, write the code, `mprotect` to read+execute, then
`__builtin___clear_cache(start, end)`.

## CPU check and identification

The table uses only instructions every AArch64 processor has, so
`hx_arch_check_cpu` accepts every CPU. The header records the
`/proc/cpuinfo` identification lines, `midr_el1` of every CPU from
`/sys/devices/system/cpu/cpuN/regs/identification/`, `AT_HWCAP`/`AT_HWCAP2`
and the DMI vendor and product strings (this is where a hypervisor shows).

## Notes for a macOS port (not implemented)

- `hx_arch_check_cpu`: `sysctlbyname("hw.optional.*")`; header:
  `machdep.cpu.brand_string`.
- SP must stay 16-byte aligned at all times a signal may arrive on macOS;
  the alignment rule then decides which SP values are legal inputs, and
  the restriction must be stated in the trace header.
- X18 is reserved by the platform on macOS: the kernel may change it
  across a context switch. It must be excluded from tests there and the
  exclusion stated in the header.
- Executable memory: the mapping must be created with `MAP_JIT` (and the
  binary needs the `com.apple.security.cs.allow-jit` entitlement when
  hardened). Writing is bracketed by `pthread_jit_write_protect_np(0)` ...
  `pthread_jit_write_protect_np(1)` (the switch is per thread), followed
  by `sys_icache_invalidate(start, len)`. `mprotect` to toggle W/X on such
  a mapping is not the supported route.
- macOS has no `MAP_FIXED_NOREPLACE`; the address hints in
  `common/isolate.c` are only preferences and already fall back.
