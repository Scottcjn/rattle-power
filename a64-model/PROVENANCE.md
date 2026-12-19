# Provenance

No specification document, Arm ASL, Sail model, LNSym, QEMU, binutils source, kernel source, CompCert or other
project was opened, downloaded or copied while writing these files. The meanings and encodings were written from
the author's general knowledge of the A64 instruction set, and then checked against real hardware.

Two things inside the lab were read:
- `../harness/arch/aarch64/insn_table.c` and `insn.h` (the sibling agent's original work): its table rows and their
  fixed bits were read to see which rows the trace corpus has. Its field layout agrees with the decoder here; nothing
  was copied from it. Its reference interpreter `../harness/ref/aarch64_ref.py` was not opened.
- For Steps 1 and 2: `../RETARGET-MAP.md` (the lab's map), and upstream Rattle source files, read only and unchanged:
  `rattle/compiler/backend/x86/assembler/specs/{Machine,Follows,Loaded,Running}.antt`,
  `rattle/bootstrap/backend/src/Words.antt`, `rattle/bootstrap/proof/src/Machine/Meaning.antt` and the end of
  `.../Machine/Commands/Theorem.antt` (Apache-2.0, Copyright 2026 Anthropic PBC). From these the names and shapes
  were taken on purpose, as the task asked: `load`, `stored` (same signatures and recursion), `wrap`, `Core`,
  `execute`, `destination`, `access_of`, `CanExecute`, `Is`, `IsUserAddress`, `Shows`, `executes`; `Word`,
  `Command` and their constructor names, `value`, `after`, `CanCompute`, `CanRun`. The definitions' bodies are
  written for A64 here; `load`/`stored` and the fragment's `value`/`after` clauses are a few lines each and
  necessarily close to upstream's. If these files are published, they should carry upstream's Apache-2.0 notice
  for those few definitions; the lab decides the headers.
- Upstream Rattle documents (`rattle/bootstrap/BACKEND.md`, `x86-model/x86/antt/README.md`, AnTT's primer and
  skill file), for conventions and AnTT syntax only.

GNU `objdump` on the test machine was used as a tool to disassemble one generated ELF (the wrapper and two
compiled words read back as intended). That is use of a program, not of its source.

| Instruction class | Encoding and meaning from | Checked by |
|---|---|---|
| ADD/ADDS/SUB/SUBS immediate (X and W) | general knowledge | corpus rows add_imm, adds_imm, sub_imm, subs_imm: 4,048 records a seed, all agree |
| ADD/ADDS/SUB/SUBS shifted register | general knowledge | add_sh, adds_sh, sub_sh, subs_sh: 5,816 a seed, all agree |
| AND/BIC/ORR/ORN/EOR/EON/ANDS/BICS shifted register | general knowledge | 12,064 a seed, all agree |
| MOVN/MOVZ/MOVK | general knowledge | 2,358 a seed, all agree |
| MADD/MSUB | general knowledge | 2,488 a seed, all agree |
| LDRB/LDRH/LDR, STRB/STRH/STR (unsigned offset) | general knowledge | not in the corpus; 1,400 generated programs on the M2 (12,803 stores, 13,073 loads), all pass |
| B, BL, B.cond, CBZ/CBNZ, BR, BLR, RET | general knowledge | not in the corpus; the same 1,400 programs, all pass |
| popcount sequence | general knowledge (a well-known bit-counting method) | 1,000 values: model, Python and M2 agree |
| SVC | general knowledge | not in the corpus; the ELF tests run `svc #0` on hardware but outside the model |
| register 31 as SP or zero register | general knowledge | corpus classes reg31-sp, reg31-zr, reg31-all within the rows above |

Documents that would need a click-through or forbid reproduction: none was fetched, so none is listed.

## Second round (stages 1 to 4)

Still no specification document, ASL, Sail, LNSym, QEMU, binutils, kernel or CompCert source was opened or copied.

Upstream Rattle/AnTT, commit 3237c1496bb7566637d2bacf51c67d8c984d4e56 (Apache-2.0, Copyright 2026 Anthropic PBC):
- `/path/to/build/rattle-a64-model/upstream-copy/` is an unmodified copy of the libraries the
  project mounts (made by `tools/copy_upstream.py`; list in `results/upstream-copy.txt`), with upstream's headers
  intact. Two symbolic links were added inside the copy (`rattle/antt/lib`, `rattle/antt/port`) to mirror the
  checkout's layout; no file content was changed. The checkout itself was only read.
- `src/Up/*.antt` import upstream's definitions and restate none of them. They are mine: the compiler
  (`Code`), instruction lemmas (`Insns`), run bookkeeping (`Run`), arithmetic bridges (`Arith`), `Words`, `Commands`.
- Close to upstream's Apache-2.0 text (a few lines each, same names and shapes on purpose): `State.load`,
  `State.stored`, `State.allowed` (shape of `AllIn` as a test); `src/Small` names `Core`, `execute`, `destination`,
  `access_of`, `CanExecute`, `Is`, `IsUserAddress`, `Shows`, `executes`, `Linked`, `Holds`, `Runs`; the fragment in
  `src/Lang/Words.antt` (`Word`, `Command`, `value`, `after`, `CanCompute`, `CanRun` restated for a subset);
  `Up/Words.antt`'s private `ones_fit` has the same statement as a private lemma of upstream's
  `Machine/Words.antt` (two lines); `Up/Run.by_zero` has the shape of upstream's `by_zero`.
  If published, those should carry upstream's notice; the lab decides the headers. No file here has a header yet.
- Additionally read, unchanged: `rattle/bootstrap/backend/src/Item.antt`, `rattle/bootstrap/proof/src/Machine/
  {Scene,Words}.antt`, `rattle/build/mounts/assembler/src/specs/Lemmas/Bytes.antt`,
  `rattle/compiler/lemmas` (`Bits`, `Proofs/Bits/Counting`, `Proofs/Numbers`), `antt/lib/native/src/Nat.antt`.

| Instruction class (added in the second round) | Encoding and meaning from | Checked by |
|---|---|---|
| CSEL/CSINC/CSINV/CSNEG | general knowledge | corpus rows, all records of both seeds agree |
| UDIV, SDIV, LSLV, LSRV, ASRV, RORV | general knowledge | corpus rows, all agree; UDIV/LSLV/LSRV/ASRV also in 800 `Up` programs on the M2 |
| RBIT, REV16, REV32, REV, CLZ, CLS | general knowledge | corpus rows, all agree; RBIT/CLZ also in the `Up` programs |
| UMULH, SMULH | general knowledge | corpus rows, all agree; UMULH, MSUB also in the `Up` programs |
| SBFM, BFM, UBFM, EXTR | general knowledge | corpus rows, all agree; UBFM/SBFM also in the `Up` programs |
| ADC, ADCS, SBC, SBCS; CCMN, CCMP (register, immediate) | general knowledge | corpus rows, all agree |
| AND/ORR/EOR/ANDS immediate (bitmask immediates) | general knowledge | corpus rows, all agree |
| ADD/SUB extended register | general knowledge | corpus rows, all agree |
| ADR | general knowledge | corpus rows (480 records a seed), all agree at PC = 0 |
| MRS/MSR NZCV | general knowledge | corpus rows, all agree |
| fault on a disallowed load or store | general knowledge of page protection | 415 generated programs die of SIGSEGV where the model faults |
| bit count by 64 rounds of shift and add | own construction | proved equal to upstream's `count_low_ones 64`; 226 uses in the `Up` programs |

The sibling's `../harness/ref/aarch64_ref.py` was still not opened; the corpus records were compared against, not copied.

## Third round (stages a to e)

Still no specification document, ASL, Sail, LNSym, QEMU, binutils, kernel or CompCert source was opened or copied,
and the sibling's `../harness/ref/aarch64_ref.py` was not opened.

- Further upstream libraries mounted read-only from the unmodified copy (same commit): `RattleFunction`,
  `RattleDenotation`, `RattleInstances`, `RattleLanguage`, `RattleMachine`, `RattleMemory`, `RattleTrees`.
- Upstream files read for stage (d), unchanged: `rattle/compiler/backend/refinement/function/src/{Processor,
  Function,Simulation}.antt`, `rattle/build/mounts/x86_processor/src/specs/{Processor,Instruction}.antt`,
  `rattle/build/mounts/assembler/src/specs/{Follows.antt,Lemmas/Running.antt}`,
  `rattle/bootstrap/proof/src/Machine/{Processor.antt,X64/Runs.antt,Commands/Theorem.antt,Commands/Ending.antt}`.
- Close to upstream's Apache-2.0 text: `src/Proc/Processor.antt` record `Abi` has the same six fields, names and
  types as upstream's `Abi` (`assembler/src/specs/Lemmas/Running.antt`), since they are the fields of upstream's
  `Processor`; `src/Proc/Neutral.antt` `Performs` follows the shape of upstream's `Performs`
  (`bootstrap/proof/src/Machine/Commands/Theorem.antt`) on purpose. If published these should carry upstream's
  notice. `patches/0001-processor-neutral-performs.patch` adds a file to upstream's tree and one `pub mod` line;
  its context lines quote four lines of upstream's `Machine.antt`. No file has a licence header yet.
- New compiled constructors (`compare_bytes`, `copy`, `move_bytes`, `fill_bytes`, `spread`): the code sequences
  are my own construction from instructions already in the model; no new instruction was added to the model.
- New small-machine instructions (stage c) reuse the model's existing decoders; encodings from general knowledge,
  each checked by `decodes` (encode then decode) and by the corpus rows of the second round.
- The ELF header layout and the Linux `exit_group` number (94) and `write` number (64) on aarch64: general
  knowledge; checked by the programs running on the M2.

## Fourth round (stages 1 to 5)

- `src/Up/Run.antt` (`Track`, the new `Reaches lo hi`), `src/Proc/Kept.antt`, `src/Proc/Ranged.antt`,
  `src/Proc/Commands.antt`, `src/Proc/Backend.antt`: my own statements and proofs. They use upstream's
  definitions through the mounts (`Reaches`, `State`, `plain_rights`, `Setting`, `Image`, `in_range`, `CanRun`,
  `after`, `after_has_bytes`), unmodified.
- `src/Proc/Neutral.antt` follows the shape of upstream's `Performs` on purpose (as before); the fields `Suits`
  and the `Setting` argument of `IsAt` are my additions. `src/Proc/FromX86.antt` is built only from upstream's
  names (`Station`, `IsAt`, `KeepsSaved`, `At`, `past`, `command_code`, `command_runs`, `From`, `Goal`,
  `world_of`, `core_of`); its proof is mine. Both are also in `patches/0001-processor-neutral-performs.patch`
  as two new files for upstream's tree (context lines quote nine lines of upstream's `Machine.antt`). If published
  these should carry upstream's notice. No file has a licence header yet.
- `src/Up/Carry.antt`: the ADCS and SBCS encodings (sf=1, op, S=1, 0b11010000, Rm, 0b000000, Rn, Rd) are from
  general knowledge of the A64 instruction set; nothing was copied. Checked three ways: the lemmas `dec_adcs` /
  `dec_sbcs` (the model's decoder gives `AddSubCarry`), `llvm-mc-20 --disassemble` on two words (used as a tool
  only: it printed `adcs x3, x1, x2` and `sbcs x3, x1, x2`), and 300 programs on the M2 (`tools/gen_carry.py`).
  The model's semantics of these instructions is the second round's and is covered by the replay corpus (787 ADCS
  and 827 SBCS 64-bit records in each seed).
- `src/Proc/Aapcs.antt`: the register roles (arguments X0..X7, result X0, link register X30, callee-saved
  X19..X29, stack pointer a multiple of 16) are the publicly documented integer rules of Arm's "Procedure Call
  Standard for the Arm 64-bit Architecture" (AAPCS64), written from general knowledge; no text of the standard was
  copied or downloaded. The thread pointer in X28 and the 4096 bytes of unchecked stack are the lab's own choices,
  not the standard's. `Holds`, `type_of`, `type_size`, `word_bytes` and `no_cache` are upstream's, used through
  the mounts (`Rattle.x64_refinement.specs.Convention` is processor-neutral in these four names despite its
  library's name; a mount for it was added to `antt-project.json`). The record shapes `IsStart` / `HasReturned`
  follow upstream's records of the same names (`x64_refinement/src/specs/Convention.antt`) in outline.
- `tools/gen_carry.py`, the `probe` function of `tools/gen_up.py`: mine. The MOVZ/MOVK/SUBS/CSINC/STR words in
  `gen_carry.py` are hand-assembled from general knowledge and are test scaffolding, not part of any proof.

## Fifth round (stages 1 to 5)

- `src/LongDivision.antt`: NOT mine. It is the lab's POWER sibling agent's file
  `ppc64-model/rattle64/src/LongDivision.antt`, copied unchanged on the coordinator's
  instruction (sha256 `10ba0463602f7d0f5cf918d4c2962a70207c7f37c3b37001dacd30ec96bfd850` at the time of the
  copy). It has no licence header either.
- `src/Long/Divide.antt`: mine. The first part is a layer over the shared file; `round_words` and its
  abbreviations are my own arithmetic of add-with-carry / subtract-with-carry on two words. Restoring
  shift-and-subtract division is textbook material; nothing was copied.
- `src/Up/Divide.antt`, the long cases in `src/Up/Words.antt`, `src/Up/Emits.antt`, `src/Up/Code.antt`
  (`divide_body`, `divide_tail`): mine. Encodings: ADCS/SBCS as in round 4; CSEL (sf=1, 0b0011010100, Rm, cond,
  0b00, Rn, Rd; condition 2 = carry set), CMP as SUBS with Rd = 31, from general knowledge of the A64
  instruction set. Checked by the decoder lemmas (`dec_csel` etc.), and by the 800 + 6,000 programs on the M2.
- `src/Small/*.antt`: the three new instructions are mine, in the shape of the existing ones.
- `src/Up/Calls.antt`, `src/Frame/*.antt`, `src/Proc/Enter.antt`: mine. Encodings of BL (0x94000000 + imm26),
  BLR (0xd63f0000 + Rn*32), RET (0xd65f03c0), LDR/STR unsigned offset, ADD/SUB immediate with register 31 as
  SP, ADR (immlo = 0): general knowledge; checked by the decoder lemmas against the model's decoder (which the
  replay corpus tests for these classes except BL/BLR/RET/ADR targets) and by `tools/gen_frame.py` on the M2.
  The frame layout (save X29/X30 below SP, X29 as frame pointer) follows the usual AAPCS64 frame record in
  outline; saving X27 and the ADR for the image address are the lab's own.
- `src/Proc/Leaf.antt`: the statement and proof route follow the POWER sibling's `returns_at_once`
  (`ppc64-model/rattle64/src/Elfv2.antt`, read on the coordinator's instruction): the record `IsEmpty`, the
  lemma `in_image` and the shape of the `Implements` proof are adapted from it (lab-internal, not upstream).
  `word_of_image` / `join_is` and the A64 step are mine. Upstream's definitions are used through the mounts,
  unmodified; if published, the parts that mirror upstream's record shapes should carry upstream's notice.
- `tools/gen_frame.py`, the probes of `tools/gen_up.py`, the new mutants of `tools/up_mutants.py`: mine.

## Sixth round (stages b, c, a)

- `src/LongDivision.antt`: NOT mine; the POWER sibling's file, re-synced on the coordinator's instruction
  (sha256 `7b30fc9454ed3cf54bd468dee129dc5d2b3368b91da38861afc76ccc3e50125e`, its file as of 2026-12-19 00:43
  local time; it adds `two_pos`, `remainder_low`). Only the module path differs from the sibling's use of it.
- `src/Proc/Function.antt`, `src/Proc/Call.antt`, `leaves` in `src/Proc/Enter.antt`, the new `Suits` and
  `held_rights` in `src/Proc/Backend.antt`: mine. They use upstream's `Reaches`, `AreWithin`, `can_run_more`,
  `after_keeps`, `CanRun`, `after`, `Fits` through the mounts, unmodified. No new instruction encodings.
- `tools/gen_function.py`, the hole mode of `tools/gen_up.py`: mine.
- `tools/neutral_patch.py`, `tools/scratch_slice.sh`: mine. `patches/neutral-follows.patch` is the output of
  `diff -ru` between the unmodified copy and the scratch copy: its context and removed lines are upstream's
  text (Apache-2.0, commit 3237c149...), its added lines are mine. It is a change to upstream files and so is
  kept as a patch only; if published it carries upstream's licence and notice.
- `slice/src/*.antt`: mine. `a64_chip` fills upstream's record `Chip`; the assignment of upstream's sixteen
  register names to A64 registers (`role`) is my choice, following the roles the bootstrap proof gives those
  names (stack pointer, frame pointer, thread pointer, stack limit, result address, kept registers) and the
  AAPCS64 argument and callee-saved registers from general knowledge. `simple_is_done_on_a64` applies
  upstream's `simple_is_done`.
- `PLAN-mir-side.md`: mine; it describes upstream's files by name, size and role and quotes one sentence of an
  upstream comment.


## Seventh round (the code table; N2; the first statements)

- `src/State.antt`, `src/Exec.antt`: the model's definition changed. `State` has a new field `code`, a table
  that `step` fetches from and that no instruction changes. It is the lab's own modelling choice (it says
  that the program text is not self-modifying); it follows no document. For a thread of upstream's processor
  the table is `code_of image` (`src/Proc/Processor.antt`), the bytes that upstream's `Image.bytes` holds in
  `Image.code`.
- `src/Proc/Framed.antt` (`framed_code`, `performs_framed`), `performs_on` in `src/Proc/Backend.antt`,
  `src/Proc/Ranged.antt` as rewritten: mine. No new instruction encodings (`enc_subi`, `enc_load` are the
  round-2 ones).
- `tools/prune_uses.py`, `tools/gen_framed.py`, the framed mode of `tools/gen_up.py`: mine.
- `slice/src/Joins.antt`, `Runs.antt`, `Seat.antt`, `Owed.antt`, `Statement.antt`, and `word` in
  `slice/src/Chip.antt`: mine. `Seat` and `Call` repeat the fields of upstream's records `Host` and
  `Activation` (bootstrap/proof/src/Host.antt, Invariant.antt), field for field in upstream's words, without
  the chip and the host: they are upstream's text (Apache-2.0) rearranged. In `Owed.antt` the four private
  helpers `still_has`, `aside`, `at_frame`, `station` restate upstream's `still_has_registers`, `is_aside`,
  `is_at`, `station_of` (bootstrap/proof/src/Control/Running.antt, about 45 lines), because that upstream
  module does not check under the patch yet; their statements and proofs are upstream's, adapted only in
  names. They are to be deleted for imports once it does. `run_command_a64` and `run_owed_a64` follow the
  shape of upstream's `run_command` and `run_owed` in the same file. If published, `slice/` should carry
  upstream's notice.
- The probe `results/r7-sp-alignment-probe-m2.txt` is two five-instruction programs written by hand from the
  encodings already cited (SUB immediate, LDR unsigned offset, MOVZ, SVC).


## Eighth round (SP alignment; X25; the rebase; the opening)

- `src/Exec.antt` (`misaligned`, `base_ok`), `src/Small/Machine.antt` (`aligned`): the model's definition
  changed. The rule (a load or store with SP as its base faults when SP is not a multiple of 16, before the
  address is looked at) is written from the lab's own probe on the M2 (`results/r8-sp-rule-probe-m2.txt`), not
  from any document's text or pseudocode. That Linux enables the stack-pointer alignment check for user mode
  is general knowledge; the probe is the evidence used.
- `tools/gen_sp_probe.py`, `tools/vm_run_sp_probe.py`: mine. The 21 programs are written by hand from
  encodings already cited (ADD/SUB immediate with SP, LDR/STR unsigned offset, MOVZ, SVC) plus five forms new
  to this folder and used only in the probe, not in the model: LDUR, LDR with a register offset, pre-index
  STR, post-index LDR, LDRB/LDR W. Their encodings are from the public A64 instruction set tables (general
  knowledge of the encoding fields); each probe's outcome on the machine is the check that the word is the
  instruction meant, and nothing proved depends on them.
- `src/Frame/Open.antt`, `tools/gen_open.py`: mine. The sequence of operations is upstream's x86 prologue
  (rattle bootstrap, `Statements/Calls.antt`, `prologue`; Apache-2.0), re-expressed in A64 instructions whose
  encoders are the round-2 and round-5 ones (`enc_subi`, `enc_addi`, `enc_cmp`, `enc_cset`, `enc_cbz`,
  `enc_store`, `enc_adr_back`); the file's head quotes upstream's nine instructions in one table. No new
  encodings.
- `tools/rebase_slice.sh`, `tools/apply_sibling.py`: mine. They read the POWER sibling's patch files
  (`ppc64-model/patches/neutral-follows/`) and the shared library `neutral/`; neither is copied into this
  folder or changed.
- `slice/src/Target.antt`: mine; one definition applying upstream's `Implements`.
- Deleted: `src/Proc/Neutral.antt`, `src/LongDivision.antt`, `slice/src/Joins.antt` (now
  `RattleNeutral.Neutral`, `.LongDivision`, `.Joins`, the sibling's shared library, which took the first and
  third from this folder and the second from its own tree). The round-7 snapshot keeps the private copies.
- No licence headers on any new file (the lab adds them later).

## Ninth round (the rest of the frame; the bridge; signals; memory tests)

- `src/Frame/Rest.antt`, `tools/gen_conv.py`: mine. The sequences of operations are upstream's
  (rattle bootstrap, `Statements/Calls.antt`: `spill_registers`, `receive`, `leave`, `call_code`; Apache-2.0),
  re-expressed in A64 instructions; the file's head quotes upstream's instructions in one table. Encoders:
  the earlier ones (`enc_subi`, `enc_addi`, `enc_store`, `enc_load`) and two new ones, `enc_adr` (ADR
  forward: the round-5 `enc_adr_back` with a non-negative offset) and `enc_br` (BR Xn: the word of BLR/RET
  with the two-bit operation field at its third value, which the round-5 decoder `dec_branch_register`
  already had). Both are from the public A64 encoding tables (general knowledge of the fields); the M2 test
  of the whole call is the check that the words are the instructions meant.
- `slice/src/Bridge.antt`: mine. It states fields of upstream's `IsOpen` (bootstrap/proof,
  `Control/Entering/Opening.antt`; Apache-2.0) with upstream's own names; the field statements are short
  excerpts written out because the record cannot be named (README).
