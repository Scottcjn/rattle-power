# The running backend against the proved pieces: addresses, the stack pointer, one code

Written 2026-12-19, round 3, for a later decision by the lab's owner. **Nothing in the running
backend's convention was changed for this.** Marks: **ran**, **read**, **inferred**. The proof
siblings' side is read from `a64-model/README.md`, "Tenth round",
item (4); nothing was copied from it but the facts in the table.

## 1. Where things land, against upstream's 2^47

Upstream's proofs take every address to be below 2^47 (`is_low`, `Fits`), which is x86-64
Linux's user space.

Measured on the two machines (**ran**; `tests/addresses/low.c`, output in
`tests/addresses/ppc64le.txt` and `aarch64.txt`; and `/proc/PID/maps` of this backend's own
`full-pages` executable while it ran, twice on each):

| | Talos II, ppc64le, Linux 7.3.4, 64 KiB pages, radix | M2 guest, aarch64, Linux 7.0.0, 4 KiB pages, 48-bit addresses |
|---|---|---|
| first stack | 0x7fff_e…: **below** | 0xffff_f…: **not below** |
| this backend's executable (position independent) | 0x7fff_85cb_0000, 0x7fff_b7aa_0000: **below** | 0xfb21_7f5e_0000, 0xed3b_f4dd_0000: **not below** |
| its `MapPages` regions (no hint) | 0x7fff_8…: **below** | 0xfb21_7…, 0xed3b_e…: **not below** |
| a C program built position independent | 0x1_0693_08d4: below | 0xac29_6d75_0900: **not below** |
| a C program built at a fixed address | 0x1000_0bfc: below | 0x40_0798: **below** |
| `mmap` with a free hint of 2^36 | the hint: below | the hint: below |
| `mmap` with a hint that is taken | elsewhere, 0x7fff_…: below | elsewhere, 0xe81a_…: **not below** |
| `mmap` with `MAP_FIXED_NOREPLACE`, taken / free | fails / the address | fails / the address |
| 64 GiB reserved at a hint of 2^40 | the hint | the hint |

So:

- **On this POWER kernel everything is already below 2^47**, with nothing done. Linux for
  64-bit POWER gives addresses at or above 128 TiB (2^47) only to a caller that asks for one
  with a hint (**read** from memory of the kernel's documentation, not looked up; the
  measurements agree: the largest address seen is 0x7fff_f920_fdfe). Whether a kernel built
  another way (4 KiB pages, hash MMU) does the same is **not measured**.
- **On AArch64 with 48-bit addresses nothing is below 2^47 by default**: the first stack, a
  position-independent executable, and every mapping without a hint.

### Could this runtime keep everything below 2^47 on AArch64? Yes, with four changes

1. **The executable**: link it at a fixed address (`ET_EXEC`, first byte at, say, 2^22) in
   place of position independent. The linker's header (`Linker/Header.antt`, patch 0002) and
   the layout's base are the places. The image register is found from the program counter in
   `Start`, so compiled code doesn't change. Cost: no address randomisation for the image.
   **inferred** (the C program at a fixed address shows that the kernel honours it).
2. **Pages** (`MapPages`, `RemapPages`): pass a hint, and do not trust it: a taken hint falls
   back to above 2^47 (measured). Either `MAP_FIXED_NOREPLACE` at an address that the runtime
   picks from its own counter (it fails cleanly if taken; then try the next), or check the
   answer and unmap and retry. `mremap` may move a region, so `RemapPages` needs
   `MREMAP_FIXED` with a chosen address, or a new mapping and a copy.
   A simpler shape: reserve one large span below 2^47 at start (64 GiB at 2^40 worked on both
   machines, `PROT_NONE`, `MAP_NORESERVE`) and hand pages out of it. That is a small
   allocator in the runtime, which upstream's doesn't have.
3. **The first stack**: the kernel puts it at the top of the address space and a program
   can't choose that. `Start` has to map its own stack below 2^47 and move to it, as `Spawn`
   here already does for other threads and as the sibling's option (a) does. The program's
   arguments and environment lie on the kernel's stack, so their addresses stay above 2^47
   unless `Start` copies the strings down (a few hundred lines of runtime; **inferred**).
