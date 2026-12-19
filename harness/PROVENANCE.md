# Provenance

## ppc64le

Source followed: **Power ISA Version 3.0 C (May 1, 2020), Book I**, the PDF
in `specs/power-isa/`. Behaviour is expressed in
this project's own code and words; no specification text, figure or
pseudocode is reproduced. Instruction encodings (opcode numbers and field
positions) are facts taken from the instruction layouts and independently
confirmed against GNU binutils by `tools/xcheck_binutils.py` (binutils was
run as a tool; none of its source was read or copied).

General rules used everywhere:

| Topic | Section |
|---|---|
| Reserved fields; reserved bits of system registers read as zero in problem state | 1.3.3 |
| Instruction formats and field names (D, X, XO, XS, XFX, MD, MDS, A) | 1.6 |
| Condition Register layout, CR field 0 | 2.3.1 |
| Link Register, Count Register | 2.3.2, 2.3.3 |
| XER: SO, OV, CA, OV32, CA32, implemented and reserved bits | 3.2.2 |
| Rc=1 recording into CR field 0 (signed compare of the result with zero, SO copied) | 3.3.8 |
| Carry / overflow definitions for add and subtract, incl. the 32-bit variants | 3.3.9 (introduction), 3.2.2 |
| Rotate masks, shift semantics | 3.3.14 (introduction) |

Per instruction (each row covers the listed Rc=1 "." and OE=1 "o" forms):

| Instruction(s) | Section |
|---|---|
| addi, addis (RA=0 means the value zero) | 3.3.9 |
| add, add., addo, addo. | 3.3.9 |
| subf, subf., subfo, subfo. | 3.3.9 |
| addic, addic., subfic | 3.3.9 |
| addc, subfc (+ ".", "o", "o.") | 3.3.9 |
| adde, subfe (+ ".", "o", "o.") | 3.3.9 |
| addme, subfme, addze, subfze (+ ".", "o", "o.") | 3.3.9 |
| neg, neg., nego, nego. | 3.3.9 |
| mulli | 3.3.9 |
| mulld, mulld., mulldo, mulldo. | 3.3.9.1 |
| mulhd, mulhd., mulhdu, mulhdu. | 3.3.9.1 |
| divd, divdu (+ ".", "o", "o."); undefined results for divisor 0 and most-negative / -1 | 3.3.9.1 |
| cmpi, cmp, cmpli, cmpl (L=0 and L=1) | 3.3.10 |
| isel (RA=0 means the value zero) | 3.3.12 |
| andi., andis., ori, oris, xori, xoris | 3.3.13 |
| and, or, xor, nand, nor, andc, orc, eqv (+ "."); register move = `or` with equal sources | 3.3.13 |
| extsb, extsh (+ ".") | 3.3.13 |
| extsw, cntlzd, cnttzd (+ "."), popcntd | 3.3.13.1 |
| rldicl, rldicr, rldic, rldcl, rldimi (+ ".") | 3.3.14.1.1 |
| sld, srd, sradi, srad (+ ".") | 3.3.14.2.1 |
| mtspr / mfspr for XER (1), LR (8), CTR (9): mtxer, mfxer, mtlr, mflr, mtctr, mfctr | 3.3.17 |
| mtcrf, mtocrf (one-hot mask only), mfcr | 3.3.17 |

Fields tagged ISA-undefined in the corpus, and where the ISA says so:

| Case | Undefined | Section |
|---|---|---|
| divd, divdo (+ "."): divisor 0, or 0x8000_0000_0000_0000 / -1 | RT; with Rc=1 also CR0 bits LT, GT, EQ | 3.3.9.1 |
| divdu, divduo (+ "."): divisor 0 | RT; with Rc=1 also CR0 bits LT, GT, EQ | 3.3.9.1 |

The top-level section (3.3.9, 3.3.10, 3.3.12, 3.3.13, 3.3.14.1, 3.3.14.2,
3.3.17) of every instruction was checked by locating its description in
the document; the ".1" subsections for the 64-bit-only instructions are
taken from the table of contents.

Other interfaces used, learned from public documentation and system
headers (interfaces only, no code copied): the 64-bit ELF V2 ABI for
POWER (register roles, stack frame, TOC pointer set-up at a function's
global entry), Linux `sigaction`/`sigaltstack`/`ucontext` and the
`PT_*` register indices of `<asm/ptrace.h>`, `getauxval` hardware
capability bits, and the instruction-cache synchronisation sequence
described in Power ISA Book II.

The random number generator is the well-known "splitmix64" construction
(a 64-bit counter and a fixed mixing function), implemented here from its
published description.

No document or code behind a click-through licence was downloaded.

## aarch64

This back end could not be written the way the POWER one was (from a
specification document open on the desk), because the authoritative
description of A64, Arm's Architecture Reference Manual, was **not used**:
see "Declined" below. What was used instead, and what that is worth:

