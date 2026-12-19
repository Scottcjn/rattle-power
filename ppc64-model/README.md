# A model of 64-bit POWER in AnTT, and compilers proved against it

All files in this folder are original work for the lab. They carry no licence headers; the
lab adds them later. Nothing here is a copy of an upstream Rattle file, and no upstream file
was changed in place. `patches/` holds diffs against upstream files, each applied only to
scratch copies kept for that purpose: one against `Running.antt` that was tried and rejected;
one against `Invariant.antt` that adds a processor-neutral restatement and checks; the A64
sibling project's `neutral-follows.patch`, copied unchanged (it is the master); and this
project's `executes-threaded.patch`, which makes all of upstream's bootstrap proof check
again under the sibling's patch (see "Round 6").
The target-neutral files (`Neutral.antt`, `Joins.antt`, `LongDivision.antt`) are no longer
in this folder: they are the shared library `RattleNeutral` in `../neutral/`, which
`rattle64` mounts (see "Round 7"). Sources of facts, and the definitions here that are close to upstream's
Apache-2.0 text, are listed in PROVENANCE.md.

AnTT is the proof checker that ships with Rattle (github.com/anthropics/rattle, Apache-2.0).
The checker binary and its `std` and `native` libraries used here are a build and a copy of
upstream commit 3237c1496bb7566637d2bacf51c67d8c984d4e56, kept outside this folder in
`/path/to/build/rattle-ppc64-model/` (`bin/antt`, `upstream/`).
`upstream/` is an unmodified copy of that commit's AnTT sources (see "The copy of upstream"
below); `rattle64/` mounts Rattle's own libraries from it.

## STATUS (round 10, 2026-12-19)

**The gap reported in round 9 is closed.** `run_command_power`, `run_owed_power` and
`simple_runs_power` had a hypothesis, `AvoidsCode`, that no image with code can meet, so they said
nothing about any real program. Now:

* that `AvoidsCode` is false is a theorem (`PowerVacuous.avoids_code_is_false`);
* the hypothesis is gone from the three theorems: the proofs take the code from the image's code
  table, and the processor they speak of still fetches from memory;
* they are not empty: `PowerExample.antt` applies `run_command_power` to a closed program, linked
  text, call and state, with no hypothesis left.

Also new: the state after the POWER opening is open and laid out in upstream's sense
(`PowerBridge.antt`), and the opening is run in upstream's `Reaches` (`PowerOpens.antt`).

**Not done: upstream's `prologue_runs` for POWER, the return, and upstream's `Implements` for a
function compiled from MIR.** Every seat still needs a program whose target record equals
`x86_64`'s, which is false for a target with 64 KiB pages. Details: "Round 10".

Where an older section below says `AvoidsCode`, `Avoids` in `Suits`, or `suited_from`, it
describes that round, not the files as they are.

## Patches for the sibling projects (round 9)

**A fourth patch, `function-layer-public.RunsX86.patch`**, applied after the other
three (sha256 b8ec07eb64abc90df4a70c59df885cf599edd8be072422fb5a3c23155c032703, 9 files). It
makes public, outside every `x86` block, the helpers of `Control/Returning.antt` (`is_out`,
`IsLeaving`, `HasResult`, `HasGone`, `signature`, `has_passing`, `limits`, `same_result`,
`as_declared`, `is_hidden`, `Reaching`) and the rest of the function layer that does not use
`x86` (83 names). `frame_at_exit` is upstream's, in `RattleFunction.Proofs.Frame`. Checked by the
coordinator on a fresh copy of upstream with the four patches and an empty cache: 2,755
modules, 51,459 declarations admitted, 0 not, exit 0 (`results/patch-function-layer-public.txt`).

**New: a third patch, `public-helpers.RunsX86.patch`, on top of the pair** (sha256
`d482aceef927f0591a82b29dac881f4911ad9acf86201e16bf97ed5ea12a8375`; 2 files, +250 −202). It
makes `pub`, and puts outside the `x86` blocks, the helpers of upstream's `Implements` that
the A64 side asked for: `has_room_if`, `overflows`, `overflow_is_low`, `unless_fault`,
`past_tables`, `begins` (`Control/Entering.antt`) and `IsRunning`, `progresses`, `forgets`
(`Functions.antt`). None of the nine uses `x86`. `from_state` needed nothing: it is
upstream's, in `assembler/specs/Lemmas/Running.antt`, already `pub` and outside any `x86`
block. What still takes `x86` in those two files and why is listed in
`patches/neutral-follows/README.md`, item 4. Checked on upstream + pair + this patch and
nothing else, `antt check --no-cache -j 4 --process-memory 12GiB .` in
`rattle/bootstrap/proof`: **exit 0, 68 libraries, 2,755 modules, 51,459 declarations
admitted, 0 not**; the same with `in-frame-pub` added (`results/patch-public-helpers.txt`).
Three places of it were finished by hand (said in that README). The pair itself is unchanged.

**New in the shared library `../neutral/`**: `Seat.antt` and `Owed.antt` (a host and an
activation on any chip; `run_command`, `run_owed`, `simple_runs` for any backend with
`Joins`). The three older files have the same bytes; `Lib.antt` has two more lines. See
`../neutral/README.md`, which also has a note on showing registers modulo 2^64.

### Round 7 status, still true

**The cleaned patch pair checks against all of upstream's bootstrap proof**: on a scratch
copy made of the unmodified upstream copy plus the two patches below and nothing else,
`antt check --no-cache -j 4 --process-memory 12GiB .` in `rattle/bootstrap/proof` ends with
exit status 0, 68 libraries, 2,755 modules, 51,459 declarations admitted, 0 not
(`results/patch-runsx86.txt`). Rebase onto these (in `patches/neutral-follows/`, apply with
`patch -p1` in the folder that holds `rattle/`, in this order):

| file | sha256 |
|---|---|
| `neutral-follows.RunsX86.patch` (2 files, +22 −20) | `a99995c9030adee6483f761ba9bd2eb2e2ce8165f4d0c4d00e3a611f987c5daa` |
| `executes-threaded.RunsX86.patch` (45 files, +1012 −921) | `21eb69e5093a4ebebf6bc910d3a4d29d8d750da6094d4075aeee7a3e2f24de92` |
| `in-frame-pub.RunsX86.patch` (optional, one word; see below) | `a34209bdbdd425121358541fe6b9a744ccfbb7bdc05dd2fa5143873b3145c1c7` |

* The record is renamed from `Executes` to **`RunsX86`** (the old name collided with
  `RattleFunction.Simulation.Executes`). `neutral-follows.RunsX86.patch` is the A64
  sibling's `neutral-follows.patch` with that one word replaced and the two paths written
  under `compiler/backend/x86/assembler/specs/`.
* Every **public** definition and lemma of the bootstrap proof that does not use `x86` is
  now outside any `x86`-parameterised block, at both levels of nesting. In particular, in
  `Control/Running.antt`: `still_has_registers`, `is_aside`, `is_at`, `station_of`; in
  `Control/Entering/Opening.antt`: `first_heap`, `KeepsRest`, `is_free`, `IsOpen`,
  `is_laid_out`, `in_frame`, `link`, `notes`; also `Performs` and `Ends` of the command
  theorems, `storage_is_freed`, `continues_in_storage` and others, 48 names in 15 files (the list is
  `patches/neutral-follows/prune-plan.RunsX86.json`).