4. **Thread stacks** (`Spawn`): the same hint or the same span as 2.

What cannot be moved: the vDSO and `[vvar]`, which the kernel maps high. This backend never
calls into them. The `auxv` pointer that `Start` reads is on the kernel's stack: read once,
before the move.

None of this is done. As the runtime stands, **no AArch64 executable of this backend meets
`is_low`**, and every POWER one happens to on this kernel.

## 2. The A64 stack pointer and the multiple of 16

The fact (**ran**, in the M2 guest): a load through SP when SP is not a multiple of 16 is a
SIGBUS (a 12-line C test with `sub sp, sp, #8; ldr x9, [sp]`).

This backend uses SP as upstream's stack pointer. How it stays a multiple of 16:

| Where SP changes | By how much | Why a multiple of 16 |
|---|---|---|
| the kernel's first value | | the kernel's guarantee |
| `Start` | down by `own_frame` = 2048, then set to the entry value it saved | constants |
| a function's prologue | down by `plan.size + 16 + 256` | upstream's `plan_with` refuses a plan unless `size % 16 == 0` (`bootstrap/backend/src/Control.antt:120`, and `plan_for` rounds the size up to 16); this backend's `Control` is derived from it with only imports changed |
| a function's return | to the frame pointer + 16, and the frame pointer was the old SP − 16 | so back to the old SP |
| runtime routines: `fstat`/`newfstatat` 176, `Wait` 32, `Spawn` 48 | constants | 16 × 11, 16 × 2, 16 × 3 |
| a new thread's first SP | region + whole pages − 48 | pages and 48 |

The only instructions with SP as their base are the temporaries' `STR`/`LDR`
(`targets/a64/Machine.antt`, `spill_at`/`reload_at`: offsets 0 to 248 in steps of 8 above SP).
Every other access to the frame goes through X29 or a work register that was loaded from SP
(`stack_to`), which the processor doesn't check.

Can a path break it? **inferred, from reading:**

- *Odd-sized frames*: no. A frame's size is the plan's, and a plan with a size that isn't a
  multiple of 16 isn't a plan (the function is then not compiled at all).
- *Frames whose size isn't known when compiling (alloca-like)*: there are none. The small
  backend gives every local, every storage slot and every outgoing stack argument a fixed
  place in the frame, and SP moves only in the prologue and at the return.
- *The 256 bytes of temporaries*: they are part of the prologue's constant, and their slots
  are multiples of 8 from an aligned SP.
- *A foreign SP*: if someone enters this code with SP off 16 (a hand-written caller), the
  first temporary faults. `Start` and `Spawn` are the only entries.

Measured (**ran**): the signal test's handler looked at the interrupted SP 141,712 times in
this backend's code in the M2 guest (`churn` and `pages`, a signal every 100 µs): 0 were off 16.
That is a sample, not a proof.

The sibling's finding that upstream's frame pointers are often not multiples of 16 is about
upstream's x86-64 shape, where `call` pushes 8 bytes, so `rbp` is 8 off. Here the return
address comes in X30 and the prologue stores it, so the frame pointer is the old SP − 16 and
is a multiple of 16 too. That is a *difference in frame-pointer values* between this backend
and a faithful copy of upstream's layout, though the offsets from the frame pointer are the
same.

## 3. What it would take for the running backend and the proved one to be the SAME code

The sibling's table (A64), with this backend's column checked against the source today:

| | this backend (runs) | option (a) (proved pieces) |
|---|---|---|
| upstream's stack pointer | SP, a multiple of 16 | X25; SP left alone |
| call / return | `BLR X9`, `RET` through X30; the prologue stores X29 and X30 | return address stored at [X25 − 8] by the caller, `BR` |
| frame | [fp] caller's fp, [fp+8] return address, [fp+16+8n] stack arguments | the same |
| word at depth 8 | unused | the image's address |
| image | X27, set once by `Start` | X27, reloaded from [fp − 8] before each command |
| arguments | X0 … X5 | X4, X1, X2, X3, X5, X6 |
| result / its address / callee | X0 / X10 / X9 | X0 / X8 / X0 |
| thread, limit | X28, X26 | X28, X26 |
| work registers | X1 … X8, X16, X17; temporaries in memory above SP | X1 … X15, X16, X17; none in memory |
| frame size | any | below 4096 less 8 |
| stack memory | the kernel's first stack | a mapped region below 2^47 |

