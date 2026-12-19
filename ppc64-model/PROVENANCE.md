# Provenance

Every `.antt`, `.py` and `.sh` file in this folder was written for this work. None is copied
or adapted from another project's source. No licence headers are present; the lab adds them.

## The instruction set

Behaviour of instructions was taken from the Power ISA, Version 3.0 C (OpenPOWER
Foundation), read as a specification. No text and no RTL pseudocode from it appears in any
file: every definition is written in this project's own terms. Sections used, Book I unless
noted:

| section | used for |
|---|---|
| 1.3.3 | reserved fields |
| 1.6, 1.7 | instruction formats and field positions |
| 1.10 | what counts as an exception (outcomes `fault`, `stuck`) |
| 1.11.1 to 1.11.3 | storage operands, instruction fetch, effective address |
| 2.3 | CR, LR, CTR |
| 2.4 | branch instructions (`Branch`, `BranchCond`, `BranchLr`, `BranchCtr`) |
| 3.2.2 | XER: SO, OV, CA, OV32, CA32 |
| 3.3.1 to 3.3.3.1 | storage access, loads, stores |
| 3.3.9 | arithmetic |
| 3.3.10 | compare |
| 3.3.11 | trap |
| 3.3.12 | isel |
| 3.3.13 | logical |
| 3.3.14 | rotate and shift |
| 3.3.17 | moves to and from SPRs and CR |

Where the ISA leaves a result undefined, the `power9` profile of the model records what the
lab's POWER9 trace corpus shows; these records are tagged in the replay output.

Not used: Sail models, QEMU source, binutils, the Linux kernel source, CompCert, or any
other project's model or encoder. QEMU was run as a program for smoke tests only.

The instructions that `rattle64/` newly emits (`mulhdu`, `divdu`, `subfc`, `subfe`, `adde`,
`subfic`, `neg`, `andi.`, `cntlzd`, `cnttzd`, `popcntd`, `extsb/h/w`, `sld`, `srd`, `srad`,
`rldicl`) were already in the model from the sections above (arithmetic, logical, rotate and
shift); the model was not changed for them. That `divdu` leaves its result undefined for a
zero divisor is from the arithmetic section. The System Call instruction (Book I, Branch
Facility chapter; its section number was not looked up again for this note) is modelled only
as far as "the run stops here with the LEV field".

The field `text` of `Rights` (round 10) is this project's own device for proofs and no fact from the ISA:
an optional table from which `step` takes an instruction's bytes. The processor of the theorems
(`Target.power`) and all tests use the empty table, with which the fetch is from memory.

## ELF and Linux facts

`tools/mkelf.py`, `wordtest.py`, `steptest.py` and `rattletest.py` write ELF files byte by
byte. Field layout from the System V ABI ELF-64 object file format and the 64-bit ELF V2 ABI
for OpenPOWER (header flags value 2, machine 21).

Facts about Linux on ppc64le, stated in this project's own words and code; no kernel source
or header text is copied:

* System call numbers 1 (exit), 3 (read), 4 (write), 173 (rt_sigaction), 234 (exit_group).
* The `sc` convention as `rattle64/src/Linux.antt` models it: number in r0, arguments in r3
  to r8, result in r3, failure flagged in CR0.SO with a positive error number in r3, r0, r4
  to r12, CTR, XER and CR fields 0, 1, 5 to 7 not preserved. This is the convention that the
  kernel's documentation of the 64-bit PowerPC system call ABI describes
  (Documentation/arch/powerpc/syscall64-abi.rst in the Linux tree; read as a specification).
* For `steptest.py`'s fault handler: SA_SIGINFO is 4, the fault address is at offset 16 of
  the signal information, the saved registers begin at offset 232 of the user context, in the
  order r0 to r31, nip (32), ctr (35), link (36), xer (37), ccr (38). These were checked by
  running on the machine, not copied from headers.

## Upstream Rattle

Upstream is github.com/anthropics/rattle at commit
3237c1496bb7566637d2bacf51c67d8c984d4e56 (Apache-2.0). No upstream file is in this folder,
and none was changed. An unmodified copy of its AnTT sources is kept outside this folder
(README, "The copy of upstream"); `rattle64/antt-project.json` mounts libraries from that
copy by path. Anyone who distributes that copy must keep upstream's licence and notices
with it; this folder does not contain it.

