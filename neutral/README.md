# RattleNeutral

A small AnTT library shared by the backends for processors other than x86 (the POWER model in
`../ppc64-model`, the A64 model in `../a64-model`). It names no processor. The POWER side
owns this folder; others read and mount it.

No file here carries a licence header; the lab adds them later. Nothing here is a copy of an
upstream Rattle file.

| file | from | what |
|---|---|---|
| `src/Neutral.antt` | `a64-model/src/Proc/Neutral.antt`, unchanged | `Backend`, `Performs`: "the code of a command does what the command means" for any `Processor` of upstream's `RattleFunction` |
| `src/Joins.antt` | `a64-model/slice/src/Joins.antt` (sha256 5e4a02ffb1dd0bcc…); two lines differ: the import, now `from RattleNeutral.Neutral use …`, and the same module path in the comment on line 1 | record `Joins runner backend` and the generic `command_runs` |
| `src/LongDivision.antt` | `ppc64-model/rattle64/src/LongDivision.antt`, unchanged (the A64 tree had the same bytes) | the arithmetic of 128 rounds of shift and subtract; imports only the checker's libraries |
| `src/Seat.antt` | new (2026-12-19, POWER round 8) | `Seat` (upstream's `Host` without its chip), `host_on chip follows seat`, `Call` (upstream's `Activation` without its host), `activation_on`: a host and an activation on a chosen chip. The shape is the one the A64 slice arrived at for its own chip (`a64-model/slice/src/Seat.antt`); this is the same over any chip. The fields are upstream's, with upstream's names and types |
| `src/Owed.antt` | new (2026-12-19, POWER round 8) | `Asked`, `run_command`, `run_owed`, `simple_runs`: upstream's `run_command`/`run_owed` and the one-command statements, for any backend with `Joins`. What a backend asks beyond upstream (`joins.Asks`) is one hypothesis, `Asked` |
| `src/Lib.antt` | new | the five modules |

Module paths: `RattleNeutral.Neutral`, `RattleNeutral.Joins`, `RattleNeutral.LongDivision`,
`RattleNeutral.Seat`, `RattleNeutral.Owed`. `Neutral.antt`, `Joins.antt` and
`LongDivision.antt` are byte for byte what they were (same sha256); `Lib.antt` has two more
lines.

A backend gets its `run_command` by one application: `run_command backend joins asked …` with
`this = activation_on chip follows call`. The POWER instance is
`ppc64-model/patches/neutral-follows/PowerOwed.antt` (about 40 lines of proof). The A64 slice's
`Seat.antt`, `Owed.antt`, `Statement.antt` could be replaced by these with `a64_chip`,
`a64_follows`, `a64_joins`; whether to is the A64 side's call. One difference to mind: the
A64 slice proves its extra condition (`plain_low`) inside `run_command_a64` from the world's
validity, which here would go into the proof of `asked` (it receives `IsWellFormed`).

## A note on register width (for both backends)

Upstream's `Follows.are_words` wants every register shown as a number below 2^64. If a model's
registers are unbounded naturals, there are two ways to show them. The A64 slice shows a
register as itself if it is below 2^64 and as 2^64 − 1 otherwise; that leaves "< 2^64"
hypotheses wherever a shown register must equal a model value (its thread-pointer
hypothesis is one). The POWER side shows `gpr r % 2^64` and states its own frame facts
modulo 2^64 as well (`IsAt` of `ppc64-model/rattle64/src/WordRuns.antt`:
`s.gpr 31 % 2^64 ≡ frame.pointer`). With that, `are_words` is `mod-lt`, the join
(`power_joins`) needs no "< 2^64" hypothesis at all, and the model is unchanged. The price was
one instruction choice (`thread_pointer` compiles to `addi r, 13, 0`, whose result the model
already reduces modulo 2^64, where `or` copied the unreduced number) and re-proving three
frame facts. For a model whose instructions already reduce their results modulo 2^64, showing
registers modulo 2^64 is the better general answer; the POWER side recommends it.

## One assumption both backends make: the image's code is never writable (W^X)

Upstream's processor fetches an instruction from the image (`fetch image`), not from memory,
and its `IsWellFormed`/`IsValidWorld` say that memory holds the image's bytes but not that
those bytes cannot be written. A model of a real chip fetches from memory, so somewhere it
has to be said that a store never lands on code. The two backends say the same thing in two
places:

* **A64**: in the model's definition. Its `step` fetches from the image's code table, and no
  instruction changes that table (`a64-model/README.md`, "the code table"). The model
  therefore does not describe self-modifying code. This is part of the trusted model.
* **POWER**: in upstream's own valid-state assumption. The processor of the theorems fetches from
  memory. `Reaches` lets a proof assume at every step that the state is valid, and a valid state's
  memory holds the image's bytes (`IsWellFormed.has_image`), so the word fetched from memory is
  the image's. Inside a run the proofs take it from a code table. Until round 10 the theorems
  had a hypothesis instead, `AvoidsCode` (in every heap, no byte of the code is writable), which
  no image with code can meet; that it is false is now a theorem (`PowerVacuous.antt`), and it is
  gone (`ppc64-model/README.md`, "Round 10").