- `tools/gen_callcost.py`, `tools/vm_run_callcost.py`: mine; words written by hand from encodings already
  cited plus pre-index STR and post-index LDR (round 8 probe forms) and B.cond/SUBS (round 1). A timing only.
- `tools/gen_prog.py` (`--memory`, the real-stack blocks): mine. `ADD SP, Xn, #imm` is the round-2 ADD
  immediate with Rd = 31. The record format of `records.jsonl` is this folder's own, not the shared harness's
  hx-trace-1 (which was read, not copied or changed).
- The signal notes in the README rest on reading the native-backend sibling's `notes/PIPELINE.md` and
  upstream's runtime, listing and linux specs (short quotations only), and on general knowledge of Linux
  signal delivery; no kernel source or other project was copied or consulted.
- No licence headers on any new file (the lab adds them later).

## Tenth round (one call theorem; IsOpen n; receive_all; the entry; runtime routines; rebase)

- `src/Frame/Whole.antt`, `src/Proc/Convention.antt`, `tools/gen_call.py`: mine. `returning` and `keeping`
  are upstream's `put Rax (word_at depth)` and `keep_result` (rattle bootstrap, `Statements/Calls.antt`;
  Apache-2.0) re-expressed with encoders already cited (`enc_subi`, `enc_load`, `enc_store`).