On POWER this backend has: r1 as the stack pointer, r31 frame, r30 image, r13 thread, r29
limit, work registers r3 … r10, arguments r3 … r8, result r3, its address r11, callee r12
through CTR, return through LR stored by the prologue. POWER hardware doesn't check r1's
alignment, so decision (i) below is free there; the others are the same questions. I did not
read the POWER sibling's convention for this note (the coordinator named the A64 one), so the
POWER column of a comparison is **not written**.

**Cheap (tables; a day each way, inferred):** the argument registers, the result-address and
callee registers, which work registers exist. In this backend they are `argument`, `result`,
`result_address`, `callee_register`, `work` in `targets/*/Machine.antt`, and nothing else
names a register number. One caution: here `binary_op r` computes into `r` from `r` and
`r + 1` and may write `r + 2`, so the work registers must stay a run of consecutive numbers.

**The real decisions:**

1. **SP or a general register for upstream's stack pointer.**
   - *Keep SP (this backend)*: needs the multiple-of-16 argument above as a proved invariant
     (a new obligation that upstream's x86-64 proof doesn't have), and the temporaries stay in
     memory because the proved word compiler's register pool is what it is.
   - *Move to X25 (the proved pieces)*: no alignment obligation, intermediate values of the
     stack register may be anything, and the model already has it. In the running code it
     costs: one more reserved register; SP is then unused by compiled code, so **the kernel
     puts signal frames wherever SP was left**, which is fine while no handler exists, and a
     question the day one does; `BLR`/`RET` give way to an explicit store and `BR`, which
     loses the processor's return prediction (a slowdown on every call; size not measured).
   - Either can be made the common code. The second is less proof work and slower code; the
     first is faster code and one more invariant. This is the decision that changes most
     lines: every prologue, return, call, and the runtime's frames.
2. **Where the image address lives.** Upstream keeps it in the frame (depth 8) and x86-64
   reloads it. A fixed register never written (this backend) needs a proof that no command
   writes X27/r30; the proved pieces reload it before each command to avoid that proof, at two
   instructions a command. Common code: keep the frame word (upstream's layout wants it
   anyway, and this backend leaves it unused today), and choose reload or invariant once.
3. **The frame-size limit.** The proved pieces need the size below 4096 − 8 (one
   immediate). Real programs have larger frames: of the functions in `tests/first_programs`
   built here, some have frames above that (**inferred**: `churn`'s `main` holds arrays; I
   did not count). The running backend loads a constant in four (A64) or five (POWER)
   instructions. The proved side has to take the constant load; the running side cannot take
   the limit.
4. **The 2^47 bound** (section 1): the running side has to change (fixed load address, own
   stack, hinted pages) on A64; on POWER it holds on this kernel but nothing enforces it.
   Or the bound in the proofs becomes a parameter of the target (2^48 on this A64 kernel;
   2^47 on this POWER kernel without hints), which is a change to upstream's `is_low` and
   everything that uses the number.
5. **Signals.** The proved pieces and upstream both rely on "no handler runs". This backend
   no longer needs that for its own stack use (section "Signals" in README.md), but a common
   code built on X25 would again, in a different way (decision 1).
6. **What is below the stack pointer.** Both keep nothing there. This backend's prologue was
   changed this round so that this is true at every instruction (it stored two words before
   moving SP; the signal test found it).

**Order that I would suggest** (an opinion): decide 1 first, since 2, 3 and 5 follow from it;
make the register tables equal next (cheap, and it makes the two disassemblies comparable by
eye); then the 2^47 work in the runtime, which is the same whichever way 1 goes.