* What still takes the argument: 243 declarations stand in `x86`-parameterised blocks at
  the margin; 163 of them use it (directly or through one that does). 80 do not use it and
  were left where they are: 79 are not `pub` (no other module can name them), and one is
  `pub`: the abbreviation `Starts` of `compiler/backend/runtime/theory/lemmas/Startup.antt`
  (the x86 runtime's start-up theory, used only in that file, in a block edited by hand).
* `in_frame` of `Opening.antt` is outside the `x86` block but upstream declares it without
  `pub`. `in-frame-pub.RunsX86.patch` adds that one word; it is not part of the threading
  and is kept separate. With it the same check is again exit 0, 2,755 modules, 51,459
  declarations. (`incoming_words` is already `abbrev pub` in this copy of upstream, line 42
  of `Opening.antt` at commit 3237c149; no change was needed or made.)
* **Which libraries that check mounts.** `rattle/bootstrap/proof/antt-project.json` mounts
  35 libraries directly, twelve of them through `rattle/build/mounts/` (`assembler`,
  `assembler_theory`, `base`, `limits`, `link`, `linux`, `object`, `runtime`,
  `runtime_theory`, `x64_refinement`, `x86_processor`, and `listing`), which upstream's
  build makes and which point back into the source tree. With what those mount in turn it
  is 68 libraries. The nine patched files outside `bootstrap/proof/src` belong to
  `Rattle.runtime_theory` (`compiler/backend/runtime/theory/…`, 8 files) and
  `Rattle.assembler_theory` (`compiler/backend/x86/assembler/theory/lemmas/Chip.antt`); in
  this copy both are mounted by the bootstrap proof and were checked (58 and 13 modules of
  their own). A copy of upstream without a populated `rattle/build/mounts/` will not see
  them. The list of all 68 with module counts can be read from the check's output.
* The shared library is `../neutral/` (`RattleNeutral`); its `SHA256SUMS` is unchanged.
* The round-6 files (`neutral-follows.patch`, `neutral-follows.repathed.patch`,
  `executes-threaded.patch`) are still there, unchanged, beside the new ones.

## Layout

| folder | project name | what it holds |
|---|---|---|
| `model/` | PPC64 | the processor model: `Core` (registers, CR, XER, LR, CTR, CIA, memory bytes), `Insn`, `Decode`, `Exec`, `Memory`, `Machine` (fetch from memory, `step`, `steps`, outcomes `done`, `system_call`, `fault`, `stuck`), `Replay` (the check used against the trace corpus) |
| `compiler/` | PPC64Compiler | `Encode`, `Valid`, the expression language `Expr` and its compiler `Compile` |
| `proof/` | PPC64Proof | `Decoding` (decode after encode), `Loaded` (`Text`, `Is`, `Lies`, `HasCode`, `Linked`), `Follows` (`fetches`, `executes`), `Forms` (every branch, load and store form), `Safe` (never stuck), `Runs`, `Code`, `Theorem` |
| `words/` | PPC64Words | the first, restated word and command language (`Words`, `Meaning`), its compiler (`P64`), and the proof (`Reaches`, `Pieces`, `Jumps`, `WordRuns`, `CommandRuns`, `Program`). Kept as the earlier stage; `rattle64/` supersedes it and reuses its `Reaches`, `Pieces`, `Jumps` and `P64.either` |
| `rattle64/` | PPC64Rattle | the compiler from **Rattle's own** `RattleMini.Words` to POWER (`R64`), proved against **Rattle's own** `value`, `after`, `CanCompute`, `CanRun` of `RattleMiniProof.Machine.Meaning` (`Bridge`, `Counts`, `Tails`, `Ops`, `WordRuns`, `CommandRuns`), loops (`Loops`: the loop rule and the three byte loops; `Blocks`: what the loops leave in memory is Rattle's `written`; `Moves`; `Protect`), the Linux system call convention (`Linux`), linked programs (`Program`), and the result in upstream's terms (`Neutral`: the sibling's target-neutral statement, copied; `Target`: the POWER processor as Rattle's `Processor`; `Performs`; `Elfv2`: the calling convention; `Avoiding`; `Calls`: `bl`, `blr`, the function's first and last instructions; `Function`: upstream's `Implements` for a function with a body; `Example`) |
| `patches/` | | `REJECTED-running-abbrev.patch`: a diff against upstream's `assembler/specs/Running.antt` that was tried and rejected. `neutral-owed/upstream-invariant.patch`: a diff against upstream's `bootstrap/proof/src/Invariant.antt` that checks, and `neutral-owed/Owed.antt`, a theorem for a copy of upstream with that diff applied. `neutral-follows/`: the sibling's `neutral-follows.patch` (unchanged) and the same with paths under `compiler/` (`neutral-follows.repathed.patch`); `executes-threaded.patch` (48 upstream files); `PowerChip.antt` and `PowerSimple.antt`, for a copy of upstream with the patches applied |
| `tools/` | | `replay.py`, `model_mutants.sh` (corpus replay), `mkelf.py`, `hwtest.py`, `wordtest.py`, `steptest.py`, `step_mutants.sh`, `rattletest.py`, `rattle_mutants.sh` (programs for the real machine), `gen_demo.py` (the demonstration program), `gen_call.py` (programs that call the function of `Function.antt`), `call_mutants.sh` (seven wrong variants of `Calls.antt`), `thread_executes.py` with its table `executes_hand.py` and the driver `make_executes_patch.sh` (they produce `executes-threaded.patch`) |
| `demo/` | | `demo.elf`, `demo-other.elf` (static ppc64le programs), `demo-table.txt` (which bytes come from where), `demo-talos.txt` (their run on the POWER9); `call-12345.elf`, `call-777.elf`, `call-table.txt`, `call-talos.txt` (the same for a called function) |
| `results/` | | outputs of the runs reported below, and `SOURCES.sha256` of the checked files |

Added in round 8: `rattle64/src/Table.antt`; `patches/neutral-follows/PowerOwed.antt` and
`public-helpers.RunsX86.patch`; `patches/page-size-experiment/` (an experiment's diff, not a
patch to build on); `tools/make_pub.sh`, `callcost.py`, `addrprobe.py`. `patches/neutral-owed/`
is retired (see "Round 8", 1).

## How to check

    M=/path/to/build/rattle-ppc64-model
    export ANTT_CACHE_DIR=$M/cache
    for d in model compiler proof words; do (cd $d && $M/bin/antt check --no-cache -j 4 --process-memory 12GiB .); done
    for d in model compiler proof words; do (cd $d && $M/bin/antt report .); done
    export ANTT_CACHE_DIR=$M/cache-upstream
    (cd rattle64 && $M/bin/antt check --no-cache -j 4 --process-memory 12GiB . && $M/bin/antt report .)

The project files mount `std` and `native` from `$M/upstream/antt/lib`, and `rattle64` mounts
Rattle's libraries from `$M/upstream/rattle` by absolute path, and `RattleNeutral` from
`$M/neutral-unpatched` (made by `../neutral/tools/instantiate.sh $M/upstream/rattle
$M/neutral-unpatched`). Checking `rattle64` checks all of upstream's bootstrap proof with it
(74 libraries together, counting this one).

The outcome of the last run on the files listed in `results/SOURCES.sha256` is in
`results/antt-check-*.txt`. Last run (round 10, 2026-12-19, all with `--no-cache`, all exit 0):
model 130 modules, 3,732 declarations; compiler 135, 3,761; proof 145, 3,827; words 155, 3,913;
rattle64 2,821 modules, 52,204 declarations, each with 0 not admitted.
On the patched scratch copies (`results/patch-neutral-follows.txt`, `--no-cache`, exit 0 each):
upstream's bootstrap proof with the sibling's patch and `executes-threaded.patch`, 2,755 modules,
51,459 declarations; the same with `upstream-invariant.patch`, 51,464; rattle64 with `Owed`,
`PowerChip`, `PowerSimple` on the latter, 2,817 modules, 52,141 declarations. Those three
are the round-6 runs and were **not** repeated in round 7; the round-7 runs on the renamed
and pruned patches are in `results/patch-runsx86.txt` (see "Round 7").

## What is proved (checked by AnTT, no admitted steps)

Model, encoder, first compilers (`model/`, `compiler/`, `proof/`, `words/`):

1. `PPC64Proof.Decoding.encode_decodes`: for every instruction that `valid` accepts,
   decoding its encoding gives the instruction back. `Small.encode_small`: the encoding is
   below 2^32.
2. `PPC64Proof.Follows.fetches` and `executes`: if the four bytes of an instruction lie in
   memory at CIA and may be run, one `step` is that instruction; if it also stays in the
   instruction set, its accesses fit and are allowed, the step is `done` with the state that
   `execute` gives and CIA at `destination`.
3. `PPC64Proof.Forms`: `branch_executes`, `branch_cond_executes`, `branch_lr_executes`,
   `branch_ctr_executes` (any BO, BI, AA, LK: one `step` is `done`, with LR linked if LK and
   CIA at the stated destination, CTR counted down where BO says so), `load_executes` and
   `store_executes` (any base register, base register 0 included, and any displacement,
   given that the bytes at `effective ra d s` fit below 2^64 and are readable or writable).
4. `PPC64Proof.Safe.never_stuck`, `never_faults`, `goes_on_before`: if `steps n s ≡ done t`,
   then for every k ≤ n the outcome of `steps k s` is not `stuck`, is not `fault`, and is
   `done`.
5. `PPC64Proof.Theorem.compile_computes`, `compile_steps` (the one-variable expression
   compiler), `PPC64Words.WordRuns.word_runs`, `PPC64Words.CommandRuns.command_runs`,
   `PPC64Words.Program.program_finishes` (the restated subset language).

Against Rattle's own definitions (`rattle64/`). `Word`, `Command`, `Unary`, `Binary`, `Item`,
`Places` are `RattleMini.Words` and `RattleMini.Item`; `Frame`, `value`, `after`, `AllIn`,
`CanCompute`, `CanRun`, `CanApply`, `apply`, `apply_unary` are
`RattleMiniProof.Machine.Meaning`; `Fits` is `RattleMiniProof.Machine.Scene.Fits`; all
mounted as they stand in the copy of upstream, none restated.

6. `PPC64Rattle.WordRuns.word_runs`: for a word `w` with `Plain w`, a register r with
   0 < r and `r + height w ≤ 13`, fewer than 2^22 instructions, the code
   `word_code frame.places w r` lying at CIA in a text that is in memory and may be run,
   registers 31, 30 and 13 holding the frame pointer, the image address and the thread
   pointer (`IsAt`), `Fits frame`, `Bounded rights`, and Rattle's
   `CanCompute frame (seen rights) s.bytes w`: the processor reaches, in some number of
   `steps` that are all `done`, a state where register r holds Rattle's
   `value frame s.bytes w`; registers below r and from `r + height w` up, LR, CTR and memory
   are as before; CIA is at the end of the code.
7. `PPC64Rattle.CommandRuns.command_runs`: the same for a command `c` with `PlainCommand c`,
   `registers c ≤ 10`, in a text that may not be written (`Protected`), under Rattle's
   `CanRun frame (seen rights) s.bytes c`, in a memory whose every byte is below 256
   (`Small s.bytes`, see below): the final memory is Rattle's `after frame c s.bytes`, and
   the text is still in memory.
8. `PPC64Rattle.Program.program_finishes`: for a `Linked` program whose text is the code of
   `c` from `l.start` to `l.end`: from a state at `l.start`, `count` steps end `done` at
   `l.end` with memory `after frame c s.bytes`, and for every k ≤ count the outcome of
   `steps k s` is `done`, not `stuck`, not `fault`.
9. `PPC64Rattle.Program.program_exits`: for the code `exit_code places c status` (the
   command, then register 0 := 234, register 3 := status, `sc`): `count` steps end `done` at
   the `sc`; the next `step` is `system_call 0 last` with `last.gpr 0 ≡ 234`,
   `last.gpr 3 ≡ status % 2^64` and memory `after frame c s.bytes`; and for every `Kernel`
   (see below) `ending kernel (step …) ≡ some (status % 256)`.

Loops (`rattle64/src/Loops.antt`, `Blocks.antt`, `Moves.antt`):

10. `Loops.loop_rule`: for a family `Inv n` of state predicates, if every state with `Inv 0`
    reaches (in `steps` that are all `done`) a state with `Post`, and every state with
    `Inv (suc n)` reaches one with `Inv n`, then every state with `Inv n` reaches one with
    `Post`. It is an induction on n; what makes it a rule about the machine is `Ends`, the
    record "the processor reaches a state where this holds".
11. `Loops.fill_runs`, `copy_runs`, `back_runs`: the three counted loops (register 5 counts
    down; 7, 9 and 9 instructions) from a state at their start reach their end with memory
    `filled`, `forward` (lowest byte first) or `backward` (highest byte first), which are
    defined by recursion on the count as one byte store after another.
12. `Blocks.filled_written`, `forward_down`, `forward_apart`, `backward_up`,
    `forward_spread`: those memories are, address by address, Rattle's `written` with the
    bytes that Rattle's `after` names: for a fill; for a forward copy when the source is not
    below the target or the two blocks are apart; for a backward copy when the source is not
    above the target; and for a forward copy from `to` to `to + size`, which is `spread`.
13. `Moves.move_runs`: the code of `move_bytes` (an unsigned comparison of the two
    addresses, then the backward or the forward loop) leaves `written to count (λ i. bytes
    (from + i))`, whichever way the blocks overlap.
14. `command_runs` (item 7) now has the cases `fill_bytes`, `copy`, `move_bytes`, `spread`.

In upstream's terms (`rattle64/src/Target.antt`, `Performs.antt`; see "In upstream's terms"):

15. `Target.step_grows`, `Target.many_steps`: see "In upstream's terms".
16. `Performs.command_performs`: the target-neutral `Performs` of `Neutral.antt` for the
    processor `power p abi`, for every command whose words fit the ten working registers.

The rest of the word language (`Compare.antt`, `LongDivision.antt`, `Divide.antt`):

17. `Compare.compare_went`: the code of `compare_bytes` leaves Rattle's
    `compared count x y bytes` in the word's register, given that both runs of `count`
    bytes are readable and below 2^64 and that memory is `Small`. The loop goes from the last
    pair of bytes to the first and keeps, in a register, the answer for the pairs seen so
    far; a pair that differs overwrites it (`cmpld`, two `isel`). It does not leave early:
    every round is the same, and upstream's `CanCompute` makes all `count` bytes of both
    runs readable, so reading them all is allowed.
18. `LongDivision` (imports nothing of any processor): `Dividing N D n W R`, the invariant
    of shift-and-subtract division with n rounds left; `divide_first` (it holds for 128
    rounds with W = N, R = 0 when N < 2^128 and 0 < D), `divides_on` (one round keeps it),
    `divided` (with no round left, W = N / D and R = N % D).
19. `Divide.long_went`: 3 instructions of set-up, a loop of 128 rounds of 15 instructions
    (`addc`/`adde` shift the 256 digits of remainder and number left by one; `subfc`/`subfe`
    take the divisor from the remainder; `mulld` by the 0-or-1 borrow, `addc`/`adde` add it
    back), and a move. From registers r to r + 3 holding a, b, c, d below 2^64 with
    `0 < c + 2^64 * d`, the state reached has `N / D % 2^64`, `N / D / 2^64`, `N % D % 2^64`,
    `N % D / 2^64` in registers r, r + 1, r + 4, r + 5 for N = a + 2^64 b, D = c + 2^64 d,
    and the word's register then holds the half asked for. No model extension was needed.
    Until round 5 each round had two more instructions, which kept the digit shifted out of
    the top of the remainder. That digit is always 0, and they are gone: `LongDivision.
    remainder_low` proves that before a round's shift the remainder is below 2^127 when the
    number is below 2^128, and the loop's invariant (`Looping.whole`) carries that bound.
20. `WordRuns.word_runs` has every `Word` constructor; it now takes `Small s.bytes` (for
    `compare_bytes`). `CommandRuns.command_runs` is unchanged in statement.
21. `Program.program_exits_with`: as `program_exits`, with the status the value that
    Rattle's `value` gives a word in the memory that the command leaves (the word's code
    puts it in register 3 before `li 0, 234; sc`).

A calling convention and one function (`Elfv2.antt`; see "In upstream's terms"):

22. `Elfv2.returns_at_once`: upstream's `Implements (power p (elfv2 image places)) setting id`
    for a function whose code at every entry is the one instruction `blr`, given that in the
    program every call of it returns at once a value of no bytes.

### What of Rattle's language is covered

`Plain` holds of all 12 `Word` constructors: `number`, `below`, `above`, `address_of`,
`thread_pointer`, `load` (all four widths), `unary` (all: `zero_extend` and
`sign_extend_from` at all four widths, `leading_zeros`, `trailing_zeros`, `count_ones`),
`binary` (all 15: `add subtract multiply multiply_high divide remainder and or xor
shift_left shift_right shift_right_signed is_equal is_below is_less`), `choose`,
`compare_bytes`, `long_quotient`, `long_remainder` (both halves of each).
`PlainCommand` holds of all 9 `Command` constructors: `skip`, `then`, `branch`, `store` (all
four widths), `store_long`, `fill_bytes`, `copy`, `move_bytes`, `spread`, given that their
words are `Plain`, and for `copy` that `size < 2^64`, for `spread` that
`size * count < 2^64` (both are numbers in the command, not values at run time).

What still limits a command: `registers command ≤ 10` (a long division needs nine working
registers at its own depth, `compare_bytes` six, so deeply nested ones do not fit), the two
size bounds above, and `Plain` of `address_of` asking nothing but giving zero for an item
that has no place, as upstream's `value` does.

### `Small`: every byte of memory is below 256

Rattle's `load` reads `bytes a % 256`, but its `written` (the meaning of `copy`,
`move_bytes` and `spread`) carries `bytes (from + i)` over as it is. The model's byte load
gives `bytes a % 256`. So the code's result is Rattle's only in a memory whose bytes are
bytes; `word_runs`, `command_runs`, `program_finishes` and `program_exits` take `Small s.bytes` as a
hypothesis (`compare_bytes` compares the bytes as they stand, too), and `Blocks.after_small` proves that every covered command keeps it. Upstream
has the same fact from `IsWellFormed.has_bytes`.

