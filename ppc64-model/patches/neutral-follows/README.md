# patches/neutral-follows

No licence headers (the lab adds them later). The `.patch` files are diffs against upstream
Rattle files (Apache-2.0): their context and removed lines are upstream's text.

Apply with `patch -p1` in the folder that holds `rattle/`.

## Current (round 7): the record is `RunsX86`

1. `neutral-follows.RunsX86.patch`: the A64 sibling's `neutral-follows.patch` (moves
   `executes` out of `Follows` into a record of its own) with the record named `RunsX86`.
2. `executes-threaded.RunsX86.patch`: threads `(x86 : RunsX86 …)` through upstream's
   bootstrap proof, the x86 runtime theory and the x86 assembler theory, only to the
   declarations that need it wherever a public declaration is concerned.
   `prune-plan.RunsX86.json` is the list of declarations kept outside, by file and block.
3. `in-frame-pub.RunsX86.patch` (separate, optional, **not part of the threading**): makes
   upstream's `in_frame` of `bootstrap/proof/src/Control/Entering/Opening.antt` `pub`. One
   word.

Checked: `../../results/patch-runsx86.txt`. Made by `../../tools/make_executes_patch.sh`.

4. `public-helpers.RunsX86.patch` (round 8; separate; apply after 1 and 2; sha256
   `d482aceef927f0591a82b29dac881f4911ad9acf86201e16bf97ed5ea12a8375`; 2 files, +250 −202).
   Asked for by the A64 side, which needs upstream's private helpers of `Implements` by name.
   It does two things to `bootstrap/proof/src/Control/Entering.antt` and
   `bootstrap/proof/src/Functions.antt`:
   * makes nine declarations `pub` (one word each, `../../tools/make_pub.sh`): `has_room_if`,
     `overflows`, `overflow_is_low`, `unless_fault`, `past_tables`, `begins` (Entering) and
     `IsRunning`, `progresses`, `forgets` (Functions);
   * moves them, and what they rest on (`with_thread`, `Running`, `waits_in`, `is_waiting`,
     `along`, `whole_body`; `processor`, `Progresses`), out of the blocks that take `x86`.
   **None of the nine uses `x86`**, directly or through what it names. `has_room_if` was at the
   margin already. The tenth name asked for, `from_state`, is not in `Entering.antt`: it is
   upstream's `from_state` of `compiler/backend/x86/assembler/specs/Lemmas/Running.antt`,
   already `pub` and already outside any `x86` block; nothing was changed for it.
   A moved declaration is now applied to the parameters of its old block, written out
   (`overflows host site start is_entry goal counts offset is_at target s found`).
   What still takes `x86` in those two files, and what each uses it for (this is what another
   target re-proves): in `Entering.antt`, `stub_runs` (`run_jump x86`), `receives`
   (`runs_spills … x86`, `run_command x86`), `prologue_runs` (`step x86` twice,
   `run_branch x86`, `runs_opening … x86`, `receives … x86`); in `Functions.antt`, `continues`
   and `is_kept_inside` (`function_ending`, `body_correct`, `continues_past`,
   `continues_in_loop`, `statement_correct`, `after_call`, each applied to `x86`),
   `stub_simulates` (`stub_runs`), `body_simulates` (`prologue_runs`, `body_correct`,
   `function_ending`), `compiled_simulates`, `own_entry_simulates`, `simulates` (through
   those). Left in `x86` blocks although they do not use it, because they are private and were
   not asked for: `Simulates`, `first_code`, `body_code` (Functions), `receiving`,
   `has_command`, `this` (Entering).
   How it was made: `make_pub.sh` on copies of the two trees of the round-7 run, the plan
   again (`prune-plan.public-helpers.RunsX86.json`: the round-7 plan plus 16 names), the
   generator's second run with that plan, then the difference from the tree of the pair.
   **Three places were finished by hand**, because the generator writes the old block's
   parameters after a moved name even where the name is passed as a value or is hidden by a
   `let`: `overflow_is_low` handed to `refers_to_overflow` (twice; parentheses added) and the
   local `this` of `prologue_runs`'s type (the parameters taken off again, five occurrences).
   `begins` and `whole_body` were added to the plan by hand: the analysis takes the word `mod`
   of an inner block's header for a name, and so judged the block that holds `unless_fault`
   to need `x86` (a flaw of `prune_analysis.py`, left as it is so that the pair stays
   reproducible byte for byte).
   Checked (`../../results/patch-public-helpers.txt`): upstream copy + 1 + 2 + this patch and
   nothing else, `antt check --no-cache` in `rattle/bootstrap/proof`: exit 0, 68 libraries,
   2,755 modules, 51,459 declarations admitted, 0 not; the same with patch 3 as well.

5. `function-layer-public.RunsX86.patch` (round 9; separate; apply after 1, 2 and 4; sha256
   `b8ec07eb64abc90df4a70c59df885cf599edd8be072422fb5a3c23155c032703`; 9 files, all under
   `bootstrap/proof/src`: `Control/Calls`, `Control/Entering`, `Control/Entering/Opening`,
   `Control/Entering/Receiving`, `Control/Returning`, `Control/Routines`,
   `Control/Routines/Calling`, `Control/Statements`, `Functions`). The declarations of the
   function layer that do not need `x86`, private ones too, are put outside the `x86` blocks and
   made `pub`. Among them what a second backend needs for its return: `is_out`, `IsLeaving`,
   `HasResult`, `HasGone`, `signature`, `has_passing`, `limits`, `same_result`, `as_declared`,
   `is_hidden`, `Reaching` (`Control/Returning.antt`). `frame_at_exit` needed nothing: it is
   upstream's, in `RattleFunction.Proofs.Frame`.
   Made by `../../tools/make_helper_patches.sh` (which also makes patch 4) with
   `../../tools/lift_pub.py`; the list of names is
   `prune-plan.function-layer-public.RunsX86.json`.
   Checked by the coordinator (`../../results/patch-function-layer-public.txt`): a fresh copy of
   upstream with the four patches and an empty cache, 68 libraries, 2,755 modules, 51,459
   declarations admitted, 0 not.

The `Power*.antt` files belong to the library `PPC64Rattle` but need the patched upstream: copy them
into a copy of `rattle64/src`, add `pub mod …` lines to its `Lib.antt`, and mount the patched
copy. All eight were checked together in round 10 (`../../results/power-on-patched.txt`):

| file | what it proves |
|---|---|
| `PowerChip`, `PowerSimple`, `PowerJoins` | the POWER chip; the framed backend and upstream's statements on it |
| `PowerOwed` | `run_command_power`, `run_owed_power`, `simple_runs_power`; no `AvoidsCode` any more |
| `PowerVacuous` | that `AvoidsCode`, their hypothesis until round 10, is false |
| `PowerExample` | a closed example of `run_command_power`, no hypothesis left |
| `PowerBridge`, `PowerOpens` | the state after the POWER opening in upstream's terms; the opening in upstream's `Reaches` |

Not here yet: `prologue_runs`, the return and `Implements` for POWER (`../../README.md`, "Round 10", 7).

## Round 6, kept unchanged: the record is `Executes`

`neutral-follows.patch` (the sibling's, as it was), `neutral-follows.repathed.patch`,
`executes-threaded.patch`. Checked then: `../../results/patch-neutral-follows.txt`.