- `src/Frame/Routines.antt`, `tools/gen_start.py`, `tools/vm_run_start.py`: mine. BRK #0 (0xd4200000) and the
  permanently undefined word 0: public A64 encoding tables (general knowledge). `start`: MOVZ (round 1
  encoder), MOVN X4,#0 (0x92800004), SVC #0 (0xd4000001), LSR X9,X0,#47 as UBFM (0xd36ffc09), CBZ, B, ADD/SUB
  immediate, ADD register, ADR: the same tables; Linux system call numbers 222 (mmap) and 94 (exit_group) and
  the mmap constants 3 and 0x22 are from general knowledge of the Linux AArch64 ABI, no header or kernel
  source opened. The idea of what `Start` does follows upstream's runtime in outline only (no text copied);
  the native-backend sibling's `Runtime.antt` and `targets/a64/Machine.antt` were READ for the comparison
  table and nothing was copied from them (the two routine words are the same because the instructions are).
- `slice/src/Plain.antt`, `Spilled.antt`, `Receive.antt`, `Opens.antt`, `Enters.antt`: mine. They call
  upstream's lemmas by name (`receives_all`, `is_laid_out`, `is_free`, `with_scratch`, `is_ordered`; Apache-2.0)
  and mirror, in a few lines each, the shape of upstream's `receives` and `runs_spills`
  (`bootstrap/proof/src/Control/Entering.antt`, `Entering/Opening.antt`): the record built in `receives_a64`
  follows upstream's `receives` field by field (a short excerpt's worth; it cannot be called because upstream's
  is private and x86-parameterised).