### The code of the block commands

All four put the target address in register 3 and the count in register 5, and run a loop
of byte loads and stores (`lbz`, `stb`, `addi`, `cmpli`, `bc`, `b`); none uses the count
register CTR or a wider store. `fill_bytes`: byte in register 4. `copy`: source in register
4, lowest byte first, which is right because `CanRun` says the blocks are the same or
apart. `move_bytes`: register 6 := (source < target), unsigned; if so both addresses are
moved to the blocks' ends and the bytes go highest first, else lowest first. `spread`: a
forward copy of `size * (count - 1)` bytes from `to` to `to + size`.

### Division by zero

The ISA leaves the result of `divdu` with a zero divisor undefined. Rattle's meaning gives
`a / b` and `a % b` a value for b = 0, but its `CanApply divide b` and
`CanApply remainder b` are `0 < b`, and `CanCompute` of a `binary` word includes `CanApply`.
So the theorems' own hypothesis rules a zero divisor out: the compiled code has no guard,
the proof never reads the model's `quotient_undefined`, and it holds for every `Profile`.
A program whose divisor can be zero does not satisfy `CanCompute`, and nothing is claimed
about it. (`remainder` is `divdu`, `mulld`, `subf` with one more register.)
The same holds of the long divisions: `CanCompute` of `long_quotient` and `long_remainder`
includes `0 < joined c d`, the loop has no guard, and it uses no division instruction.

### The system call convention (`rattle64/src/Linux.antt`)

The model stops at `sc` with outcome `system_call lev s`. `Linux.antt` reads that state as a
`Request` (number in register 0, arguments in registers 3 to 8), gives the kernel's possible
`Answer`s (`gives value`, `fails error`, `ends status`), and defines `resumed`: after a call
that returns, register 3 holds the value or the positive error number, the summary-overflow
digit of CR field 0 is clear or set accordingly, CIA is after the `sc`, and the registers the
convention lets the kernel change (0, 4 to 12, CTR, XER, CR fields 0, 1, 5 to 7) come from
an arbitrary `changed` state (`resumed_gives`, `resumed_fails`).

What is assumed about the kernel is the record `Kernel`: a function `answer : Core → Answer`
with `exit_ends`: when register 0 is 234 it answers `ends (register 3 % 256)`. It is a
hypothesis of `program_exits`, not an axiom, and nothing proves that Linux satisfies it.
Also outside: that the kernel reads the request as `request` says, signals, and everything
else the kernel does to a process.

## What is tested, and how

* Model against real silicon (trace corpus, POWER9): `tools/replay.py` has AnTT evaluate
  the model's step for every record. Seed 1: 70,500 of 70,500 agree (run again after the
  work of this stage, with the same table). Seed 2: 70,499 of 70,499 agree (run again on the final model,
  `results/replay-seed2-power9-rerun.txt`, same table). With the plain
  ISA 3.0 profile instead of the POWER9 one, 183 records disagree, all `mtxer`. Controls:
  records with one result bit flipped are all rejected; 8 one-token changes to the model are
  all detected (9 to 15,368 disagreements each). Every integer instruction that `rattle64`
  emits has its own rows in that table (`results/replay-seed1-power9-rerun.txt`); loads,
  stores, branches and `sc` are not in the corpus.
* Branches, loads and stores on a Talos II (POWER9, pvr 004e 1203), `tools/steptest.py`:
  600 random programs of 1 to 101 instructions with every valid BO of `bc`, `bclr`,
  `bcctr`, the LK and AA forms, `b`/`ba`/`bl`, loops on CTR, and loads and stores with zero,
  positive and negative displacements and with base register 0, some of them into places
  that are not mapped. The model says 503 run to the end and 97 fault; the machine's
  registers (all but r1), LR, CTR, CR, XER and 256 data bytes equal the model's in 503 of
  503, and the fault address, saved registers and data in 97 of 97. Control,
  `tools/step_mutants.sh` on the first 100 programs: of ten one-token changes to the
  model, six make it disagree with the machine (2 to 40 programs), and three make the model
  itself get stuck or run out of steps where the machine ran on. The tenth (LR set to CIA,
  which makes the model loop) was run on all 600 programs with the model's step bound at
  300 in place of 4000 (`STEPTEST_BOUND`): the unchanged model with that bound still agrees
  with the machine in 503 of 503 and 97 of 97, and the changed model runs out of steps in
  256 programs that the machine and the unchanged model finish. That is detection in the
  weaker sense, the model failing by itself (`results/step-mutants-seed1.txt`).
* Expression compiler on the same machine: 400 programs, 4 runs each, 1600 of 1600.
* First word compiler on the same machine: 400 of 400 final memory images equal `after`.
* Compiler for Rattle's language on the same machine, `tools/rattletest.py`: 500 random
  commands (0 to 472 instructions) over every covered constructor and operation; 500 of 500
  final memory images equal AnTT's evaluation of Rattle's `after`, which in turn equals a
  separate Python evaluator in 500 of 500; and 500 of 500 `exit_code` programs end with exit
  status `status % 256`. Counts per operation and per instruction form are in
  `results/rattletest-seed1-made.txt`. Control, `tools/rattle_mutants.sh`: six one-token
  changes to the compiler, each compiled and run on the same machine, are all detected (6 to
  152 commands differ, or 497 exit statuses; `results/rattle-mutants-seed1.txt`). The exit
  test sees only the status: it cannot tell `exit_group` from `exit`.
* Block commands on the same machine (`results/rattletest-seed2-blocks-made.txt`,
  `-talos.txt`): 500 random commands (seed 2, 0 to 496 instructions), in which the Python
  evaluator counted 80 `fill_bytes`, 81 `copy`, 73 `move_bytes` and 73 `spread` done (13,
  17 and 13 of them with count 0; 18 copies onto the same place; of the moves 22 up and 15
  down between overlapping blocks, 2 onto the same place, 21 between blocks apart). 500 of
  500 final memory images equal AnTT's `after`, 500 of 500 equal the Python evaluator,
  500 of 500 exit statuses. Control: six one-token changes to the loop code (the byte
  stored by the fill; the source step of the copy; the direction test of `move_bytes`
  reversed; the count of `spread`; the place of the backward store; the distance of the fill
  loop's branch back), each compiled and run on the same machine, are all detected (33 to 106 commands
  differ; `results/rattle-mutants-seed2-blocks.txt`). The memory of a test program has
  bytes below 256 by construction, so the tests say nothing about `Small` being needed.
* `compare_bytes` on the same machine (`results/rattletest-seed3-compare-made.txt`,
  `-talos.txt`): 500 random commands (seed 3, 0 to 941 instructions) with 174 comparisons
  done: 42 equal, 9 of no bytes, 62 below and 61 above, differing at the first, an inner or
  the last byte. 500 of 500 final memory images equal AnTT's `after`, 500 of 500 the Python
  evaluator, 500 of 500 exit statuses. Control: five one-token changes to the comparison's
  code, each compiled and run on the same machine, are all detected (45 to 91 commands
  differ; `results/rattle-mutants-seed3-compare.txt`).
* Long division on the same machine (`results/rattletest-seed4-long-made.txt`, `-talos.txt`):
  600 random commands (seed 4, 0 to 630 instructions) with 141 long divisions done (quotient
  and remainder, low and high half; divisors below 2^64, from 2^64, and from 2^127; numbers
  below the divisor and from 2^127) and 168 comparisons. 600 of 600 final memory images
  equal AnTT's `after`, 600 of 600 the Python evaluator, 600 of 600 exit statuses. Control:
  eight one-token changes to the division's code (`results/rattle-mutants-seed4-long.txt`).
  Seven are detected (34 to 103 commands differ). The eighth (mutant 19) is not, and cannot
  be: it changes only the two instructions that round 5 removed, so the changed code computes
  the same results. That run is of the round-4 code. After the removal the test and the
  mutants were run again on the same machine with the same seed
  (`results/rattletest-seed4-long2-made.txt`, `-talos.txt`, `rattle-mutants-seed4-long2.txt`):
  600 of 600 memory images equal AnTT's `after`, 600 of 600 the Python evaluator, 600 of 600
  exit statuses; mutant 19 is now a change to a live instruction (the second `mulld` takes
  the low instead of the high half of the divisor), and all eight are detected (34 to 104
  commands differ). Two of the eight were first written with a constructor that the file does
  not import, so the changed compiler did not check and made no programs; the file keeps
  those lines, and the corrected forms were run after.
  The final sources were changed after this run (the neutral statement, the division's
  arithmetic moved to its own file, two theorems added); the programs were made again from
  the final sources with the same seed and are the same, word for word
  (`results/rattletest-seed4-long-same.txt`).
* The demonstration (`demo/`, `tools/gen_demo.py`): one command with `fill_bytes`, `copy`,
  `store`, `long_quotient`, `compare_bytes` and `choose`, then a word (`remainder` of a
  `load`) into register 3, then `exit_group`. AnTT's evaluation of Rattle's `value` and
  `after` gives status 186 for the file's data and 100 for the same code over other data
  (`demo-other.elf`); on the POWER9 the two programs end with 186 and 100
  (`demo/demo-talos.txt`). Of the 33,024 bytes of `demo.elf`, 688 are instruction words from
  the compiler, about which `program_exits_with` speaks; the ELF header, two program
  headers, six instruction words that set registers 31, 30 and 13, the padding and the 256
  bytes of data are written by hand and nothing is proved of them (`demo/demo-table.txt`).
  Both segments have alignment 0x10000 and addresses that are multiples of it, which the
  machine's 64 KiB pages need. Not checked by AnTT for this program: the theorem's
  hypotheses about the process (which addresses may be read and written, that the text is
  not writable, that the kernel maps the file as the headers say).
* QEMU user mode was used as a smoke test before each hardware run. It is not evidence.

## What is trusted or assumed

* The AnTT kernel and its native natural-number operations.
* Upstream's libraries that `rattle64` mounts are checked together with it. AnTT notes that
  libraries outside Rattle's own rest on `Prim.Axiom.ac`/`lem`; see the hand-back report for
  what `antt report` says of this project's modules.
* The model itself. It is hand-written from the ISA (PROVENANCE.md). Its integer
  instructions are validated by the corpus, its branches, loads and stores by the step
  test. The model has no interrupts, no floating point or vector state, no privileged state.