**What a loader must guarantee for either to describe the machine**: every address `a` with
`code_of image a ≡ some n` (the image's code range) is mapped readable and executable and
*not writable* for the whole run, and nothing writable is ever mapped over that range: not
the thread's stack (`setting.stack`), not a block of MIR's memory, not a thread-local block.
For an ELF image this is a `PT_LOAD` segment with flags R+X and no later `mprotect` or
`mmap` over it; the POWER test programs are built that way (one R+X segment for code, one
R+W segment for data; `ppc64-model/tools/rattletest.py`, `elf`). Given that guarantee, upstream's writable addresses
(`is_writable`: a private stack byte, or a byte of a block with a recorded write) are all
outside the code range, and the state stays valid in the sense above. Neither backend proves the
guarantee: on A64 it is in the model, on POWER in the assumption that every state is valid.

## Design note: `lp64le page`, and a per-target `user_top`

Not implemented. This is what a change to upstream would be, and what was measured.

**Today.** `Host.is_for_x86 : setting.program.declarations.target ≡ x86_64` is used at 248
places in 33 files of the bootstrap proof. `x86_64` is a record of `RattleLanguage.Target`
(sizes, alignments, byte order, `page_size = 4096`). An AArch64 Linux target with 4 KiB
pages is that same record (the A64 sibling: `aarch64 ≡ x86_64` by `refl`), so `is_for_x86`
is really "LP64, little-endian, 4 KiB pages". A POWER9 Linux target differs in one field:
`page_size` is 65,536; so does an arm64 kernel built for 16 KiB pages.

**Proposal.** In `RattleLanguage.Target`, a function `lp64le : ℕ → Target` that is `x86_64`
with the page size as its argument, and `x86_64 = lp64le 4096`. In `Host` (and in
`RattleNeutral.Seat`), two fields in place of `is_for_x86`:

    page : ℕ
    is_lp64le : setting.program.declarations.target ≡ lp64le page
    page_is_large : 4096 ≤ page

The 248 uses rewrite by the new equation as they do by the old one: they read layout
fields, which do not depend on the page size.

**Measured** on a scratch copy
(`ppc64-model/patches/page-size-experiment/page-size-opaque.experiment.patch`: the page size
of `x86_64` made opaque, with the lemma `4096 ≤ page_size`). The bootstrap proof reaches the
page size only through `IsWellFormed.is_mapped` (`page_size ≤ address` and
`address + page_size < 2^47`).

* **Eight repairs, one line each** (hand the bound to `omega`): `stack_is_low`
  (function layer, `Proofs/Frame.antt`), `pictured_is_low` (threads,
  `Sharing/Pictured.antt`), and in the bootstrap proof `readable_is_low`, `writable_is_low`
  (`Machine/X64/Steps.antt`), `is_ordered` (`Activation/Changes.antt`), `mirs_are_low`
  (`Activation/Accesses.antt`), `old_bytes` (`Control/Atomics/Locked.antt`), `prologue_runs`
  (`Control/Entering.antt`). They only need that the first 4096 bytes are unmapped.
* **Five proofs that need real work**, none in the bootstrap proof:
  `space_is_well_formed`, `cutting_found`, `mapping_succeeds`, `new_is_fine` (threads layer,
  `Proofs/Sharing/`) and `prepared_is_well_formed` (runtime theory,
  `Lemmas/Memory/Loads.antt`). They are about mapping memory and write the literal 4096 as
  the unit in which the runtime asks the kernel for pages and rounds sizes. With another
  page size their statements change (round to `page`, not to 4096), and so does the
  runtime code they are about. That is a port of the runtime's memory mapping, not a rename.
* With the eight repairs every module of the bootstrap proof checks except `Theorem`,
  `Theorem/Backed` and `Index`, which rest on the threads layer and the runtime.

**`user_top`.** The same record should carry the top of user addresses. Upstream writes
2^47 (x86-64 Linux) in its specifications; the A64 sibling counted 197 occurrences, and
measured on an Apple M2 that the initial stack is always near 2^48, above that bound. On
the POWER9 used here (Linux, 64 KiB pages) stack and mappings were below 2^47 in three runs
(`ppc64-model/results/addrprobe-talos.txt`), which is that kernel's default limit, not a
property of the chip. So: a field `user_top : ℕ` of the target (2^47 for `x86_64`), used
where the specifications now say `2 ^ 47` (`IsUserAddress`, `is_mapped`, `places_fit`,
`is_low`), probably with a bound such as `user_top ≤ 2 ^ 63` beside it (so that signed
comparisons of addresses stay in range; the POWER opening's stack check needs exactly
that). The 197 occurrences were not classified one by one: which of them need only an
upper bound, and which bound, was **not** checked.

## Which upstream

All six files check against the **unmodified** upstream (commit
3237c1496bb7566637d2bacf51c67d8c984d4e56) and also against a copy with
`ppc64-model/patches/neutral-follows/` applied. None needs the patched copy. (`Joins`, `Seat` and `Owed` are
meant for use with the patched copy, where a `Runner` can be of another chip without x86's
`executes`; their own text does not need the patch.)

## Use

The library has no fixed `antt-project.json`, because a project file holds paths and each user
has its own copy of upstream:

    tools/instantiate.sh UPSTREAM_RATTLE_DIR OUT_DIR

writes `OUT_DIR/antt-project.json` (mounts: those of upstream's `bootstrap/proof`, by absolute
path, and that proof as `RattleMiniProof`) and links `OUT_DIR/src` to `src`. A project then
mounts `"RattleNeutral": OUT_DIR`, and must itself mount the same copy of upstream.

    tools/check.sh ANTT UPSTREAM_RATTLE_DIR WORK_DIR --no-cache

does that and checks. `SHA256SUMS` lists the files; `CHECKED.txt` is the last run.