- `slice/src/Owed.antt`: the four private copies of upstream helpers were deleted; upstream's own are imported.
- Rebase: the POWER sibling's `neutral-follows.RunsX86.patch` and `executes-threaded.RunsX86.patch` are read
  by `tools/rebase_slice.sh` from the sibling's folder; neither is copied here.
- No licence headers on any new file (the lab adds them later).

## Eleventh round (registers below 2^64; prologue with both branches; shared Seat/Owed; target; 2^47)

- `src/Width.antt`: mine. It states and proves a property of this folder's own `exec` and `decode`; no
  outside source. The BL/BLR change in `src/Exec.antt` (link reduced modulo 2^64) follows from the register
  being 64 bits wide (general knowledge of A64; no document opened).
- `src/Proc/Processor.antt` (`narrow`, `may_step`): mine.
- `slice/src/Overflows.antt`, `Prologue.antt`: mine. They call upstream's `overflows`, `begins`,
  `from_state`, `assume_valid` by name (Apache-2.0; the first two made public by the POWER sibling's
  `public-helpers.RunsX86.patch`, read from its folder, not copied). Three lines mirror upstream's
  `prologue_runs` (`bounds`, `mapped`, the `Entered` record), a short excerpt's worth, because upstream's is
  private to its x86 block.