* `IsStart.has_save_words` and `IsStart.kept_are_words` of `Elfv2.antt`: this project's
  statement of what every caller provides (see "The calling convention and a first
  function").
* The theorems' hypotheses: the code is in memory and executable, the text is not writable
  (`Protected`), every byte of memory is below 256 (`Small`), `IsAt`, Rattle's `Fits frame` and `CanCompute`/`CanRun`, and `Bounded
  rights`: every readable or writable address is below 2^64. Rattle's `AllIn` is stated per
  address and does not by itself keep an access from going around the top of the address
  space; `Bounded` is what this model needs in addition. The test programs get all this from
  the kernel's page protections; that the kernel gives exactly this is not proved.
* `Kernel` (above), for the last line of `program_exits` only.
* Start-up code of the test programs, the code that writes results out, the ELF file
  layout, the Linux kernel, and the Python tools that compare outputs are outside every
  theorem.

## In upstream's terms

Upstream states its theorem about a command (`Performs`, `command_runs` in
`bootstrap/proof/src/Machine/Commands/Theorem.antt`) in continuation style: the goal of
Rattle's simulation (`Reaches` of `RattleFunction.Simulation`, over a `Processor` of
`RattleFunction.Processor`) is reached from the code's start if it is reached from its end.
`Reaches`, `State`, `Processor`, `Setting`, `Image`, `Rights`, `Cpu`, `IsWellFormed` do not
mention x86 and are used here as they stand. What upstream puts between them and the code
is x86-specific:

| upstream (file, lines) | what is x86 in it |
|---|---|
| `assembler/specs/Follows.antt` 57–65 `Chip` | fields `register : Registers → Register → ℕ`, `xmm`, `wide`, `HasFlags` |
| `assembler/specs/Follows.antt` 77–105 `Shows`, `Follows` | x86 `Core`, `Instruction`, `execute`, `Is` |
| `assembler/specs/Running.antt` 29–44 `Abi (chip : Chip)` | only through `chip.Registers` |
| `assembler/specs/Running.antt` 61–66 `Runner` | `chip`, `follows : Follows chip` |
| `assembler/specs/Running.antt` 73–84 `World`, `Goal` | only through the `Runner` they are indexed by |
| `assembler/specs/Running.antt` 126–133 `From` | `Shows runner.chip registers pc s` with an x86 `Core` |
| `bootstrap/proof/src/Machine/Processor.antt` 24–43 `Station` | `stack` is `rsp`; temporaries on the stack (`IsAside`, `temporary_bytes`) |
| same file 46–61 `IsAt`, `is_saved` | `Rbp`, `R14`, `Rsp`, x86 register names; image address loaded from the frame |
| `bootstrap/proof/src/Machine/Placed.antt` 29–31 `At` | `Code` is sized x86 pieces, `bytes_of` |
| `bootstrap/proof/src/Machine/X64/Runs.antt` 68–70 `Runs` | `past code from` in bytes of x86 code |
| `bootstrap/proof/src/Machine/Commands/Ending.antt` 87–88 `Ends` | through `IsAt`, `KeepsSaved` |
| `bootstrap/proof/src/Machine/Commands/Theorem.antt` 56–63 `Performs`, 276 `command_runs` | through all of the above |
| `bootstrap/proof/src/Machine/Scene.antt` 17–22 `Fits` | `2 ^ 47`, `2 ^ 31` (used here as it stands; stronger than POWER needs) |
| `refinement/function/src/Agreement.antt` 97 `IsWellFormed.is_mapped` | `x86_64.page_size`, `2 ^ 47` in an otherwise neutral record (used as it stands) |

### The neutral statement

The target-neutral generalisation used here is not this project's: it is the A64 sibling's
`Neutral.antt` (`a64-model/src/Proc/Neutral.antt`), copied
unchanged, since round 7 into the shared library `../neutral/src/Neutral.antt`
(`RattleNeutral.Neutral`), so that both targets prove the same statement
(sha256 202125c3…5bdbc8 on 2026-12-19; the sibling changed its shape since the last round,
and this copy and the proof below follow the new one). It defines a record
`Backend processor` (`Code`, `code`, `Placed`, `past`, `Suits`, `IsAt`, `KeepsSaved`) and

    Performs frame rights command =
        (Goal : State processor → Type 0) (now : State processor) (bytes : ℕ → ℕ)
        → CanRun frame rights bytes command
        → backend.Suits setting frame rights now
        → backend.Placed setting.image (backend.code frame.places command) (pc of now)
        → backend.IsAt setting frame bytes now.cpu
        → ((cpu) (steps instructions) → backend.IsAt setting frame (after frame command bytes) cpu
            → backend.KeepsSaved now.cpu cpu → pc of cpu ≡ backend.past …
            → now.steps ≤ steps → now.instructions ≤ instructions
            → Reaches processor setting Goal (record now { cpu = cpu; steps = steps; instructions = instructions }))
        → Reaches processor setting Goal now

Is it a true generalisation of upstream's statement? The sibling's
`a64-model/src/Proc/FromX86.antt` proves `x86_performs`: upstream's own `command_runs`
gives this `Performs` for a backend made of upstream's own x86 definitions (`Suits` is
upstream's `Station` for the state, with its frame, rights and stack pointer). That file
was not redone here. It was checked in this tree against this copy of `Neutral.antt` (a
temporary copy with one import line renamed, removed afterwards): 3 declarations admitted,
exit 0, with the cache. No objection to it, with two remarks: the direction proved is
upstream ⇒ neutral only, and its `Suits` asks for a whole `Station`, so the neutral
statement for x86 is exactly as strong as upstream's and no stronger.

### The POWER instance (`Target.antt`, `Performs.antt`)

* `Target.power p abi : Processor`. Registers are a model state; `Step` is the model's
  `step` with the rights `allowed_by image rights` (executable = the image's code range);
  `MayRun` is `OnImage image cpu` and "the model's step is `done`". `OnImage` says that the
  four addresses at the program counter are in `image.code` and that memory holds there
  whatever the image holds there. Because `Reaches.by_instruction` demands `MayRun` of
  every state from which an instruction runs, every intermediate state of a proved run
  has `OnImage`, not only the last. `p` is one profile: the implementation-defined results
  are those of one fixed machine. `abi` (`Passes`, `Returns`, `frame_top`, `is_lent`,
  `cache`) is a parameter of these files; `Elfv2.antt` gives it a POWER value (below).
* `Target.step_grows`: a model step that is `done` under some rights is the same step
  under more. `Target.many_steps`: n model steps, all `done`, under rights within the
  state's, carry `Reaches` back from the last state to the first, with `OnImage` and
  Rattle's `IsValid` assumed afresh (`assumes`) at each.
* `Performs.backend p abi : Backend (power p abi)`: `Code` is a list of instructions;
  `code = command_code`; `Placed image code from` is `len code < 2 ^ 22` and
  `Lies (code_of image) from code`; `past code from = from + 4 * len code`;
  `Suits setting frame rights now` is `Suited`: `Fits frame`, the command's rights within
  what Rattle gives a plain instruction in `now` (reads and writes), and
  `Avoids setting.image rights`; `IsAt setting frame bytes cpu` is `cpu.bytes ≡ bytes` and
  registers 31, 13, 30 holding the frame; `KeepsSaved` is `Kept`: registers below 3 and
  from 13 up, LR and CTR.
* The theorem, as checked:

      command_performs : (frame : Frame) (rights : Meaning.Rights) (command : Command)
          → PlainCommand command
          → registers command ≤ 10
          → Performs (power p abi) setting (backend p abi) frame rights command

  for every profile `p`, `abi` and `setting` (module parameters). The source-step count is
  passed on unchanged.

Where the neutral statement does not fit POWER as it stands, and what was done instead of
changing it:

* **`Avoids setting.image rights`** (no address where the image's code has a byte is in
  `rights.may_write`) is no longer an outer hypothesis: it is one clause of the backend's
  `Suits`, as the sibling's backend has a clause of the same meaning. The model fetches
  from memory, as the machine does, and this project's proof of a command keeps the code in
  memory by never storing to it; upstream's x86 processor fetches from the image and does
  not need the clause.
  Can it be derived instead of asked? Not from what upstream keeps at this level.
  `no_writable_code` (`compiler/backend/link/specs/Loading.antt` 34, proved in
  `link/lemmas/Mapping.antt` 73) is a fact about an ELF file's segments, in the linker's
  libraries; nothing connects it to a `Setting`'s `image` or to `plain_rights`. At the level
  of `State`, what a plain instruction may write is `is_writable` of
  `RattleFunction.Operations` 73: private stack, or a byte of a block that a write in
  `touched` covers. `IsWellFormed.image_is_apart` rules out the first for an address of the
  image and says that no *writable* block holds it; but neither `IsWellFormed` nor `IsValid`
  says that the writes in `touched` lie in writable blocks. So `Avoids` would follow from
  `Within` and `IsValid` together with that one fact about `touched` ("no write was made to
  a constant block"), which Rattle's memory model surely makes true of any run but which no
  record available to a backend states. Nothing here proves it.
* **`Small`** is not a hypothesis of `command_performs` at all: it is `IsWellFormed.has_bytes`,
  which `Reaches.assumes` gives in every state. It remains a hypothesis only of the
  theorems that do not go through Rattle's simulation (`command_runs`, `program_exits`).
* **`PlainCommand command` and `registers command ≤ 10`** are outer hypotheses too: `PlainCommand`
  now only asks the two size bounds of `copy` and `spread`; the other is the ten working
  registers. For a command outside them nothing is claimed.
* The code-length bound is inside `Placed`, which is the backend's to define.
* `IsAt` has no clause for temporaries: there are none in memory.
* An instruction with an atomic access may never run on `power p abi`, so `by_cache` and
  `by_atomic` cannot be used with it (the sibling's instance has the same limit).

### The calling convention and a first function (`Elfv2.antt`)

`elfv2 image places : Abi` gives the rest of the `Processor`: arguments in registers 3 to
10 and the result in register 3, each a value of at most 8 bytes held as upstream's
`Convention.Holds` says; LR the return address, a multiple of 4; register 1 the stack
pointer, a multiple of 16, the same after the call, with 512 bytes of stack below it;
registers 14 to 31 kept, and registers 2 and 13 too (register 2 is never used by
self-contained code; register 13 is the thread pointer, which is where the compiler of
`R64` expects the frame's thread). `frame_top` is the stack pointer, and `is_lent` is the
two doublewords at 8 and 16 above it, the convention's places for CR and LR in the caller's
frame. All tables are constants (upstream's `no_cache`). Registers 30 and 31 are kept
registers that the compiler of `R64` uses for the image and the frame, so a function made
of its commands must save and set them. Not in the convention as stated here: more than
eight arguments, values in memory, floating point and vectors, CR fields 2 to 4, register
12 at a global entry.

The function proved:

    returns_at_once : (id : FunctionId) (result : Value)
        → IsEmpty setting result
        → ((site : CallSite) → site.callee.id ≡ id
            → resumed (enter (program_in setting) (call site.callee site.arguments site.result_type)) site.callers
              ≡ at_node (ret result) site.callers)
        → ((site : CallSite) (address : ℕ) → site.callee.id ≡ id
            → setting.image.entry (routine_of site) ≡ some address
            → Lies (code_of setting.image) address (blr ∷ []))
        → Implements (power p (elfv2 image places)) setting id

The conclusion is upstream's `Implements` of `RattleFunction.Function`, word for word, for
the POWER processor of `Target.antt` with this convention: for every call site and every
state that upstream's `IsEntry` accepts, a `Simulation` to `IsExit`. The proof runs the one
instruction through `Reaches.by_instruction` (so `OnImage` and upstream's `IsValid` are
used, not assumed away) and shows upstream's `IsReturn`: in sync, `Returns` (the program
counter is the LR of the start, registers kept), memory `MayBecome` itself, tables
unchanged.

What it is not. It is the smallest function there is: MIR does nothing and the code does
nothing. Two of its three hypotheses are assumed, not derived: that the program's function
returns at once (no MIR program is given for which this is shown), and that the linker put
`blr` at its entries. The third, `IsEmpty`, is proved for the unit value
(`unit_is_empty`: upstream's `unit_layout` has size 0), and `returns_unit` is the theorem
with that hypothesis gone. For any other value `IsEmpty` is false or unproved.

Round 5 changed `IsStart` (what `Passes` asks of the caller), and both changes are
assumptions about every caller, stated here because they are this project's reading of the
convention and not upstream's: `has_save_words` (the two doublewords at 8 and 16 above the
stack pointer are private stack: in the stack and in no block of the source's memory) and
`kept_are_words` (registers 30 and 31 hold numbers below 2^64 at entry; the model's
registers are natural numbers, and without this a saved and restored register could not be
shown equal to itself).

### Calls and the frame (`Calls.antt`)

Step lemmas for `mflr`, `mtlr`, `std`, `ld`, `bl` (LR becomes the next address, the
program counter the target) and `blr` (the program counter becomes LR; LR and every
register stay), and for memory `load_stored` (reading a doubleword that was just stored
gives it back modulo 2^64) with `stored_below`/`stored_above`.

`prologue image` is `mflr 0; std 0,16(1); std 31,-8(1); std 30,-16(1); addi 31,1,-144;
std 3,0(31)` and the constant load of the image into register 30. `prologue_runs`: from a
state with the code in place, `272 ≤ r1`, `r1 + 24 ≤ 2^64`, and the 272 bytes below r1 and
the 8 bytes at r1 + 16 writable, the state reached (`Entered`) has register 31 = r1 - 144,
register 30 = the image, registers 1 to 29 and LR and CTR as they were, and memory changed
only by those four stores. `epilogue` is `ld 0,16(1); mtlr 0; ld 30,-16(1); ld 31,-8(1);
blr`, and `epilogue_runs` gives the state `Left`: the program counter is the doubleword at
r1 + 16, registers 30 and 31 are the doublewords at r1 - 16 and r1 - 8.

It is a leaf function's frame: the stack pointer is not moved (no `stdu`), and the frame
lies in the bytes below it that the convention protects. Register 13 is used as given: the
convention makes it the thread pointer. A function that calls another needs a frame of its
own and is not covered.

### A function with a body (`Function.antt`)

    function_code image places command word =
        prologue image ++ (command_code places command ++ (word_code places word 3 ++ epilogue))

    implements_one : (id : FunctionId) (command : Command) (word : Word) (answer : CallSite → Value)
        → PlainCommand command → Plain word → registers command ≤ 10 → height word ≤ 10
        → len (command_code places command) < 2^22 → len (word_code places word 3) < 2^22
        → image < 2^64
        → (every placed item's offset is below 2^31 and image + offset below 2^47)
        → (for every call site of id, MIR's call of the function is `ret (answer site)` at once)
        → (at every entry of the routine, `function_code image places command word` lies in the image's code)
        → (for every call site, every encoding `Encodes Describes memory`, every `registers` that
           hold the site's arguments in that encoding from register 3 on (`HasArguments`), and
           stack, thread with 272 ≤ stack < 2^47, thread < 2^64:
             Computes command word stack thread (registers.gpr 3) (answer site))
        → Implements (power p (elfv2 image places)) setting id

The conclusion is upstream's `Implements`, unchanged. The proof is four segments joined in
upstream's `Reaches`: the prologue (`prologue_runs`), then **`command_performs`** for the
command, then `word_runs` for the word into register 3, then the epilogue; then upstream's
`IsReturn` is shown (in sync; `Returns`: the result in register 3, the program counter the
LR of the start, registers 1, 2, 13 and 14 to 31 as at the start; memory `MayBecome`
itself; tables unchanged). The backend's `Suits` (`Fits`, the two inclusions of rights,
`Avoids`) and `IsAt` are established after the prologue from upstream's `IsEntry` and
`IsWellFormed` and the two new fields of `IsStart`, not assumed. So this is the first place
where `command_performs` is used under `Implements`.

`Computes` is the hypothesis that carries the content, for the frame at `stack - 144` whose
first doubleword holds the first argument register and for every `Small` memory with that
doubleword: the command can run and the word can be computed under `frame_rights stack`
(the bytes from stack - 272 up to stack - 16), and the word's value after the command is
the returned value as the convention holds it in a register (`InRegister`).

What it is not, plainly:

* The function's MIR is still "returns `answer` at once": MIR does no memory operation and
  takes no step that the code must match. The command works only in the function's own
  frame, which is private stack that MIR cannot see; that is why memory `MayBecome` itself.
  A command that stores into MIR's memory is outside this theorem. Joining the code's stores
  to MIR's is upstream's `Control` and `Simple` layers (below).
* Until round 6 `Computes` was asked for every doubleword `first`, not for the one the call
  passes; no function whose answer depends on its argument could meet that. It is now asked
  only of a register 3 that holds the site's first argument (and `is_answer` only of
  encodings of upstream's form `Encodes Describes memory`, which is what a state has).
* `answer` is tied to the code by `Computes`. For the command and word of the demonstration
  (square the argument, add 7, remainder by 251) `Example.antt` now proves all of it:
  `example_value` (the word's value after the command is `example_result x`, by Rattle's own
  `value` and `after`), and `example_computes`, where `is_answer` comes from upstream's
  layout of integers (`holds_int` to read the argument out of register 3, `holds_bits` to
  show the result is held as `int u64 …`; both from
  `Rattle.x64_refinement.specs.Lemmas.Values`). Those two lemmas are stated by upstream for
  programs whose `declarations.target` is `x86_64`; `example_computes` and
  `example_implements` carry that as a hypothesis. It is used only for the layout of a
  64-bit integer (eight bytes, low byte first), which is also what ppc64le has, but the
  hypothesis as written names x86, and a POWER target does not exist upstream.
* `example_implements` is `implements_one` for that code, with `Computes` discharged. Its
  remaining hypotheses: the target hypothesis just named; the two code lengths below 2^22;
  `image < 2^64`; the bounds on placed items; every call site of the function has exactly
  one argument, an `int u64`; **MIR's call of the function returns
  `example_answer (first argument)` at once** (still a hypothesis: no MIR body is given
  whose denotation by upstream's `run_body` is shown to be that); and that
  `function_code …` lies in the image's code at the routine's entry.
* That the linker places the code, and the bounds on the image and the items, are hypotheses.
* Only the first argument register is put in the frame. No stack check, no `Routine`
  entries (`overflow`, `panic`), no calls from the body, no atomics.

Test (not proof): `tools/gen_call.py` makes two static programs that `bl` to
`function_code` (73 instruction words from the compiler, evaluated by `antt nf`) with the
argument in register 3 and registers 30 and 31 set to 1000 and 2000, and after the return
add registers 30 and 31 to the result, subtract 3000 and exit with it. Expected statuses are
AnTT's `value` after `after` (115 for 12345, 81 for 777; also (x² + 7) mod 251 in Python).
On the POWER9 (pvr 004e 1203) the exit statuses were 115 and 81 (`demo/call-talos.txt`),
and the same under QEMU user mode first as a smoke test. Eleven words around the call and
the ELF headers are by hand and unproved (`demo/call-table.txt`).

### `Avoids` from one fact (`Avoiding.antt`)

`Avoids setting.image rights` (no byte of the image's code may be written under the
command's rights) is a hypothesis inside `Suits`. `avoids_from` derives it for any rights
within upstream's `plain_rights`, from upstream's `IsWellFormed` and this one fact:

    WritesWritable memory touched =
        (address : ℕ)
        → any (has_byte address) memory ≡ true
        → any (λ it. it.writes && in_range it.location.addresses address) touched ≡ true
        → any (λ block. has_byte address block && block.writable) memory ≡ true

In words: a byte of a block that some access in `touched` wrote lies in a writable block.
With it, a writable address is private stack (not in the image) or in a writable block
(and `IsWellFormed` keeps the image's code out of those). `suited_from` builds all of
`Suits` from it. In `implements_one` it is not needed, because the frame is private stack.

Where upstream has it: only at the threads layer.
`compiler/backend/refinement/threads/src/Proofs/Sharing/Rights.antt` proves `may_store`
and `stored_is_inside` from the field `held_writable` of the sharing invariant (kept in
`Sharing/Start.antt` and `Sharing/Sync.antt`). It is not a field of `IsWellFormed` or
`IsValid`, which are what a backend's proof of a function is given. Upstream's x86 proofs
of commands do not establish it either: x86's `Station` (`Machine/Processor.antt`) has no
clause about the code at all. Why x86 needs none was not traced; this model fetches
instructions from memory, which is why its theorems need the code unwritten. So as a
candidate upstream invariant: add `WritesWritable
now.memory now.touched` (or `held_writable` restated per function) to `IsValid`. Whether
upstream's simulation keeps it at every step was looked at in round 6:

* Checked by AnTT (three lemmas in `Avoiding.antt`): `writes_writable_fresh` (it holds of
  any memory with `touched = []`), `writes_writable_read` (adding an access that does not
  write keeps it), `writes_writable_after` (`touched_after new touched` keeps it when `new`
  does not write). These cover every `Reaches` step that resets `touched` to `[]` and loads.
* By reading only, NOT checked: `touched` grows only in `Reaches.by_memory`; the constructors
  that change memory otherwise reset it to `[]`; `by_instruction`, `by_cache`, `by_step`
  keep both. For `by_memory`, a store needs a live writable block containing the range,
  `allocate_stack` makes a live writable block, `free_stack` kills the block (so the
  premise "the byte is in a block of memory" depends on how `has_byte` treats dead blocks:
  not settled). One edge was found that reading does not close: a store into a writable
  block that is not `is_real` and overlaps a real read-only block. And at a function's
  entry `touched` is not constrained by anything a backend is given, so the fact would
  have to be added to `IsValid` to be usable at all.

So the invariant stays a proposal with open cases, not an established one.

### Upstream's MIR-side pieces, and what a second backend needs of them

Read for this: `bootstrap/proof/src/Invariant.antt` in full; the other files by their
imports and signatures, not line by line.

* Already processor-neutral, used here as they are: `RattleFunction.Function`
  (`Implements`, `IsEntry`, `IsExit`), `RattleFunction.Simulation` (`Simulation` and its
  `Invariant`, `Reaches`, `State processor`, `plain_rights`), `RattleFunction.Agreement`,
  `RattleFunction.Proofs.Frame`/`Blocks`, the MIR denotation (`RattleDenotation`: `run_body`,
  `run_statement`), and the word language with its meaning (`RattleMini.Words`,
  `RattleMiniProof.Machine.Meaning`).
* `Activation` (`Invariant.antt`) is x86-phrased in three ways: its fields `host : Host
  linked` and `start : State (the_processor (runner_of host))` fix the x86 runner; `has_room`
  and everything under `mod _ (this : Activation linked)` read `Rsp`, `Rbp`, `R11`, `R14`,
  `R15` of an x86 `Core` (`frame_pointer`, `stack_pointer`, `the_frame`, `HasRegisters`,
  `IsLaidOut`'s return address and saved `rbp`); and `At` is `From goal (world_at …) pc s`
  of the x86 assembler's `Running`. What is neutral in content inside it: `IsPlanFor`,
  `Heap`, `Scope`, `HasValue`, `IsFrame`, the rights of a command, and `IsOwed` apart from
  its registers.
* `IsDoneBy` (the claim for a statement that compiles to a command) is stated with `Goal
  (runner_of host)`, `Core` and `At`. The `Simple` layer proves it per statement; by its
  imports that layer uses the x86 packages only for `Machine.load`/`Core`, `Loaded.Linked`,
  `Convention.Holds` and the running lemmas, that is, for the types in which `IsDoneBy` is
  stated, not for instructions (`Simple/Memory.antt` alone imports `Instructions`). So the
  `Simple` layer is the part most likely to be reusable once `Activation` takes the
  processor as a parameter.
* The `Control` layer is where instructions are: `Control/Entering/Opening.antt` (the
  prologue), `Entering`, `Returning`, `Calls`, `Routines/Calling`, `Arguments/*`, `Passing`,
  `Running`, `Atomics/*`, `Floats/*` each name x86 registers or instructions. These must be
  written again for POWER (the counterparts of `Calls.antt` here), not generalised.
* `Machine/X64/*` and `Machine/Commands/*` are the x86 proof of the command theorem; their
  counterpart here is `WordRuns`, `CommandRuns`, `Performs`.

### A change to upstream that checks: the neutral part of `IsOwed`

`patches/neutral-owed/upstream-invariant.patch` (91 lines of diff, one file,
`bootstrap/proof/src/Invariant.antt`) adds, outside the `Activation` section,
`is_temporary_below`, `rights_over setting frame stack heap`, `AgreeOutsideBelow` and the
record `IsOwedIn setting frame stack Then command heap bytes` (the image slot, `CanRun`,
and what holds of any memory that agrees with `after` outside the temporaries); it makes
upstream's `is_temporary`, `rights_in` and `AgreeOutside` those definitions at the x86
frame; and it adds `owed_in`: upstream's `IsOwed` gives `IsOwedIn`. Applied to the second
copy of upstream only. Upstream's whole bootstrap proof checks with it, with no other file
changed (`results/patch-neutral-owed.txt`: `--no-cache`, exit 0, 2755 modules, 51,462
declarations, which is upstream's 51,457 and the 5 added).

`patches/neutral-owed/Owed.antt` (checked only against that patched copy, in a copy of
`rattle64/`; it is not part of the `rattle64` project, which mounts the unmodified copy)
proves `owed_is_done`: on `power p abi`, from `IsOwedIn` at the state's memory and
`touched`, `PlainCommand`, `registers command ≤ 10`, `Fits frame`, `IsWellFormed`,
`WritesWritable`, the code placed and `IsAt`, every goal is reached that is reached from
each state after the command's code in which `Then` holds of memory. It is
`command_performs` with `suited_from`. So the obligation that upstream's `Simple` layer
leaves for a command is discharged by the POWER code, given `WritesWritable`.

What the patch does not do: `Activation`, `Ready`, `IsOwed`, `At` and `IsDoneBy` still name
the x86 runner, so no upstream theorem about a statement applies to POWER yet. Making
`Activation` take the processor is the next change, and it is larger: 21 files of the
bootstrap proof name `rights_in`, `is_temporary`, `AgreeOutside` or `the_frame` alone. Not
started.

### A change to upstream that was tried and does not work

`patches/REJECTED-running-abbrev.patch` makes upstream's own `Abi`, `World`, `Goal`
(`assembler/specs/Running.antt`) abbreviations of records without the `Chip`. Applied to a
second copy of upstream (`$M/upstream-patched`, never to the checkout or to `$M/upstream`),
65 of upstream's modules no longer check (430 declarations; 43 message lines say
"undetermined implicits"): upstream's lemmas find the runner from the type `World runner`,
which an abbreviation no longer determines (`results/patch-abbrev-rejected.txt`). So
upstream's `Runner`-indexed records cannot be made neutral by a drop-in change; the
neutral statement above goes around them by speaking of `State processor` directly.

## Round 6: the sibling's `Executes` patch, threaded through upstream

The A64 sibling's `patches/neutral-follows.patch` (master; copied here unchanged as
`patches/neutral-follows/neutral-follows.patch`) moves the field `executes` out of upstream's
record `Follows` into a record `Executes`. With it alone upstream's own proof no longer
checks: exit 1, 51 of 2755 modules with errors, 250 declarations not admitted.

**A POWER chip.** `patches/neutral-follows/PowerChip.antt`: `power_chip : Profile → Chip`
(upstream's `Chip`, with this model's `Core`, fetch and step; upstream's sixteen register
names are read as roles through a table `role`, e.g. `Rax` ↦ r3, `Rsp` ↦ r1, `Rbp` ↦ r31;
a role's value is the register modulo 2^64) and `power_follows : Follows (power_chip p)`
(three facts). `PowerSimple.antt`: `simple_is_done_on_power`, upstream's `simple_is_done`
for an `Activation` whose host's chip is `power_chip p`: every simple statement `IsDoneBy`
its command there. These need only the sibling's patch. `upstream-invariant.patch` of round 5
is not needed for them, does not conflict (all checks below pass with and without it), and
is not subsumed: the sibling's patch frees the chip only, while `the_frame`, `HasRegisters`
and `IsLaidOut` still describe x86's frame; it is needed only for `neutral-owed/Owed.antt`.

**The extended patch.** `patches/neutral-follows/executes-threaded.patch` (48 files: 38 in
`bootstrap/proof`, 9 in `compiler/backend/runtime/theory`, 1 in the assembler's theory;
586 lines added, 539 removed) is to be applied after the sibling's patch. It gives the
evidence `x86 : Executes …` to everything that used `follows.executes`. It is produced by
`tools/thread_executes.py`: 47 replacements from the table `tools/executes_hand.py` (the
runtime theory's records `IsBuilt` and `CanStart` get a field; `x86_follows` is split into
`x86_follows` and `x86_executes`; `Theorem/Backed.antt`; `Control/Atomics/Synchronizing.antt`),
then rounds driven by the checker's own messages (416 insertions of the argument `x86`, 48
module headers, 5 signatures, 35 imports; 66 rounds). `tools/make_executes_patch.sh`
runs it on a fresh scratch copy and cuts the diff. Run three times from fresh copies it gave
the same result; the third, through `make_executes_patch.sh`, gave a patch with the same
hunks as the delivered one.

    upstream copy + sibling's patch + executes-threaded.patch (50 files differ from upstream):
        antt check --no-cache . in rattle/bootstrap/proof: see results/patch-neutral-follows.txt
    the same + upstream-invariant.patch
    rattle64 + Owed + PowerChip + PowerSimple mounted on the latter

What is weak about it: it is mechanical and works by module block, so whole `mod _ … where`
blocks take the parameter and some definitions in them that do not need it (types such as
`IsOpen`, `HoldAll`, `Locates`, `Finds`, and helpers) now take a pointless `x86`; the name
`Executes` collides with `RattleFunction.Simulation.Executes` (one file imports it under
another name); it is not minimal and nobody upstream has seen it. The statement-to-command
files (`Simple.antt` and what it uses) are not touched by it.

**One real MIR function: stalled.** What was done is the code side: `Computes` for the
square-plus-7 example from upstream's integer layout (above, `Example.antt`). What was not
done is replacing "MIR returns the value at once" by upstream's denotation of a MIR body.
Nothing of the following is checked; it is why:

1. The denotation of a real body begins by reserving the frame and receiving the argument
   and ends with a return. Upstream proves those against x86 instructions
   (`Control/Entering`, `Receiving`, `Returning`), not through `Simple`; there is no POWER
   counterpart, and `simple_is_done_on_power` covers only the statements in between.
2. Joining upstream's `IsDoneBy` at a POWER host to this project's code-side theorems fails
   on register width: `Follows.are_words` forces the role view to be the register modulo
   2^64, while `Words.IsAt` here asks `gpr 31` to equal the frame pointer exactly, and
   upstream's `From` quantifies over all register states. Either the model's registers
   become words by type (and every step is re-proved to keep that), or `IsAt` is restated
   modulo 2^64.
3. Upstream's `the_frame`, `HasRegisters`, `IsLaidOut` fix x86's frame (frame pointer =
   entry stack pointer − 8, return address above it). `function_code` here uses
   r31 = r1 − 144 and keeps the return address in LR and at 16(r1). A prologue that mimics
   upstream's shape looks possible but is a redesign of `Calls.antt` and `Function.antt`.
4. A theorem "for an `Activation` at a POWER host" needs the activation built by
   upstream's `activation_of` at `on_power p host`; that was not tried.

**Open design points (opinions, nothing checked).** (a) The sibling's frozen
`slice/src/Joins.antt` (record `Joins`, generic `command_runs`) is the join to instantiate
for POWER; it was read, not instantiated. Its field `is_at` needs this backend's `IsAt` from
upstream's `IsAt` on the core that the registers show, which is point 2 above (register
width); and it imports `A64.Proc.Neutral`, where this project has the identical file as
`PPC64Rattle.Neutral`, so a shared library name is needed. (Both done in round 7.) (b) This model fetches
instructions from memory, which is what costs `Avoids` and the unproved `WritesWritable`;
the sibling now fetches from a code table that is never written. For the join to upstream
(whose `Station` has no clause about code) the recommendation is a code table at the `Chip`
layer for POWER too, with this memory-fetching model kept underneath and one theorem between
them under "the code's bytes are not written"; not done, nothing was switched. (c) Upstream's
function layer is fixed to x86's `mini_abi`. POWER does not fault on stack alignment, so the
`Rsp` role could be r1 itself, but `mini_abi` wants the return address in memory at `Rsp` and
`Rsp % 16 ≡ 8`, both contrary to ELFv2 (r1 % 16 ≡ 0, back chain at 0(r1), return address in
LR); the natural mapping is a separate general register for the role and r1 left to ELFv2,
with `elfv2` kept for the boundary to other code.

**Mutants of the call test.** `tools/call_mutants.sh`, `results/call-mutants.txt`: seven
wrong variants of the prologue, epilogue and save slots of `Calls.antt`. For each, AnTT
rejects the project (exit 1) and the program built from the variant gives exit statuses
on the POWER9 other than 115 and 81.

## Round 7

### 1. The shared library `RattleNeutral` (`../neutral/`)

`Neutral.antt`, `Joins.antt` (the sibling's, with its import and the module path in its
first comment line switched to `RattleNeutral`) and `LongDivision.antt` are now one small
library with its own `README.md`, `SHA256SUMS`, `tools/instantiate.sh` (writes a project
file that mounts one copy of upstream by path) and `tools/check.sh`. All three check on the
unmodified upstream and on the patched copies; none needs the patch
(`../neutral/CHECKED.txt`). `rattle64` imports from it; its private copies are deleted.

### 2. The patch, second pass

See the status section at the top. How it is made: `tools/make_executes_patch.sh UPSTREAM
WORK ANTT OUT RunsX86` runs `tools/thread_executes.py` once to thread the argument (65
rounds of check-and-edit), has `tools/prune_analysis.py` list the public declarations that
do not need it (and what they rest on), and runs the script again from a fresh copy with
that plan: where the checker asks for the argument in a block that the plan names, the
block is cut into consecutive blocks, the kept declarations under the old header and the
rest under the header with `(x86 : RunsX86 …)`; a block inside such a block that has
declarations to keep becomes blocks at the margin under both headers. Names of an earlier
part used in a later part get that part's explicit parameters written after them. Because
a declaration can stop needing `x86` once something it names in another file is kept, the
plan is widened from the result and the second run repeated until nothing is added (2
turns: 46 names, then `Performs` and `continues_in_storage` besides). The driver was run from
fresh; its outputs are the delivered files, byte for byte.

Tried and given up: keeping *every* declaration that does not use `x86` outside, private
helpers included. When it stopped editing it still had 67 errors in 10 files, more than the public-only run
ever had at that point (implicit arguments of local abbreviations such as `x`, `old`, `loop`). The private
ones cannot be named from another module, so they were left.

Not checked: files outside the 68 libraries of the bootstrap proof that may name
`follows.executes`.

### 3. Register width

The cheaper sound option was taken: **`IsAt` restated in the low 64 digits**
(`WordRuns.IsAt`: `s.gpr 31 % 2 ^ 64 ≡ frame.pointer`, and so for 13 and 30). The model is
unchanged (its `model/`, `compiler/`, `proof/`, `words/` files have the sha256 values of
round 6). One instruction of generated code changed to make that sound: the word
`thread_pointer` is now compiled to `addi r,13,0` (which leaves the low 64 digits) in place
of `or r,13,13` (which copied the register as it was). Six proofs that pass the frame facts
on were adjusted. The other option, storing `v % 2 ^ 64` in `set_gpr`, was tried in a
scratch copy and dropped: it breaks `ran_one`, `ran_write`, `ran_join`, `went_write`,
`went_join` and their 44 uses.

Tests after it. The corpus replay was **not** run again: it replays the model, and no
model file changed. The compiler test was run again on the Talos II (POWER9, pvr 004e
1203): `tools/rattletest.py make … --count 500 --seed 1`, 500 commands of 0 to 713
instructions, 444 of them with a `thread_pointer` word; 500 of 500 final memory images
equal AnTT's `after`, 500 of 500 exit statuses are right, 0 of 500 differ from the Python
evaluator (`results/rattletest-seed1-round7-made.txt`, `-talos.txt`). The mutant controls
and the other seeds were not run again. `demo/*.elf` were not regenerated.

`Framed.antt` (new, checks on the unmodified upstream): `framed_code` is `ld r30,-8(r31)`
followed by the command's code; `performs_framed` proves the neutral `Performs` for it
under `FramedAt` (registers 31 and 13 in their low 64 digits, and the image's address **in
the frame's doubleword at `image_depth` below the frame pointer**, which is where
upstream's `IsAt` keeps it) and `FramedSuits` (what `command_performs` asks, and that the
doubleword may be read and the command may not write it). Register 30 is not kept by this
code (`FramedKept`).

`patches/neutral-follows/PowerJoins.antt` (needs the patched upstream; checked on scratch
copy C only): `power_joins`, the POWER instance of the sibling's `Joins`, and from it
`command_runs_power`: upstream's `From goal w from s` for the framed code of one command at
a `Station`, for commands that are `PlainCommand` and need at most 10 registers. Its one
hypothesis that is not upstream's is `Asks`: `Avoids setting.image station.rights`, the
command may not write the bytes of the image's code. On scratch copy C with `PowerChip`,
`PowerSimple`, `PowerJoins`: exit 0, 74 libraries, 2,820 modules, 52,151 declarations
(`results/patch-runsx86.txt`). `PowerChip.antt` changed in one respect: `role` and `view`
are now `unfoldable`.

**Not done in this round:** `run_command` / `run_owed` / `simple_runs` on POWER (they need
the `Seat`, `Call` and `activation_of` of the sibling's shape for `power_chip`, and `Owed`
on the renamed patch; `patches/neutral-owed/` was not rebased onto `RunsX86`); stage 4
(a code table at the `Chip` layer with one bridging theorem; the hypothesis it would
discharge is now exactly `Asks` above); stage 5 (a `mini_abi`-shaped Abi, entering /
receiving / returning for one MIR body). `example_implements` is as it was in round 6.

On `target ≡ x86_64` (read, nothing checked): the native-backend sibling's patch 0001
defines `power64le` as a record equal to `x86_64` in every field but `page_size` (65536
against 4096), so `power64le ≡ x86_64` is false and the hypothesis cannot be discharged
for it. Upstream's bootstrap proof names `x86_64` 149 times in 33 files (and 184 times in
the function layer and semantics); its lemmas would have to be restated over the fields
they use (pointer size and alignment, endianness, `int_max_align`), which is another
threading patch, not a layout lemma. `aarch64` in that patch has all fields equal to
`x86_64`'s, page size included, so for it the equation may hold by `refl`; that was not
tried.

## Round 8

Asked: (1) `run_command`/`run_owed`/`simple_runs` on POWER; (2) stage 4, the code table and
`Asks`; (3) stage 5, an Abi for POWER with its own register in the Rsp role; (4) the
`target ≡ x86_64` problem and the page size; (5) the reruns skipped in round 7. Then, during
the round: the third patch (top of this file), a note on "< 2^64", and where the kernel puts
the stack and mappings on the POWER9.

### What AnTT checked at the end of this round (all `--no-cache`, all exit 0)

| what | where the output is | result |
|---|---|---|
| the five projects on the unmodified upstream | `results/antt-check-*.txt` | model 130 modules / 3,731 declarations; compiler 135 / 3,760; proof 145 / 3,826; words 155 / 3,911; rattle64 (74 libraries) 2,820 / 52,154; 0 not admitted |
| `RattleNeutral` on the unmodified upstream and on the patched copy | `../neutral/CHECKED.txt` | 69 libraries, 2,761 modules; 51,480 and 51,482 declarations; 0 not |
| upstream + pair + `public-helpers`, then + `in-frame-pub` | `results/patch-public-helpers.txt` | 68 libraries, 2,755 modules, 51,459 declarations, 0 not, both times |
| rattle64 + `PowerChip`, `PowerSimple`, `PowerJoins`, `PowerOwed` on that copy | `results/power-on-patched.txt` | 74 libraries, 2,824 modules, 52,176 declarations, 0 not; report verdict `accepted`, `trust.assumed` empty |

No axiom, postulate or hole is in any file of this project or of `../neutral/`.

### 1. `run_command`, `run_owed`, `simple_runs` on POWER: done, with one hypothesis

(**Round 9: that hypothesis cannot be met; these three theorems are empty.** See "Round 9",
item 1.)

`../neutral/src/Seat.antt` and `Owed.antt` are new and target-neutral (no processor named).
The POWER instance is `patches/neutral-follows/PowerOwed.antt`:

    run_command_power, run_owed_power, simple_runs_power

for `this = activation_on (power_chip p) (power_follows p) call`, an upstream `Activation`
whose chip is the POWER model. They are upstream's statements (`Covers`, `Runs`, upstream's
`From` and `At`, upstream's `station_of`) with the POWER compiler's code
(`framed_code`), for a `PlainCommand` with at most 10 registers and code shorter than 2^22
words lying in the image.

**The one hypothesis beyond upstream's own**: `AvoidsCode`, "in every heap, no byte of the
image's code is writable". It is what the model's fetch from memory needs, and it is not
derivable from upstream's `IsValidWorld` (see 2). So this is `run_command` for POWER *under
that hypothesis*, not unconditionally.

`patches/neutral-owed/` is **retired**: it changed upstream's invariant, and the route
above needs no change to upstream beyond the RunsX86 pair. It was not rebased; its files
stay as the record of round 6.

`PowerJoins.antt` changed: `power_joins` is `unfoldable pub`, `saved_same` is `pub`, and the
Rsp role moved to register 25 (see 3).

### 2. Stage 4, the code table: one step bridged; `Asks` NOT discharged

`rattle64/src/Table.antt` (checks on the unmodified upstream): `table_step`, the model's
step with the instruction word read from the image's code table and not from memory;
`table_is_model`, the one-step bridge (if memory holds the table's four bytes at the current
address, `table_step` is `step`); `power_table`, a processor whose `MayRun` and `Step` use the
table, with `same_may_run` and `same_step` relating it to the memory-fetching one on an
image.

Why this does not discharge `Asks`: the multi-step theorems of `proof/`, `words/` and
`rattle64/` are stated over `steps`, which fetches from memory, and carry `HasCode` (bytes in
memory) with `Protected` (code not writable) from step to step. To drop the hypothesis, those
theorems must be restated over the table. Counted: `HasCode` at 15 places in `proof/`, 28 in
`words/`, 104 in `rattle64/`; `step`/`steps` in statements at 19, 9 and 21; `Protected` at
28; the record `Reaches` and its lemmas at about 180 uses. The route: restate the run
theorems over `table_step` with the text as a parameter; recover today's memory-fetch
theorems by one lemma (table steps + code in memory + not writable ⇒ `steps`; it needs "a
step changes bytes only where writable", and only `Store` writes bytes in the model); then
`Asks` is trivial at the table processor. Not done; it is a refactor of all three proof
projects, not a new theorem. The A64 side avoided it by putting the code table in its
model's state from the start.

### 3. Stage 5: decisions and one measurement; the sequences are NOT started

**Decisions**, after reading the A64 README's eighth and ninth rounds:

* Upstream's Rsp role is **register 25** (`PowerChip.antt`, `role Rsp = 25`), a callee-saved
  register of ELFv2 that the compiler here does not use otherwise. Register 1 stays a real
  ELFv2 stack pointer: the kernel's signal frames and any foreign call keep working, and
  nothing upstream requires of Rsp (return address in memory at Rsp, Rsp at 8 modulo 16) is
  asked of register 1. This is the A64 side's choice (X25) for the same reason. Where
  POWER differs: A64 traps on a misaligned SP used as a base and so *had* to move the role;
  POWER has no such fault, so register 1 would have been possible, and the reason here is
  only the ABI (signal delivery writes below register 1, and ELFv2 keeps a back chain at
  0(r1)). With the role on r25, `power_joins` proves `saved_same Rsp` and the stack-pointer
  part of `is_after` from "registers above those the command uses are unchanged"
  (`kept.high 25`; a command uses registers 3 to 12 at most) where it used "register 1 is
  unchanged". Rechecked (table above). Nothing is yet proved about code that *moves*
  register 25 (frames); that is the part not started.
* Call and return: the caller does `bl`; the callee starts with `mflr r0; stdu r0,-8(r25)`,
  which puts the return address in memory at the Rsp role, where upstream's `IsStart` wants
  it; return is `ld r0,0(r25); addi r25,r25,8; mtlr r0; blr`. A64 returns by an indirect
  branch through a register; POWER should not copy that, because of the measurement below.

**Measurement** (`tools/callcost.py`, `results/callcost-talos.txt`; POWER9, one CPU, 10^8
turns of a loop with two calls each, three runs, milliseconds for the whole run):

| way | ms | |
|---|---|---|
| empty loop | 66–67 | |
| `bl` … `blr` | 432–434 | about 1.8 ns a call |
| `bl`, return address pushed at r25, `blr` (the choice above) | 450–453 | +5% |
| `bl`, pushed, return by `bctr` | 2438–2439 | about 6 times slower |
| `b` there, `bctr` back, no link register | 405–406 | as fast as `bl`/`blr` |
| `b` there, `blr` back | 2278–2284 | about 6 times slower |
| `bctrl` there, `blr` back | 566–567 | |

So on this processor a `bl` must be answered by a `blr` and not by `bctr`, and a `blr` must
have had a `bl`; keeping them paired costs 5% over the bare call for the push. One machine,
one loop shape, three runs; a measurement, not a proof of anything.

**Not started**: opening, spills, receiving, leaving and calling for POWER in the model,
their tests and mutant controls on the POWER9, and the bridge to upstream's `IsOpen` and
`HasRegisters`. With the third patch upstream's `overflows`, `begins`, `progresses` and the
rest can be named from a POWER file; `stub_runs`, `receives`, `prologue_runs` and the
`Functions.antt` simulations are what must be re-proved for POWER (list in
`patches/neutral-follows/README.md`).

### 4. `target ≡ x86_64` and the page size: sized, and tried on a scratch copy

Upstream's `Host.is_for_x86 : … target ≡ x86_64` is used at 248 places in 33 files of the
bootstrap proof. `x86_64` is a record of upstream's `Target`; a little-endian 64-bit POWER
target agrees with it in every field except `page_size` (65,536 on the POWER9 here, 4,096
there). The proof never writes `page_size`; it reaches it only through
`IsWellFormed.is_mapped` (`page_size ≤ address` and `address + page_size < 2^47`).

Experiment (`patches/page-size-experiment/page-size-opaque.experiment.patch`, applied to a
scratch copy only; **not** a patch to rebase onto): the page size of `x86_64` made a number
the checker cannot compute, plus one lemma `page_is_large : 4096 ≤ the_page_size`.

* First run, no repairs: 459 of 51,458 declarations not admitted, from **11** proofs that
  fail directly.
* **7 of the 11 need only `4096 ≤ page_size`** and were repaired by handing that lemma to
  `omega`, one line each: `stack_is_low` (function layer, `Proofs/Frame.antt`),
  `pictured_is_low` (threads, `Sharing/Pictured.antt`), and in the bootstrap proof
  `readable_is_low`, `writable_is_low` (`Machine/X64/Steps.antt`), `is_ordered`
  (`Activation/Changes.antt`), `mirs_are_low` (`Activation/Accesses.antt`), `old_bytes`
  (`Control/Atomics/Locked.antt`); and an eighth that showed up after those,
  `prologue_runs` (`Control/Entering.antt`).
* After the repairs: 69 declarations not admitted, from **5** proofs, none in the bootstrap
  proof: `space_is_well_formed`, `cutting_found`, `mapping_succeeds`, `new_is_fine` (threads
  layer, `Proofs/Sharing/`) and `prepared_is_well_formed` (runtime theory,
  `Lemmas/Memory/Loads.antt`). These are about mapping pages and write 4096 as the mapping
  unit; they need the real page size, not a lower bound, and were left.
* In the bootstrap proof every module then checks except `Theorem`, `Theorem/Backed` and
  `Index`, which use the threads layer and the runtime.

Smallest restatement proposed: let `Host` say `target ≡ lp64le page` for a page size `page`
with `4096 ≤ page` (and `x86_64 = lp64le 4096`), in place of `target ≡ x86_64`. The 248
uses then change by a rename (the layout fields are the same record fields), and eight
lemmas gain the bound. That part is of the same mechanical kind as the RunsX86 threading
and the experiment shows it goes through. The five mapping proofs are not mechanical: their
statements must speak of the page size where they now say 4096; that belongs to whoever
ports the threads layer and the runtime, and it was not attempted.

### 5. Reruns

* Demo ELFs regenerated after the `thread_pointer` change: `demo.elf` is 12 bytes of code
  shorter (688 compiler bytes), new files in `demo/`; on the POWER9 exit statuses 186 and
  100, and 115 and 81 for the two call programs (unchanged bytes), as AnTT's evaluation says.
* `rattletest` seeds 2, 3, 4, 500 commands each, regenerated: on the POWER9 500 of 500
  memory images equal Rattle's `after` each time (`results/rattletest-seed{2,3,4}-round8-*`).
* Mutant controls: 27 mutants of the compiler (two new ones for `thread_pointer`), 200
  commands, seed 1: all 27 caught (`results/rattle-mutants-seed1-round8.txt`).
* `antt report`: read again for all five projects after the final check (see "How to
  check").

### Where the kernel puts things on the POWER9 (asked during the round)

`tools/addrprobe.py` makes a program that writes its initial stack pointer and the results of
two `mmap` calls (no hint; hint 2^47). Three runs on the POWER9 (64 KiB pages, address
randomisation on; `results/addrprobe-talos.txt`): stack pointer `0x7fffdc8d0a00`,
`0x7fffcc6d4450`, `0x7ffff3e54f10`; un-hinted mapping `0x7fff8b520000`, `0x7fffad620000`,
`0x7fff84eb0000`; the hinted one 64 KiB below the un-hinted one each time. **All below
2^47**, unlike what the A64 side saw in its VM. So on this machine and kernel upstream's
`is_low`/`Fits` bound (every address, plus a page, below 2^47) is not contradicted by where
the kernel places the stack and un-hinted mappings. Limits of this: three runs of one
program on one kernel; it is an observation, and nothing in the model or the proofs rests
on it. A POWER port should still carry the bound as a stated hypothesis about the process,
as upstream does, and should never pass a hint above 2^47.

### Tools added this round

`tools/make_pub.sh` (the nine `pub` words), `tools/callcost.py`, `tools/addrprobe.py`.
`tools/prune_analysis.py` has a known flaw, left in so the pair stays reproducible: it takes
the word `mod` of an inner block's header for a name, and so judges some blocks to need
`x86` that do not (that is why `begins` and `whole_body` were put in the plan by hand).

## Round 9

### 1. `AvoidsCode` cannot be met (found by reading; a theorem since round 10)

`PowerOwed.antt` assumes `AvoidsCode = (h : Heap) → Avoids image (rights_in this h)`: in EVERY heap
no byte of the image's code may be written. Upstream's `Heap` is any memory with any list of
touched accesses; nothing ties it to a valid state. Take a byte `a` of the code and the heap
with one real block that covers `a` and one touched access that writes `a`. Upstream's
`is_writable` is then true at `a` (it asks for a block that has the byte and a touched write
over it), and `a` is in neither of the two parts of the stack that `rights_in` takes out. So
`AvoidsCode` is false as soon as the image has one byte of code, and a command that is placed
has at least one instruction.

Asking it only of well-formed heaps does not look like enough: upstream's `image_is_apart`
keeps the code out of WRITABLE blocks only, and a read-only block with a touched write over it
makes the byte writable again. This second part was read, not tried.

Where it does not matter: the opening, the spills and the leaving write only the function's own
stack, which upstream's `image_is_apart` keeps apart from the code. So the hypothesis `apart` of
the draft `PowerOpens.antt` can be met, and should follow from the valid state there.

The cause is that the model's step fetches from memory, so the proofs must keep the code
unwritten. Upstream's x86 processor and the A64 sibling take the instruction from the image.
The way out was the code table: done in round 10.

### 2. The frame in the model (`rattle64/src/Frames.antt`; checked, on the unmodified upstream)

`entering_runs`, `opening_runs`, `opening_overflows`, `spills_runs`, `receiving_runs`,
`returning_runs`, `leaving_runs`, `calling_runs`, and one theorem over a whole call,
**`call_returns`**: 3 instructions of the caller and 31 of the callee, from the `addi` before the
`bctrl` to the instruction after it. Registers 25 and 31 are as before the call, register 3 is
the word at `rdepth` below the callee's frame pointer, memory is `call_mem` written out,
registers from 12 up are kept, LR is the return address. Its limits against the sibling's
`runs_call`: the callee has no body between receiving and returning (the sibling has a command
there); it is stated over the model's own steps, not in upstream's `Reaches`; one register
argument; only the branch with room. It takes the code as `Protected` (not writable under the
rights of this run), which, unlike `AvoidsCode`, can be met. It does not mention a target.

Tested on the POWER9 earlier in this round (`tools/frametest.py`, `tools/frame_mutants.sh`): 9 of
9 programs leave the 256 bytes that AnTT computes, the overflow branch among them. Of 11 mutants,
run on 3 programs each, ten change 2 of the 3 and one changes all 3, and AnTT rejects each
(`results/frametest-talos.txt`, `results/frame-mutants-talos.txt`).

### 3. The fourth patch

`patches/neutral-follows/README.md`, item 5.

### 4. Not done at the end of round 9 (see "Round 10" for what is)

* `PowerBridge.antt` and `PowerOpens.antt` (upstream's `HasRegisters`, `IsOpen 0`, `IsLaidOut` after
  the POWER opening) are drafts; there is no record that AnTT checked them.
* Upstream's `prologue_runs` for POWER, the return to `IsExit`, and `Implements` for POWER: not
  started. All but the bare return need commands to run, so item 1 comes first.
* The bridge asks registers 25 and 29 at the entry to be below 2^64. That looks removable
  without a new model: `effective` and `signed_lt` already reduce modulo 2^64, so the theorems
  of `Frames.antt` could be stated for `s.gpr 25 % 2 ^ 64`. Not tried.
* Any seat for POWER still needs `target ≡ x86_64`, which is false for a target with 64 KiB pages
  ("Round 8", item 4). So even a finished `Implements` would hold only of a program whose target
  record equals x86_64's.

## Round 10

### 1. `AvoidsCode` is false: a theorem (`patches/neutral-follows/PowerVacuous.antt`)

    avoids_code_is_false : (address n : ℕ)
        → code_of seat.setting.image address ≡ some n → AvoidsCode → ⊥
    avoids_code_is_false_at : (command : Command) (from : ℕ)
        → Lies (code_of seat.setting.image) from (framed_code seat.places command) → AvoidsCode → ⊥

for every profile, seat and call. `AvoidsCode` is written out there as it was in `PowerOwed.antt`.
`is_writable_there` is the reason, for any activation on any chip: some heap makes any given
byte outside the two excluded parts of the stack writable.

### 2. The code table

* **The trusted model changed.** `Rights` (`model/src/Core.antt`) has a field `text`, a code table;
  `step` fetches `load 4 s.cia (over rights.text s.bytes)`: the table's byte where it has one,
  else memory's. With an empty table that is the old fetch.
* `Target.power`, the processor the theorems speak of, uses the **empty** table (`allowed_by`), so it
  fetches from memory as before. Only the rights that a proof runs under carry
  `text = code_of image`. `Target.one_step` joins the two at each step, by upstream's
  `IsWellFormed.has_image`: memory holds the image's bytes in every valid state. It, `after` and
  `many_steps` have a new hypothesis, `OfImage setting.image small.text` (a byte of the table is the
  image's); `no_table` and `code_table` prove it for the two tables in use.
* Where the obligation went: a run that overwrites its own code leaves the valid states, and upstream's
  `Reaches` lets a proof assume validity at each step. So such a run is outside what the theorems
  say, as it is for upstream's x86; that a loader and kernel keep the code unwritten is still not
  proved here.
* `Protected text rights` asks of each byte of the text that it may not be written OR is in the table.
* `Avoids` is no longer a clause of `Suited` (the `Suits` of `command_performs` and the framed
  backend). **`suited_from` is removed**: it existed to prove that clause. `avoids_from` and the
  lemmas on `WritesWritable` stay; nothing needs them now.
* `Table.table_is_model` has a new hypothesis, that the rights' own table is empty
  (`(a : ℕ) → rights.text a ≡ none`). `same_may_run` and `same_step` are stated as before.

Because `step` is trusted, its tests were run again: see 5.

### 3. The three theorems without the hypothesis

`PowerOwed.antt`. What `run_command_power` asks, in full: upstream's `IsLaidOut`; `PlainCommand
command` and at most 10 registers; fewer than 2^22 instructions, lying in the image's code at `from`;
upstream's `HasRegisters`; the image's address in its slot of the frame; upstream's `CanRun`; and
the continuation. Its seat contains `is_for_x86` (the program's target equals `x86_64`).

### 4. A closed example (`patches/neutral-follows/PowerExample.antt`)

One function, a linked text that holds the 13 POWER instructions of "store the doubleword 42 at 24
below the frame pointer", the image, a `Seat`, a `Call` with its entry state, and the state after a
prologue, all given outright. For every profile `p`, with no other hypothesis:

* `example_call : Call (power_chip p) (power_follows p) example_seat`;
* `example_runs`: `run_command_power` applied, in upstream's `From`;
* `example_reaches`: in upstream's `Reaches`, a state whose memory holds 42 there.

`Reaches` may assume at each step that the state is valid, and it holds of a failed thread, so three
more theorems say that the conclusion is not had for nothing: `example_starts_valid` (the first
state is `IsWellFormed`), `example_starts_otherwise` (0 is there at first), `example_has_not_failed`
(its thread has not faulted, panicked or run out of stack).

What it is not: the function's MIR body is `skip` and unrelated to the stored 42, and the state after
the prologue is written down, not reached by running one. It shows that the hypotheses can be met
together on an image with real code, not that a compiled function is right.

Controls, each rejected by AnTT: the goal says 43; the code's range is one instruction short; the
command stores 41; the stack pointer is off by 8.

The same 13 words, at the same addresses, ran on the POWER9 (`tools/gen_example.py`,
`demo/example.elf`, `demo/example-talos.txt`): the doubleword 42 is there and the exit status is 42. With
the constant's last instruction changed to 43 it is 43. The code around the 13 words is
hand-written and nothing is proved of it.

### 5. What was run

| what | where the output is | result |
|---|---|---|
| the five projects on the unmodified upstream, `--no-cache` | `results/antt-check-*.txt` | all exit 0, 0 not admitted; counts under "How to check" |
| rattle64 + the eight `Power*.antt` on upstream with the four patches, `--no-cache` | `results/power-on-patched.txt` | 2,829 modules, 52,317 declarations, 0 not, exit 0; report `accepted`, `trust.assumed` empty |
| corpus replay, POWER9 profile | `results/replay-seed*-power9-round10.txt` | 70,500 of 70,500; 70,499 of 70,499 |
| the same, records with one bit flipped | `results/replay-seed*-mutated-records-round10.txt` | all rejected |
| the same, plain ISA 3.0 profile | `results/replay-seed1-isa_3_0-round10.txt` | 183 disagree, all `mtxer`, the same table as before |
| step test on the POWER9, run again | `results/steptest-seed1-round10-talos.txt` | 503 of 503 and 97 of 97; the programs made from the new model are byte for byte the old ones |
| step mutants on the new model, first 100 programs | `results/step-mutants-seed1-round10.txt` | all ten detected: six by disagreeing with the machine (2 to 40 programs), four because the model itself gets stuck or runs out of steps (one of them, mutant 3, with the step bound at 300) |

The corpus and the step test run the model with an empty table. The fetch from a table is tested by
nothing; what the theorems about `power` need of it is proved (`one_step`). The compiler's code did
not change, so the earlier runs of compiled commands on the POWER9 were not repeated.

### 6. The bridge and the opening

* `PowerBridge.antt` (a draft in round 9, now checked): `opened_is_open`, upstream's `IsOpen 0` of the
  state after the POWER opening, and `opened_is_laid_out`, upstream's `IsLaidOut`.
* `PowerOpens.antt`: `opening_reaches_power`, the opening in upstream's `Reaches`, for a call with room
  on the stack. The draft's hypothesis that the opening writes no code is gone.

Both ask registers 25 (and 29) of the entry state to be below 2^64, the frame's size + 8 to be at
most 32768, and the image to start below 2^64.

### 7. Not done

* Upstream's `prologue_runs` for POWER: the spills and the receiving in `Reaches`, the branch without
  room (`opening_overflows` is proved over the model's steps only), and the two joined.
* The return to upstream's `IsExit`, and upstream's `Implements` for a function compiled from MIR.
* Removing the "< 2^64" on registers 25 and 29 (see "Round 9", 4).
* `target ≡ x86_64` in every seat ("Round 8", item 4).

## What this is not

* `command_performs` is not upstream's `command_runs` itself: it is the neutral statement
  for this backend, with the two outer hypotheses listed above. It concludes upstream's own
  `Reaches`, for a `Processor` that is this model. That upstream's x86 backend satisfies the
  neutral statement is proved in the sibling's tree, not here.
* `returns_at_once` is upstream's `Implements` for a function that does nothing, and
  `implements_one` for a function whose code runs one command and one word in its own
  frame while MIR returns a value at once; in both, that MIR returns that value is a
  hypothesis. No MIR statement is matched to code (round 6 tried and stalled, see there). Not covered: MIR memory operations,
  calls from a body, non-leaf frames, Rattle's register allocation, the bootstrap compiler.
* The demonstration program's run is a test. The theorem speaks of its 688 bytes of code
  under hypotheses about the process that are not proved of the file or the kernel.

## The copy of upstream

`$M/upstream/rattle` and `$M/upstream/antt/{lib,port}` were copied from the read-only
checkout `/path/to/build/rattle/src` with `rsync -a` (leaving out
`.git`, `rattle/build/cargo`, `rattle/build/stage*`, `rattle/build/compiler`) and
`rsync -aL` for `antt/lib` and `antt/port` (links resolved). It includes the generated
`rattle/build/mounts`, which existed when the copy was made. All 22,895 `.antt` and
`antt-project.json` files of the copy were compared byte for byte with the checkout: none
differs. Upstream's own `rattle/bootstrap/proof` checks in the copy (68 libraries, 2755
modules, 51,457 declarations admitted, 0 not; `$M/upstream-proof-check.txt`).