Imported and used as they stand by `rattle64/` (not restated): `RattleMini.Words`,
`RattleMini.Item`, `RattleMiniProof.Machine.Meaning`, `RattleMiniProof.Machine.Scene`
(`Fits`), `RattleMiniProof.Machine.Words` (`value_is_word`),
`Rattle.assembler.specs.{Instructions,Machine,Loaded}` (`Width`, `byte_count`, `load`,
`stored`, `signed_shr`, `sign_extend`), `RattleLemmas.Bits` and
`RattleLemmas.Proofs.Bits.Counting`, `RattleLemmas.Proofs.Numbers` (`odd_or_even`),
`RattleLists.Cases` (`below_or_beyond`), `RattleFunction.{Processor,Simulation,Agreement,
Operations,Cache,Frames}` and `RattleFunction.Proofs.Blocks` (`by_test`, `any_found`,
`any_at`), `RattleLanguage.{Bytes,Value,Options}`, `RattleMachine.{History,Thread}`,
`RattleMemory.Memory`, `RattleDenotation.Program`, and the `std` and `native` libraries.

Read for their shape while writing this project's own files:
`assembler/specs/{Machine,Follows,Loaded,Running,Allows}.antt`,
`bootstrap/backend/src/Words.antt`, `bootstrap/proof/src/Machine/{Meaning,Words,Scene}.antt`,
`bootstrap/proof/src/Machine/Commands/Theorem.antt`, and for the stage "in upstream's
terms": `refinement/function/src/{Processor,Simulation,Agreement,Operations,Cache}.antt`,
`assembler/specs/Lemmas/Running.antt`,
`bootstrap/proof/src/Machine/{Processor,Placed}.antt`,
`bootstrap/proof/src/Machine/X64/{Runs,Steps}.antt`,
`bootstrap/proof/src/Machine/Commands/Ending.antt`.

### Definitions here that are close to upstream's text

These were written for this project, but a reader comparing files will find them near
upstream's Apache-2.0 text, because the thing defined leaves little room:

* `model/src/Memory.antt`: `load` and `stored` (little-endian read and write of `count`
  bytes by recursion on `count`). Nearly the same as `load`/`stored` in upstream's
  `assembler/specs/Machine.antt`. `rattle64/src/Bridge.antt` proves the two pairs equal
  (`same_read`, `same_stored`).