1. **Encodings** (constant bits, field positions, which field values are
   allocated, operand syntax, what register 31 means in each position):
   written down from general knowledge of the A64 instruction set, then
   confirmed against **GNU binutils 2.46** run as a tool on the test
   machine, in both directions, for every instruction word in the corpus
   (`tools/xcheck_aarch64.py`: `objdump -M no-aliases` of the harness's
   words, `as` of the harness's text; 0 mismatches). No binutils source
   was read or copied.
2. **Meaning** (what each instruction computes): written from general
   knowledge of the architecture, in this project's own words and code,
   with no document open, and then **confirmed against the processor**:
   the reference interpreter agrees with the Apple M2 on all 157,476
   records of the two seeds, and 53 deliberate single-point errors in it
   are all detected by the corpus. The hardware is the authority here; the
   interpreter is a statement of what was observed to hold.

The column "confirmed by" in the table below names, per instruction, the
public evidence that can be re-run. No specification text, pseudocode or
figure is reproduced anywhere, and none was consulted during the work.

| Table rows | What is tested | Encoding confirmed by | Meaning confirmed by |
|---|---|---|---|
| add, adds, sub, subs `_imm` (X, W) | 12-bit immediate, optional left shift by 12; Rn = SP; Rd = SP (add, sub) or zero register (adds, subs); NZCV | binutils 2.46 `as` + `objdump -M no-aliases` | M2 corpus, rows `*_imm_*` |
| add, adds, sub, subs `_sh` | Rm shifted by lsl / lsr / asr; all of register 31 = zero register; aliases neg, negs, cmp, cmn | same | M2 corpus, rows `*_sh_*` |
| add, adds, sub, subs `_ext` | Rm extended (uxtb .. sxtx) and shifted left 0..4; Rn = SP; Rd = SP or zero register | same; binutils' choice of "lsl" for the identity extend with SP is matched by the renderer | M2 corpus, rows `*_ext_*` |
| adc, adcs, sbc, sbcs | carry in from C; aliases ngc, ngcs | same | M2 corpus |
| madd, msub, smulh, umulh | multiply-add / -subtract, high half of the 128-bit product; aliases mul, mneg | same | M2 corpus |
| udiv, sdiv | rounding toward zero; divisor 0 gives 0; most negative / -1 gives the most negative number; no trap | same | M2 corpus, class `div-edge` |
| lslv, lsrv, asrv, rorv | count taken modulo the register size | same | M2 corpus |
| and, bic, orr, orn, eor, eon, ands, bics `_sh` | Rm shifted by lsl / lsr / asr / ror, optionally inverted; ands/bics set N, Z and clear C, V; aliases mov, mvn, tst | same | M2 corpus |
| and, orr, eor, ands `_imm` | bitmask immediate (element size, run length, rotation; ignored rotate bits); Rd = SP except for ands | same; `as` produces only the canonical encoding, the non-canonical ones are confirmed by `objdump` alone | M2 corpus, class `bitmask-edge` |
| movn, movz, movk | 16-bit immediate into one quarter; movk keeps the rest | same | M2 corpus |
| sbfm, bfm, ubfm | bitfield extract / insert with sign extension, keep, or zero | same | M2 corpus |
| extr | extract a register-sized field from the pair Rn:Rm; alias ror by immediate | same | M2 corpus |
| rbit, rev16, rev, rev32, clz, cls | bit / byte reversal, leading zero / sign bit counts | same | M2 corpus |
| csel, csinc, csinv, csneg | all 16 condition codes against all 16 flag values; aliases cinc, cinv, cneg, cset, csetm | same | M2 corpus, class `cond` |
| ccmn, ccmp `_reg`, `_imm` | compare when the condition holds, else load the 4-bit immediate into NZCV | same | M2 corpus, class `cond` |
| adr | address of the instruction plus a signed 21-bit offset | same (target converted back to an offset) | M2 corpus (recorded relative to the instruction) |
| mrs / msr of NZCV | flags in bits 31:28; other bits read as zero and are ignored on write | same | M2 corpus |

Other interfaces used, from general knowledge and from the system headers
of the test machine (interfaces only, no code copied): the AArch64
procedure-call standard (which registers a callee must preserve, the roles
of X29, X30 and X18, stack alignment); Linux `sigaction` / `sigaltstack` /
`ucontext` (`uc_mcontext.regs`, `sp`, `pc`, `pstate` in `<ucontext.h>`);
`getauxval`; the kernel's sysfs files
`/sys/devices/system/cpu/cpuN/regs/identification/midr_el1` and
`/sys/class/dmi/id/*`; GCC's `__builtin___clear_cache`.

Public documents looked at during the work (terms checked first):

| Document | Terms | Used for |
|---|---|---|
| GNU assembler manual, chapter "AArch64 Dependent Features", https://sourceware.org/binutils/docs/as/AArch64_002dDependent.html | public web page, no acceptance step; the binutils manual states the GNU Free Documentation License on its front page (the chapter page itself carries no licence text; front page not re-checked) | its list of sections only; it does not describe instruction behaviour |
| README of https://github.com/rems-project/sail-arm | repository under the BSD 3-Clause Clear licence, no acceptance step | as a pointer only: a machine-readable A-profile model exists there for whoever writes the formal model. The model sources were not opened. |

Declined, not downloaded, not opened:

| Document | Why |
|---|---|
| Arm Architecture Reference Manual for A-profile (DDI 0487), https://developer.arm.com/documentation/ddi0487/latest | Arm's proprietary notice on the document restricts reproduction and the purposes it may be used for. (The notice was not re-read for this work, precisely because that would mean opening the document; this is the well-known state of affairs, stated from memory.) |
| Arm's machine-readable architecture releases (A64 instruction XML, ASL), linked from https://developer.arm.com/Architectures/A-Profile%20Architecture | released under Arm's own licence terms that come with the download |
| Sources of QEMU, RISU, the Linux kernel, binutils, GCC, LLVM, the Sail models, LNSym | rule of this project: no code from other projects; none was opened |

Consequence, stated plainly: for AArch64 there is no "section followed"
column. The claim is not "this implements the manual" but "this is what
the M2 does for these 157,476 cases, and binutils agrees about every
encoding". Whoever writes the formal model should work from a
specification they are licensed to use and treat this corpus as the
hardware's side of the comparison.
