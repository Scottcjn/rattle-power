# hx: instruction-level differential-testing harness and trace corpus (ppc64le, aarch64)

`hx` runs ONE machine instruction on real hardware from a chosen initial
register state, in a throw-away child process, and writes down the full
state before and after. The result is a trace corpus that any processor
model can later be replayed against. A small independent reference
interpreter (`ref/`) replays the corpus as a sanity check.

Back ends:

- `arch/ppc64le/`: 64-bit POWER, little-endian, Power ISA 3.0 (POWER9).
  Corpus from a Talos II. Everything below up to "AArch64 back end" is
  about this one.
- `arch/aarch64/`: A64 user-mode integer instructions, Linux. Corpus from
  an Apple M2 (Linux guest under Apple's hypervisor). See "AArch64 back
  end" below and `arch/aarch64/README.md`.

**Licence:** all files here are original work written for the lab. They
deliberately carry NO licence header yet; the lab adds its own
(GPL-3.0-or-later) headers. No code or text was copied from QEMU, RISU,
the Linux kernel, binutils, Sail, POWER-FV, LNSym or any other project, and
no specification text or pseudocode was copied; `PROVENANCE.md` cites the
ISA sections that were followed for POWER and says what stood in for a
specification for AArch64.

## Layout

```
common/          process isolation, trace writer, seeded RNG, driver (no ISA knowledge)
arch/ppc64le/    trampoline (tramp.S), code generation and fault capture (arch.c),
                 declarative instruction table and encoder (insn.h, insn_table.c),
                 test generator (gen.c), trampoline self-test (selftest.c)
arch/aarch64/    the same five pieces for A64 on Linux (arch.c, tramp.S, insn.h,
                 insn_table.c, gen.c, selftest.c) and a README
ref/             ppc64_ref.py, aarch64_ref.py (reference interpreters),
                 check.py (corpus replay; picks the interpreter from the header)
tools/           xcheck_binutils.py (ppc64le encodings vs GNU binutils),
                 xcheck_aarch64.py (the same for aarch64), mutation_check.py (both),
                 collect.sh (POWER machine), collect-aarch64.sh
corpus/          small evidence files of the collected corpus; see corpus/README.md
TRACE_FORMAT.md  the JSON Lines format
PROVENANCE.md    per instruction: the ISA 3.0C section followed (ppc64le), or what
                 confirmed it (aarch64)
```

## How one test runs

1. The parent forks. The child installs handlers for SIGILL, SIGSEGV,
   SIGBUS, SIGFPE and SIGTRAP on an alternate signal stack, sets `alarm()`,
   writes the code for the test into a private page that sits between two
   `PROT_NONE` guard regions, switches the page to read+execute, flushes the
   instruction cache (`dcbst`/`sync`/`icbi`/`sync`/`isync` per cache block,
   then `__builtin___clear_cache` as well) and enters it.
2. The generated code loads XER, LR, CTR, CR and the GPRs from a shared
   block (also between guard regions), runs the instruction word, stores
   all 32 GPRs, CR, XER, LR, CTR back, restores the host stack pointer and
   returns. The parent reads the block.
3. If the instruction faults, the handler records signal, `si_code`, fault
   address, PC and the register state from the signal context, and exits.
   The parent has its own wall-clock limit (child limit + 3 s, then
   SIGKILL).

### Which registers a test may use

All of them, with one floating exception per test:

- **One base register per test** holds the address of the shared block
  while the instruction runs. It is chosen among the registers the
  instruction does not name, never r0 (r0 as a load/store base means "no
  base"). Its value, before and after, is the block address, and it is
  recorded like every other register (`"base"` in the record says which one
  it is). A test instruction may therefore not name its own base register;
  the generator guarantees that, and the parent rejects a run in which the
  base register changed.
- **r1 (stack pointer), r2 (TOC pointer) and r13 (thread pointer) carry
  test values like any other register.** This is safe because the test
  instructions never access memory (no stack needed), a fault is delivered
  on the alternate signal stack, the assembly signal stub rebuilds r2 from
  its own address and r13 from a saved copy before any C code runs, and no
  handler exists for asynchronous signals (the alarm simply kills the
  child). The self-test proves this on hardware (below).
- r0 is used as scratch by the generated code before the GPRs are loaded
  and after they are stored; during the test it holds its test value.

Captured state: GPR0-31, CR (32 bits), XER (SO, OV, CA, OV32, CA32 and the
other implemented bits), LR, CTR. No FP/VSX/VMX state yet (the format
reserves a member for it).

## Build and run

Put `/usr/bin` first in `PATH`. No dependencies beyond gcc, as, libc;
`zstd` and `python3` for the corpus tools.

On the POWER machine (native):

```sh
export PATH=/usr/bin:$PATH
make                                    # -> build/hx
./build/hx --selftest                   # trampoline validation, must say PASSED
tools/collect.sh ../out 1 2             # selftest + list + corpus for seeds 1 and 2, zstd -19
# equivalent by hand, one seed:
nice -n 10 taskset -c 0-28 ./build/hx --seed 1 --note "milestone-1 corpus" --out ../out/corpus-seed1.jsonl
```

`collect.sh` runs everything under `nice -n 10 taskset -c 0-28` (override
with `HX_NICE`, `HX_CPUS`); the harness itself is single-threaded, only
`zstd` uses 4 threads. One seed takes about 13 s on the Talos II.

Replay check (any machine with python3 and zstd):

```sh
python3 ref/check.py CORPUS.jsonl.zst            # exit 0 = nothing to report
python3 ref/check.py CORPUS.jsonl.zst --strict   # count investigated deviations as disagreements
zstd -dc CORPUS.jsonl.zst > corpus.jsonl && python3 tools/mutation_check.py corpus.jsonl
```

Encoding cross-check against GNU binutils (native or cross binutils):

```sh
./build/hx --seed 1 --list > list.tsv            # does not execute anything
python3 tools/xcheck_binutils.py list.tsv WORKDIR
```

Cross build and smoke test on x86-64 (QEMU is NOT an authority; this only
shows the harness runs):

```sh
export PATH=/usr/bin:$PATH
make CROSS=powerpc64le-linux-gnu- STATIC=1 BUILD=/some/dir/not/under/tmp
qemu-ppc64le -cpu power9 /some/dir/hx --selftest
```

Other options: `--only MNEM` (one table row; the RNG stream then differs
from the full run, so ids and inputs do not match the full corpus),
`--limit N`, `--dump-code FILE` (the generated code of the first selected
test, for disassembly), `--force` (skip the ISA 3.0 CPU check).

Reproducibility: the instruction words, operands and input values are a
pure function of the seed. The block is mapped at a fixed preferred
address, so even the base register's value repeats when the kernel grants
that address (it did on the Talos II; the header records it).

## Instruction set of milestone 1

131 table rows (Rc=1 and OE=1 forms are separate rows):
add/addi/addis/subf/neg; addc/adde/subfc/subfe/addme/addze/subfme/subfze,
addic/addic./subfic; mulld/mulhd/mulhdu/mulli; divd/divdu; and/or/xor/nand/
nor/andc/orc/eqv, andi./andis./ori/oris/xori/xoris; extsb/extsh/extsw;
cntlzd/cnttzd/popcntd; sld/srd/srad/sradi; rldicl/rldicr/rldic/rldimi/rldcl;
cmp/cmpi/cmpl/cmpli (L=0 and L=1); isel; register move (`or rx,ry,ry`,
class `mr`); mfcr/mtcrf/mtocrf/mfxer/mtxer/mflr/mtlr/mfctr/mtctr.

Not in this corpus by design: loads/stores, branches, system calls, traps,
privileged instructions, FP/vector. The generator can only emit table rows.
(The self-test alone uses three words outside the table: an illegal word, an
unconditional trap and a branch-to-self, to validate the fault and timeout
paths. They never appear in a corpus.)

Test classes per row: `boundary` (0, 1, -1, signed extremes, single bits,
0x...ffff patterns, 32-bit edges; shift counts 0/1/2/31/32/33/63/64/65/127/
128/129 and counts with garbage high bits), `random` (seeded; a mix of
uniform values and values near boundaries), `alias` (output = input, input
= input, all the same register), `special-reg` (r0, r1, r2, r13 in every
operand position), `ra0` (register field 0 meaning the value zero: addi,
addis, isel), `div-edge` (divide by zero, most negative / -1, and their
well-defined neighbours), `mr`.

## What was verified (all on the Talos II unless marked)

Evidence files are in `corpus/`.

- **Trampoline** (`selftest.log`): a no-op left all 36 captured registers
  unchanged in 248 runs (8 random states x every base register r1..r31,
  including XER = every implemented flag bit set, XER = 0, CR = all ones);
  8 hand-checked instructions gave exactly the hand-computed result and
  changed nothing else; an illegal word gave SIGILL and a trap gave SIGTRAP
  at the instruction under test with the register state at the fault equal
  to the initial state while r1/r2/r13 held random values; a branch-to-self
  was reported as a timeout. Verified (ran it).
- **Encodings vs binutils** (`xcheck-seed*.txt`): every distinct word
  (66,800 for seed 1) disassembles with `objdump -M raw` to the harness's
  own text, 0 mismatches; every text assembles with `as -mpower9` to the
  harness's word, 0 mismatches, except that `as` encodes `mtcrf` with a
  one-bit mask as `mtocrf` (34 words for seed 1; same effect, different
  encoding; the corpus has both encodings as separate rows). Run with
  binutils 2.44 natively on the Talos II and 2.45 cross on x86-64.
  Verified (ran it).
- **Corpus**: seed 1 = 70,500 records, seed 2 = 70,499; every record has
  outcome `ok` (no fault, timeout or harness error). A repeat run of seed 1
  was byte-identical apart from the header record (date, note). Verified (ran it).
- **Replay** (`check-seed*.txt`): see "Disagreements".
- **The check is not vacuous** (`mutation-seed1.txt`): 22 deliberate
  single-point errors in the interpreter (CA32, OV32, SO, r0-as-zero,
  shift-count width, mask wrap, divide rounding, ...) were each detected by
  the seed-1 corpus (3 to 17,414 disagreements each). Verified (ran it).

## Disagreements between hardware and the reference interpreter

Seed 1: 70,317 agree, 183 noted, 0 unexplained. Seed 2: 70,315 agree, 184
noted, 0 unexplained. No interpreter bug and no harness bug was found by
the hardware corpus (the base-register ordering bug below was found earlier
by the self-test).

1. **`mtxer`, 183 + 184 records: POWER9 keeps XER bits the ISA calls
   reserved.** After `mtxer`, the XER read back equals `RS & 0xE00FFFFF` in
   all 244 mtxer records of each seed. The interpreter follows the ISA
   reading (3.2.2 with 1.3.3: SO, OV, CA, OV32, CA32, bits 48:55 and 57:63
   hold a value; reserved bits read as zero in problem state), i.e.
   `RS & 0xE00CFF7F`. The difference is exactly ISA bits 46, 47 and 56
   (mask 0x00030080), which POWER9 lets a user program write and read back.
   Classification: **worth a note; neither an interpreter bug nor a harness
   bug.** A formal model must decide whether XER is "ISA" (those bits read
   0) or "POWER9" (they stick). `check.py` counts these records as `noted`,
   `--strict` counts them as disagreements. The self-test shows the same
   thing directly (all ones written, 0x00000000e00fffff read back).
2. **ISA-undefined fields (not compared):** 424 records in seed 1 (438 in
   seed 2), all divides: `divd*` with divisor 0 or most-negative / -1, and
   `divdu*` with divisor 0. The quotient register and, for Rc=1, CR0's LT,
   GT, EQ bits are undefined (3.3.9.1). They are recorded and tagged
   (`"undef"` member). For the record, POWER9 returned quotient 0 and CR0 =
   EQ (plus SO) in every one of these cases; do not rely on it. The defined
   parts (OV = OV32 = SO = 1 when OE=1, XER unchanged otherwise, CR0's SO
   bit) were compared and agree.

Found and fixed before the corpus was collected (by the self-test under
QEMU): with r1 as base register the generated epilogue reloaded r1 and then
used it as the base once more; the order was corrected and the self-test
now covers every base register.

## What was NOT verified

- Other POWER9 revisions, POWER8 (the table needs ISA 3.0), POWER10, or
  big-endian. One machine: POWER9 revision 2.3 (pvr 004e 1203).
- Whether the XER behaviour above is the processor's own or influenced by
  the kernel's save/restore; no context switch is needed to see it, so the
  processor is the likely source. Inferred.
- 32-bit mode behaviour; everything ran in 64-bit mode.
- Reserved instruction bits set to 1, invalid forms, `mtocrf` with a mask
  that is not one-hot: not generated.
- cntlzw/cnttzw/popcntw/b, word-sized shifts/rotates/multiplies/divides,
  divde/modsd, addex, setb, cmprb/cmpeqb and the rest of Book I: not in
  milestone 1.
- Sequences of instructions, memory, branches: not yet (format allows it).
- The reference interpreter is a sanity check; it shares one author with
  the harness, so a shared misreading of the ISA would go unnoticed where
  the hardware happens to agree with the misreading. It decodes the word
  independently of the harness's table, and binutils checks the table.
- The ".1" subsection numbers in PROVENANCE.md come from the ISA's table of
  contents; the top-level section of every instruction was checked against
  the instruction's description.
- AArch64: see "What was NOT verified" in the AArch64 section below.

---

# AArch64 back end

Details of the register rules, the table and the classes are in
`arch/aarch64/README.md`; this section is the summary and the results.

**Method, the same as for POWER:** one instruction word, from a chosen
initial state, in a forked child with a timeout; signals reported as fault
outcomes; trampoline self-test first; a declarative table cross-checked
both ways against binutils; JSON Lines corpus with a header record; an
independent interpreter that decodes the word itself; replay; mutation
check.

**State:** X0..X30, SP, NZCV. One base register per test among X0..X30
(never one the instruction names, never SP) holds the block address. SP
carries arbitrary 64-bit test values; so do X16, X17, X18, X29 and X30. No
register is excluded on Linux.

**Common code changed for this back end** (the ppc64le build, test list and
replay are unchanged, see "POWER regression"):

- `common/hx.h`: one new member of `struct hx_test`, `pcrel_gpr`; version
  string `hx-0.2.0`. The ppc64le generator is untouched, so `hx-0.2.0`
  generates exactly the tests of `hx-0.1.0` for POWER.
- `common/trace.c`: the optional `pcrel` member (TRACE_FORMAT.md), and the
  aarch64 identification lines in the list of `/proc/cpuinfo` keys.
- `Makefile`: `ARCH` defaults to the machine you are on.
- `ref/check.py` and `tools/mutation_check.py` choose the interpreter by
  the header's `arch`.

## Build and run (aarch64)

On the machine under test (Linux, aarch64; gcc, binutils, python3, zstd):

```sh
export PATH=/usr/bin:$PATH
make                                    # -> build/hx  (ARCH=aarch64 from uname)
./build/hx --selftest                   # trampoline validation, must say PASSED
tools/collect-aarch64.sh ../out "NOTE: what the machine is, hypervisor or not" 1 2
# equivalent by hand, one seed:
./build/hx --seed 1 --list > list.tsv && python3 tools/xcheck_aarch64.py list.tsv work
./build/hx --seed 1 --note "..." --out corpus-seed1.jsonl
python3 ref/check.py corpus-seed1.jsonl
python3 tools/mutation_check.py corpus-seed1.jsonl
```

One seed takes about 9 s on the M2 guest; the replay about 1 s; the
mutation check about 1 minute.

Replay on any machine: `python3 ref/check.py CORPUS.jsonl.zst` (the same
command as for POWER).

The laptop used for development has no AArch64 cross toolchain, so
everything was built natively in the guest; `make ARCH=aarch64
CROSS=aarch64-linux-gnu- STATIC=1` is provided but was not run.

## Test classes (seed 1: 78,738 records)

| Class | Records | What |
|---|---|---|
| `boundary` | 37,576 | crossed boundary values (0, 1, -1, signed extremes of both sizes, 32-bit edges with clean and dirty upper halves, single bits), every shift kind at the edge amounts, every extend kind and shift, every extract position, immediates at their edges |
| `random` | 26,580 | seeded; uniform values mixed with values near boundaries |
| `cond` | 4,096 | every condition code x every value of NZCV, for the 16 conditional rows |
| `bitmask-edge` | 2,688 | every element size x run lengths x rotations, and the same with the ignored rotate bits set |
| `alias-form` | 2,000 | the real encodings behind neg, cmp, cmn, ngc, mov, mvn, tst, mul, mneg, cinc, cset, ror, mov to/from SP ... |
| `reg31-zr`, `reg31-sp`, `reg31-all` | 1,616 + 180 + 630 | register 31 in one position at a time (zero register / stack pointer), and in all positions |
| `special-reg` | 1,520 | X16, X17, X18, X29, X30 in every register position |
| `alias` | 1,396 | every way of making register operands share a register |
| `div-edge` | 456 | divisor zero, most negative / -1, their neighbours, rounding, dirty upper halves in the W rows |

Per table row the count is between 264 (`mrs_nzcv`) and 1,000
(`ccmp_reg_*`); `corpus/aarch64-check-seed*.txt` lists every row.

## What was verified (all on the M2 guest unless marked)

Evidence files are in `corpus/` with the prefix `aarch64-`.

- **Trampoline** (`aarch64-selftest.log`): a `nop` left all 33 captured
  registers unchanged in 248 runs (8 states x every base register
  X0..X30, including flags all set and all clear, SP all ones, zero and
  odd); 11 hand-checked instructions gave exactly the hand-computed result
  and changed nothing else (among them register 31 as SP, register 31 as
  the zero register for reading and for writing, divide by zero, a W write
  clearing the upper half, `adr`); the undefined word 0 gave SIGILL and
  `brk #0` gave SIGTRAP at the instruction under test with the register
  state at the fault equal to the initial state while SP, X18, X29, X30
  held random values (once with an unaligned SP, once each with X0 and X30
  as base); `b .` was reported as a timeout. Verified (ran it).
- **Encodings vs binutils 2.46** (`aarch64-xcheck-seed*.txt`): every
  distinct word (76,246 for seed 1, 76,281 for seed 2) disassembles with
  `objdump -M no-aliases` to the harness's own text, 0 mismatches; every
  text assembles with `as` to the harness's word, 0 mismatches, except
  that 1,280 words per seed are bitmask immediates with ignored rotate
  bits set, generated on purpose, for which `as` produces the canonical
  encoding (the tool checks that the two words differ only in those bits).
  A deliberately corrupted list is reported by both checks
  (`aarch64-xcheck-negative-control.txt`). Verified (ran it).
- **Corpus**: 78,738 records per seed, every record with outcome `ok` (no
  fault, timeout or harness error). A repeat run of seed 1 was
  byte-identical apart from the header record, and so were four more runs
  pinned to each guest vCPU in turn (`aarch64-repeat-seed1.txt`,
  `aarch64-vcpu-repeat-seed1.txt`). Verified (ran it).
- **Replay** (`aarch64-check-seed*.txt`): seed 1: 78,738 agree, 0
  disagree, 0 noted. Seed 2: the same. Run in the guest and again on the
  x86-64 laptop from the compressed files. Verified (ran it).
- **The check is not vacuous** (`aarch64-mutation-seed1.txt`): 53
  deliberate single-point errors in the interpreter were each detected by
  the seed-1 corpus (33 to 27,761 disagreements each). Verified (ran it).

## Disagreements between hardware and the reference interpreter

**None.** No record of either seed differs from the interpreter, no
deviation is "noted", nothing is tagged undefined (the subset has no
undefined results), and no interpreter or harness bug was found by the
corpus or by the self-test: the first complete run already agreed. That
is a weaker statement than it sounds, for the reason given under "not
verified" (one author), which is why the mutation check and the binutils
check matter.

## Observations on the M2 under the hypervisor

- **The hypervisor hides which core runs the code.** `midr_el1` reads
  `0x00000000610f0000` on all four vCPUs: implementer 0x61 (Apple), part
  number 0x000, which is not the part number of either M2 core type. The
  M2 has four performance and four efficiency cores (host `sysctl
  hw.perflevel*`), and the hypervisor may run a vCPU on either kind. A
  record therefore cannot say which core type produced it. For this
  subset the architecture leaves no room for the two to differ, and the
  five runs of seed 1 are byte-identical, but which cores those runs used
  is not known. This is the hypervisor, not the core.
- **Instructions run natively**: user-mode integer instructions are not
  intercepted by a hypervisor of this kind (inferred from how hardware
  virtualisation works on this architecture and from the speed, 78,738
  forked tests in 9 s; not measured directly).
- **Bitmask immediates with the ignored rotate bits set execute normally**
  and give the same value as the canonical encoding (1,280 distinct
  words per seed, no SIGILL). Processor behaviour; consistent with binutils' disassembly.
- **Divide by zero and most-negative / -1 do not trap** and give 0 and
  the most negative number, in both sizes. Processor behaviour.
- **NZCV**: writing all ones with `msr` reads back `0xf0000000`; bits
  other than 31:28 are ignored on write and zero on read.
- Signal codes: SIGILL `si_code` 1 for the undefined word, SIGTRAP
  `si_code` 1 for `brk`. Kernel behaviour.
- Nothing implementation-defined is in the subset, and nothing surprising
  was seen.

## POWER regression after the changes to common code

- `python3 ref/check.py` on the collected POWER corpus, seed 1 and seed 2:
  output identical, byte for byte, to `corpus/check-seed1.txt` and
  `corpus/check-seed2.txt` (70,317 agree / 183 noted / 0 unexplained;
  70,315 / 184 / 0). Verified (ran it).
- `tools/mutation_check.py` on POWER seed 1: output identical to
  `corpus/mutation-seed1.txt` (22 mutations, 0 not detected). Verified.
- ppc64le cross build with the changed common code: no warnings; self-test
  PASSED under `qemu-ppc64le -cpu power9`; `--list` for seeds 1 and 2
  byte-identical to the lists of the collected corpus; a 300-test smoke
  corpus under QEMU replays clean. Verified (ran it; QEMU is not an
  authority, this only shows the build still works).
- Not done: a rebuild and re-run on the Talos II itself.

## What was NOT verified (aarch64)

- **Which M2 core type executed any given test** (see above), and any
  other Arm processor. One machine, one hypervisor, one kernel.
- **The same run without a hypervisor** (bare-metal Linux or macOS on the
  M2). The macOS port is not written.
- The interpreter and the harness share one author, and for AArch64 no
  specification document was open while they were written (PROVENANCE.md).
  A shared misreading would go unnoticed only where the hardware agrees
  with it, which for a deterministic integer subset is hard to arrange,
  but the corpus proves agreement on the generated cases only.
- Unallocated encodings, and encodings whose "should be" bits are wrong
  (for example smulh/umulh with the Ra field not 31): never generated, so
  their behaviour (SIGILL or not) is not recorded.
- adrp, the 32x32->64 multiplies (smaddl ...), crc32, the flag-manipulation
  instructions the M2 also has (cfinv, rmif, setf8/16, axflag/xaflag), PAC
  instructions, and everything with memory, branches, FP/SIMD: not in
  milestone 1.
- PSTATE bits other than NZCV are neither set nor recorded.
- The aarch64 cross build on x86-64 and a run under `qemu-aarch64`.
- Sequences of instructions.