* `words/src/Meaning.antt`: `wrap`, `negate`, `apply`, `value`, `after`, `CanCompute`,
  `CanRun`, and `words/src/Words.antt`: the constructor names `number below above
  thread_pointer load binary choose skip then branch store add subtract multiply and or
  xor`. These restate a part of upstream's `Words.antt` and `Meaning.antt` on purpose, with
  the same names, clause by clause. `words/` is superseded by `rattle64/`, which uses
  upstream's files instead; if the restatement is a concern, `words/src/{Words,Meaning,
  WordRuns,CommandRuns,Program}.antt` can be dropped (the rest of `words/` is used by
  `rattle64/`; `P64.antt` would keep `either`, `if_zero_jump`).
* `model/src/Bits.antt`: `sext` has the same formula as upstream's `sign_extend`
  (`Counts.same_sign` is by `refl`), and `ones` the same recursion as upstream's
  `count_low_ones`.
* `rattle64/src/Neutral.antt` is **not this project's work**: it is an unchanged copy of
  `a64-model/src/Proc/Neutral.antt` (the lab's A64 sibling
  project; sha256 202125c3d2f8d08c5e47…, equal at the time of copying, 2026-12-19; an
  earlier shape of the file, sha256 bbdbdbe86f78…, was copied before and is replaced),
  taken on the coordinator's instruction so that both targets prove one statement. Its
  `Performs` follows upstream's `Performs` in
  `bootstrap/proof/src/Machine/Commands/Theorem.antt`.
* `rattle64/src/Performs.antt`: `readable_under` and `writable_under` are the two small
  functions that the earlier shape of the sibling's `Neutral.antt` had (six lines); they
  moved here when that file dropped them.
* `rattle64/src/Elfv2.antt`: the records `IsStart`, `HasReturned` and the functions
  `InRegister`, `HasArguments` have the shape of the sibling's `Proc/Aapcs.antt` (read on
  2026-12-19, 71 lines, definitions only), which in turn follows the fields of upstream's
  `Processor`; the register numbers, the lent save words, registers 2 and 13 and the text
  are this project's, from the ELF V2 convention (below). They use upstream's `Holds`,
  `type_of`, `type_size`, `word_bytes` (`build/mounts/x64_refinement/src/specs/Convention.antt`)
  and `no_cache` (`bootstrap/proof/src/Host.antt`) as they stand. The proof
  `returns_at_once` is this project's own; the sibling has no proof of `Implements`.
* The sibling's `Proc/FromX86.antt` (105 lines) was read in full and checked once in this
  tree (see README); no copy of it is kept here. Its `Proc/Backend.antt` was searched for
  how its `Suits` is made (a few lines seen). `a64-model/tools/gen_demo.py` (its first 40
  lines) was read for the idea of the demonstration; `tools/gen_demo.py` here is this
  project's own and builds on this project's `rattletest.py`. The demonstration's command
  is a different one.
* `rattle64/src/LongDivision.antt` is this project's own and imports nothing of any
  processor, so that the sibling can use it.
* `rattle64/src/Target.antt`: the record `Abi` has the fields of upstream's `Abi` in
  `assembler/specs/Running.antt` with the x86 `Chip` taken out.
* `rattle64/src/Performs.antt`: `is_bounded` uses the same three upstream lemmas
  (`by_test`, `any_found`, `any_at`) in the same way as upstream's `readable_is_low` and
  `writable_is_low` in `bootstrap/proof/src/Machine/X64/Steps.antt`; its text is close to
  theirs.
* `patches/REJECTED-running-abbrev.patch` is a diff against upstream's
  `assembler/specs/Running.antt`; its context lines and the three records in it (copies of
  upstream's `Abi`, `World`, `Goal` with one parameter changed) are upstream's Apache-2.0
  text. Anyone who passes it on must keep upstream's licence and notices with it.
* `rattle64/src/Blocks.antt` and `Loops.antt` use upstream's `written` as it stands; the
  functions `filled`, `forward`, `backward` are this project's own.
* Names that follow upstream's: `Core`, `execute`, `CanExecute`, `Allows`, `Is`, `Lies`,
  `Linked`, `HasCode`, `Frame`, `AllIn`, `Performed`, `word_code`, `command_code`,
  `word_runs`, `command_runs`.

The proofs are this project's own. Of the A64 sibling project's files
(`a64-model`), those named above were read, and earlier the head
of its `tools/copy_upstream.py`; its `Up/Carry.antt` (two-word sums and differences) and
its other proofs were not read, and the carry arithmetic of `Divide.antt` was done without
them.

### The patch files

`patches/*.patch` are diffs against upstream files, so their context and removed lines are
upstream's Apache-2.0 text (a few dozen lines each); the added lines are this project's.
Anyone who passes a patch on must keep upstream's licence and notices with it.
`patches/neutral-owed/Owed.antt` is this project's own.

`patches/neutral-follows/neutral-follows.patch` is the A64 sibling project's file
(`../a64-model/patches/neutral-follows.patch`), copied unchanged; that tree is its master.
`neutral-follows.repathed.patch` is the same hunks with the two file paths written under
`compiler/backend/x86/assembler/specs/` in place of `build/mounts/assembler/src/specs/`.
`executes-threaded.patch` is the output of this project's `tools/thread_executes.py` on a
scratch copy of upstream; being a diff of 48 upstream files, most of its 3,798 lines are
upstream's text as context. `tools/executes_hand.py` holds 47 short pieces of upstream text
(the strings to be replaced) for the same reason. `PowerChip.antt` and `PowerSimple.antt` are
this project's own; they follow the shape of the sibling's `slice/src/{Chip,Simple}.antt`
(a role table for upstream's register names, then upstream's `simple_is_done`), which was
read, and were written for POWER without copying its text. The role table (which POWER
register plays which of upstream's names) is this project's choice: r1 for `Rsp`, r31 for
`Rbp`, r3 for `Rax`, r13 for `R14`, and distinct registers for the rest. It is not the ELFv2
argument order and no theorem here relies on its particular values beyond their being a table.

Round 7. `neutral-follows.RunsX86.patch` is the sibling's patch again with the record's name
replaced; `executes-threaded.RunsX86.patch` (45 upstream files, 4,667 lines, most of them
upstream's text as context or as lines moved under a new block header) and
`in-frame-pub.RunsX86.patch` (one word) are outputs of this project's tools on scratch
copies. `prune-plan.RunsX86.json` lists names of upstream declarations. `PowerJoins.antt`
is this project's own: it fills the fields of the sibling's `Joins` record for POWER. The
sibling's `slice/src/Runs.antt` (its A64 instance) was read for the shape of the record's
use; the proofs here are about POWER registers and this project's `performs_framed`, and
none of its text is copied. The shape of two short terms is forced by upstream's `Station`
and is the same on both sides (reading `station.reads`, and the case split on
`station.rights.may_write`). `rattle64/src/Framed.antt` is this project's own; it uses
upstream's `after_keeps`, `load-lt` and `image_depth` by name.

The shared library `../neutral/` holds the sibling's `Neutral.antt` and `Joins.antt` (two
lines of the latter changed: the import and the module path in a comment) and this
project's `LongDivision.antt`, by the coordinator's instruction.

`Example.antt` uses upstream's `holds_int` and `holds_bits`
(`compiler/backend/codegen/baseline/refinement/lemmas/Values.antt`) by name; nothing of
their proofs is copied.

## The calling convention

`rattle64/src/Elfv2.antt`, `Calls.antt` and `Function.antt` state or rely on facts of the
64-bit ELF V2 ABI for OpenPOWER (OpenPOWER Foundation, "64-Bit ELF V2 ABI Specification:
Power Architecture"). **All of them are from memory.** The document was not downloaded or
opened in this work (its download is licence-gated; the lab's owner decides), and no text
of it is copied. The section numbers are where I believe each fact is, in revision 1.4/1.5
of the document, and are to be checked against it:

| fact relied on | where used | section believed |
|---|---|---|
| general registers 3 to 10 carry the first eight doubleword arguments, in order | `IsStart.has_arguments`, `few` | 2.2.3 Parameter Passing (2.2.3.1 register use) |
| register 3 carries a result of at most one doubleword | `HasReturned`, `InRegister` | 2.2.4 Return Values (in older revisions part of 2.2.3) |
| LR holds the return address at entry; return is `blr` | `can_return`, `Returns`, `epilogue` | 2.2.1 Register Roles (2.2.1.1) |
| register 1 is the stack pointer, a multiple of 16 at every call, and the same after return | `is_aligned`, `Returns` | 2.2.2 The Stack Frame (2.2.2.1 general requirements) |
| register 2 is the TOC pointer, kept across a local call | `Returns` (kept; never used by the code) | 2.2.1.1; 2.3.2 for TOC handling |
| register 13 is the thread pointer and is never changed by a function | `has_thread_pointer`, `Returns` | 2.2.1.1; thread-local storage in 3.7 |
| registers 14 to 31 are kept by the callee | `Returns`; the saving of 30 and 31 | 2.2.1.1 |
| registers 0 and 3 to 12 are not kept (volatile) | the code's use of 0 and 3 to 12 as scratch | 2.2.1.1 |
| CTR, XER and CR fields 0, 1, 5, 6, 7 are not kept | the code's compares and loops | 2.2.1.1 / 2.2.1.2 |
| the caller's frame begins with a header of four doublewords: back chain at 0, CR save at 8, LR save at 16, TOC save at 24 | `is_lent` (the doublewords at 8 and 16), `prologue` storing LR at 16(r1) | 2.2.2.1, with the figure of the frame; 2.2.2.2 minimum frame |
| the callee may store LR at 16 and CR at 8 above the caller's stack pointer before it makes its own frame | `prologue`, `has_save_words` | 2.2.2.1 / 2.2.2.2 |
| 288 bytes below the stack pointer are safe for a leaf function to use without moving the stack pointer | `prologue` (it uses 272 of them and does not move register 1) | 2.2.2.4 Protected Zone |
| CR fields 2, 3, 4 are kept by the callee | NOT stated in `Elfv2.antt`; the compiled code is believed to set only CR field 0 (`cmpl`/`cmp` with field 0, and record forms are not used), which is not proved as a theorem about CR | 2.2.1.2 |
| register 12 holds the entry address at a function's global entry point; local entry skips the TOC set-up | NOT stated; the code never uses the TOC | 2.3.2.1 (dual entry points) |
| arguments beyond eight doublewords, aggregates, floating point and vector arguments go elsewhere | NOT stated; `few` excludes more than eight | 2.2.3 |

What is this project's choice and not the convention's: the 512 bytes of `reserved_stack`;
`has_save_words` as a statement about upstream's `is_private` (that the two save
doublewords are in the stack region and in no block of the source's memory);
`kept_are_words`; the frame layout below the stack pointer (first argument at -144,
register 30 at -16, register 31 at -8, the command's bytes from -272 up to -16).

## Trace corpus

`/path/to/build/rattle-harness/corpus/corpus-seed{1,2}.jsonl.zst`,
made by the lab's harness on its POWER9 (format: `../harness/TRACE_FORMAT.md`).

## Round 8 additions

* `tools/callcost.py`, `tools/addrprobe.py`: the instruction words are built by hand from the
  instruction formats of Power ISA 3.0B, Book I: branches `b`/`bl` (I-form), `bclr`/`bcctr`
  and their link forms (XL-form) in 2.4 Branch Instructions; `addi`, `addis`, `ori` (D-form)
  in 3.3.9 and 3.3.13; `ld`, `std`, `stdu` (DS-form) in 3.3.2 and 3.3.3; `mfspr`/`mtspr` for
  LR and CTR (XFX-form) in 3.3.17 Move To/From System Register; `or` as register move
  (X-form) in 3.3.13; `rldicr` as shift left (MD-form) in 3.3.14; `sc` in 3.3.1 System Call.
  Section numbers are from memory, as elsewhere in this file; no text or pseudocode of the
  document is copied. The system call numbers (1 exit, 4 write, 90 mmap on ppc64) and the
  mmap flag values are Linux facts from memory. That un-hinted mappings on ppc64 stay below
  128 TiB unless a hint above it is given is recalled from the kernel's documentation of its
  address-space layout; `addrprobe.py` observes it and copies nothing.
* `rattle64/src/Table.antt`: original; `table_step` repeats this project's own `step` with
  another source for the word. `power_table` has the shape of upstream's `Processor` record
  (Apache-2.0), whose field names it must use.
* `../neutral/src/Seat.antt`: the records `Seat` and `Call` have the fields of upstream's
  `Host` and `Activation` (Apache-2.0; `bootstrap/proof/src`), with upstream's names and
  types, less the chip and the host; this closeness is deliberate, since `host_on` and
  `activation_on` must build upstream's records. The idea of splitting them so came from
  the A64 slice (`a64-model/slice/src/Seat.antt`), which does it for its own chip; the text
  here was written against upstream's records, not copied from the slice.
* `../neutral/src/Owed.antt`: `run_command` and `run_owed` have upstream's statements
  (`Control/Running.antt`) with a `Backend` and `Joins` in place of the x86 assembler.
* `patches/neutral-follows/public-helpers.RunsX86.patch` and
  `patches/page-size-experiment/*.patch` are diffs against upstream files: their context and
  removed lines are upstream's text (Apache-2.0).


## Round 9 additions

* `rattle64/src/Frames.antt`: original. The instruction sequences (`entering`, `opening`,
  `spills`, `receiving`, `returning`, `leaving`, `calling`) were chosen here; the comment at
  the top of the file sets them beside the x86 instructions of upstream's prologue
  (`bootstrap/compiler` `Statements/Calls.antt`, Apache-2.0), which was read for *what* each
  step does (which word goes to which slot of the frame, the signed check against the stack
  limit); no upstream text is in the file. The instructions' meanings are this project's
  model (`model/src`); the forms used are `addi` (3.3.9), `cmp` (3.3.10 Fixed-Point Compare),
  `bc` and `bcctrl`/`bclr` (2.4), `ld`/`std` (3.3.2, 3.3.3), `mfspr`/`mtspr` (3.3.17) of Power
  ISA 3.0B Book I, section numbers from memory, nothing copied.
  The *statement shapes* of the theorems (a record for the state after each piece: where the
  program counter is, the stack and frame registers, which registers are kept, memory as an
  explicit expression) follow the A64 sibling's `a64-model/src/Frame/Open.antt`,
  `Frame/Rest.antt` and `Proc/Convention.antt`, which were read so that the two chips'
  theorems line up. No proof was copied; the proofs use this project's own lemmas.
* `patches/neutral-follows/PowerBridge.antt`, `PowerOpens.antt`: the theorem names and
  statements follow the A64 slice's `slice/src/Bridge.antt` and `Opens.antt`
  (`opened_has_registers` … `opened_is_laid_out`, `opening_reaches_…`), deliberately, so that
  they can be compared line for line; they state fields of upstream's records `HasRegisters`
  and `IsOpen` (Apache-2.0), with upstream's names. The proofs were written here for this
  model (different memory lemmas, registers shown modulo 2^64, a different lift to
  upstream's `Reaches`: `many_steps` of `Target.antt`).
* `tools/frametest.py`, `tools/frame_mutants.sh`, `tools/lift_pub.py`,
  `tools/make_helper_patches.sh`: original. The ELF layout in `frametest.py` is that of
  `rattletest.py` (this project's).
* `patches/neutral-follows/function-layer-public.RunsX86.patch` is a diff against upstream
  files: its context and removed lines are upstream's text (Apache-2.0).
* `../neutral/README.md`, the design note on `lp64le page` and `user_top`: the count of 197
  occurrences of 2^47 and the M2 stack address are the A64 sibling's, as reported to this
  project through the coordinator; they were not measured here.