- `slice/src/Seat.antt`, `Owed.antt`, `Statement.antt`: now instances of the lab's shared library
  `neutral/` (`src/Seat.antt`, `src/Owed.antt`), read through
  `tools/instantiate.sh`, not copied.
- `tools/target-test/*.antt`: mine; they test the native-backend sibling's patch 0001 (read, applied to a
  scratch copy of one upstream library, not copied here).
- `tools/m2_va_layout.py`: mine. `mmap` flag values 0x22 and 0x100000 (MAP_FIXED_NOREPLACE) and the
  `/proc/self/maps` format: general knowledge of Linux; no header or kernel source opened. The description of
  the legacy layout and of `ADDR_COMPAT_LAYOUT` is from general knowledge and from the measurement itself.
- No licence headers on any new file (the lab adds them later).


## Twelfth round (the return record; the body walk; Implements modulo one hypothesis; the whole function)

- `slice/src/Walk.antt`: mine. `ReturnsA64` mirrors the field names of upstream's `Returns`
  (bootstrap/proof/src/Control/Position.antt) and `ReturnJoin` the statement of upstream's `return_runs`
  (Control/Returning.antt), both Apache-2.0, a short excerpt's worth, with the A64 code in place of the x86
  code. `body_runs_a64` calls upstream's `regrouped`, `unless_fault`, `along`, `at_fault`, `bind_found`,
  `pure-bind` by name and follows the order of upstream's `sequence_correct`, `return_correct` and
  `function_ending` (private to upstream's x86 block, so the few lines are written again here).
- `slice/src/Simulates.antt`: mine. The simulation record follows upstream's `stub_simulates` and the
  `IsOwnEntry` record upstream's `simulates` (bootstrap/proof/src/Functions.antt; private there), a short
  excerpt's worth each.
- `tools/gen_whole.py`: mine, from this folder's `tools/gen_start.py`. `tools/gen_prog.py --calls`: mine;
  BL, BLR, B, STR and MOVZ/MOVK encodings as already cited for those instructions in earlier rounds.
- The 2^47 count: `grep` over my unmodified copy of upstream; no upstream text copied beyond the short lines
  quoted in the README.
- No licence headers on any new file (the lab adds them later).

## Thirteenth round (the return join; `Laid` from the code; a closed example; its code on the M2)

- `slice/src/Returning.antt`: mine. `return_runs_a64` states upstream's `return_runs` and follows the order of its proof
  (bootstrap/proof/src/Control/Returning.antt, Apache-2.0) with A64 code; it calls upstream's `is_out`, `word_found`,
  `limits`, `has_passing`, `passes_word` by name. They are public through the POWER sibling's
  `function-layer-public.RunsX86.patch`, read from its folder by `tools/rebase_slice.sh`, not copied here.
- `src/Frame/Leaves.antt`, `src/Frame/Result.antt`, `src/Proc/Last.antt`, `slice/src/Steps.antt`, `slice/src/Function.antt`:
  mine. The three cases of a result are those of upstream's `Passed`; the A64 words use encodings cited in earlier rounds.
- `slice/src/Example.antt`, `slice/src/ExampleConstant.antt`: mine; the MIR is written by hand, not taken from a
  compiler or from upstream.
- `tools/gen_example.py`, `tools/vm_run_example.py`: mine, from `tools/gen_whole.py` and `tools/vm_run_start.py`. The few
  extra encodings (MOV register, CMP, B.cond, NOP) are general knowledge of A64; no Arm document was opened.
- The external drive that holds the scratch folder dropped off the bus during the round (09:54 on 2026-12-19) and was
  mounted again at 10:25. Meanwhile the work ran from a scratch folder on the laptop's own disk, with a fresh clone of
  upstream at 3237c1496bb7566637d2bacf51c67d8c984d4e56 and an `antt` built from it (sha256 `60e65967…ca77`). Since then the
  two copies of upstream were compared (the same, but for three libraries that the laptop's copy held in place) and all
  final checks ran again on the drive with the usual binary (sha256 `f837957e…e0bf`). `tools/localise_sources.py`
  made those three libraries local; `A64_BUILD` in `env.sh` names another scratch folder.
- No licence headers on any new file (the lab adds them later).
