# Plan: upstream's MIR-side proof for a second target (sized 2026-12-19, round 6)

Upstream: commit 3237c149…, read from the unmodified copy
`/path/to/build/rattle-a64-model/upstream-copy/`. Paths below are under
`rattle/bootstrap/proof/src/` unless they start with `assembler/` (= `rattle/build/mounts/assembler/src/specs/`)
or `backend/` (= `rattle/bootstrap/backend/src/`).

How to read the classes:

- **(i)** target-neutral as it stands.
- **(ii)** neutral once a named x86 item is replaced. Two kinds are told apart for `Control/Statements.antt`:
  (ii-a) the item is only in a type the declaration mentions (`Core`, `Goal`, `At`, `Spans`, `Host`);
  (ii-b) the declaration calls a lemma that is proved per target, so the call becomes a `Backend` field.
- **(iii)** reasoning about x86 instructions, to be redone per target.

What was measured and how: the three files the coordinator named were read in full (Invariant, Position) or
declaration by declaration with the names each one mentions (Statements); the counts for them are per
declaration. The counts for the whole tree and for the closures are per file, by a script that classes a file by
the names its `use` lines bring in (the script is `tools/` free: it is quoted at the end). A file-level count
overstates (ii) and (iii): a (ii) file also holds neutral lemmas. Line counts include comments and blank lines
inside declarations and leave out each file's header and imports.

## 1. The finding that shapes the plan

Upstream's bootstrap proof is already in two layers, and says so (`Invariant.antt`, on `IsDoneBy`: "The claim
about a statement that compiles to a command. It mentions no instruction.").

1. **Statement to command.** `Simple.antt` (`simple_is_done`) and all it imports: 63 files, 18,827 lines,
   **no class (iii) file among them** (43 files / 11,933 lines class (i); 20 files / 6,894 lines class (ii)).
   Their only x86 coupling is the record they are stated over: `Host linked` holds `follows : Follows chip`,
   and `Follows` has the field `executes` (the chip runs x86 `Instruction`s as `Core` does), which no other
   chip can supply. `Core` itself is used there as a register file with sixteen names and `bytes`; the names
   that occur are roles (`Rsp` stack pointer, `Rbp` frame pointer, `R14` thread pointer, `R15` stack limit,
   `R11` result address, `Rbx R12 R13` kept by a call).
2. **Command to instructions, and control.** Everything that steps the machine goes through one lemma,
   `run_counted` (`assembler/Lemmas/Running.antt` line 218), the only user of `follows.executes` besides
   `Control/Atomics/Synchronizing.antt` line 74.

So the first class (ii) step is small and exact: move `executes` out of `Follows`. Done this round as
`patches/neutral-follows.patch` (42 changed lines in two files of the assembler mount), checked on a scratch
copy; see section 5.

## 2. The three named files, per declaration

`Invariant.antt` (237 lines; 180 in declarations)

| lines | declaration | class | the x86 item |
|---|---|---|---|
| 22 | `IsPlanFor` | (i) | |
| 19 | `Activation` | (ii) | `Host` (→ `Follows.executes`); `has_room` reads `R15`, `Rsp` |
| 4 | `Heap` | (i) | |
| 18 | `entry_core`, `frame_pointer`, `stack_pointer`, `the_frame` | (ii) | `frame_pointer = Rsp − 8` is the x86 call's pushed return address; `R14` |
| 13 | `the_start` | (ii) | the ABI through `runner_of` |
| 12 | `Described`, `PublicIn`, `encoding_in`, `HoldsAt` | (i) | |
| 16 | `is_temporary`, `rights_in`, `AgreeOutside` | (i) | (the 256 temporary bytes are a constant of `backend/Frames.antt`) |
| 6 | `HasRegisters` | (ii) | the list of kept registers |
| 11 | `Scope` | (i) | |
| 8 | `IsLaidOut` | (ii) | return address at `frame_pointer + 8`, saved `Rbp`, `R11` |
| 16 | `HasValue`, `IsFrame` | (i) | |
| 3 | `Ready` | (ii) | `Core` |
| 8 | `world_at` | (ii) | `Runner` |
| 5 | `At` | (ii) | `From`, `Goal` |
| 9 | `IsOwed` | (ii) | `Core` |
| 10 | `IsDoneBy` | (ii) | `Goal`, `Core` |

(i) 81 lines, (ii) 99 lines, (iii) 0.

`Control/Position.antt` (174 lines; 120 in declarations)

| lines | declaration | class | the x86 item |
|---|---|---|---|
| 10 | `Position`, `with_exit` | (i) | |
| 15 | `statement_code`, `body_code`, `arms_code` | (ii) | the compiler `run_statement`, x86 through its leaf encoders |
| 4 | `Spans` | (ii) | `IsAt`: code bytes in `linked.text` |
| 12 | `Returns` | (ii) | `return_code` |
| 9 | `Leaves` | (ii) | `Core` |
| 6 | `Continues` | (ii) | `Goal`, `Core` |
| 5 | `turn_of`, `after_body` | (i) | |
| 30 | `Continuation` | (ii) | `jump_over`, `jump_size`: the sizes of x86 jumps |
| 18 | `Invariant` | (ii) | `Shows`, `state_of`, `Core` |
| 11 | `goal_from` | (ii) | `the_processor` |

(i) 15 lines, (ii) 105 lines, (iii) 0.

`Control/Statements.antt` (617 lines; 535 in declarations)

| lines | declarations | class |
|---|---|---|
| 25 | `which_intrinsic`, `is_bool` | (i) |
| 311 | `valid_code`, `still_has_bits`, `the_goal`, `Runs`, `CorrectStatement`, `CorrectBody`, `CorrectArms`, `straight`, `cond_correct`, `switch_correct`, `arm_correct`, `otherwise_correct`, `block_correct`, `storage_correct`, `sequence_correct`, `does_nothing`, `statement_correct` / `body_correct` / `arms_correct` | (ii-a) |
| 199 | `special_runs` (13), `simply_runs` (28), `runs_out` (7), `traps` (12), `branches` (58), `call_correct` (14), `exit_correct` (32), `return_correct` (18), `loop_correct` (17) | (ii-b) |
| 0 | | (iii) |

The per-target lemmas that the (ii-b) declarations call, each of which becomes a `Backend` field:
`run_owed` / `run_command` (the neutral `Performs`: exists, `src/Proc/Neutral.antt`, proved for A64),
`run_test` with `jump_if_zero`, `jump_over_runs`, `run_go_to` (a jump to a runtime routine: abort, trap),
`step_jump` (exit), `leave` / `continues_*` (`Control/Continuing.antt`), `before_call`
(`Control/Calls.antt` → `Passing`, `Arguments/*`), `atomic_runs`, `float_runs`, `routine_runs`,
`storage_begins`, and for a whole function the prologue (`Control/Entering*`) and the return
(`Control/Returning.antt`).

**The three files together: (i) 121 lines, (ii) 714 lines, (iii) 0 lines.** None of them reasons about an
instruction.

## 3. The whole proof tree, per file (by imports; an estimate, see the note at the top)

| | files | lines |
|---|---|---|
| all of `bootstrap/proof/src` | 156 | 40,446 |
| (i) | 79 | 18,049 |
| (ii) | 35 | 10,429 |
| (iii) | 42 | 11,968 |

Closures (a file and everything it imports from the proof tree):

| closure of | files | lines | (i) | (ii) | (iii) |
|---|---|---|---|---|---|
| `Simple.antt` | 63 | 18,827 | 43 / 11,933 | 20 / 6,894 | 0 |
| `Invariant.antt` | 3 | 616 | 1 / 200 | 2 / 416 | 0 |
| `Machine/Commands/Theorem.antt` (x86 `Performs`) | 23 | 6,109 | 4 / 796 | 1 / 104 | 18 / 5,209 |
| `Control/Running.antt` (`run_owed`) | 44 | 11,445 | 20 / 4,939 | 5 / 1,048 | 19 / 5,458 |
| `Control/Entering.antt` | 53 | 13,936 | 23 / 6,092 | 8 / 1,674 | 22 / 6,170 |
| `Control/Returning.antt` | 72 | 19,487 | 38 / 10,448 | 12 / 2,450 | 22 / 6,589 |
| `Control/Statements.antt` | 111 | 32,453 | 46 / 12,506 | 30 / 9,314 | 35 / 10,633 |
| `Functions.antt` | 119 | 34,346 | 47 / 12,739 | 34 / 10,262 | 38 / 11,345 |
| `Theorem/Backed.antt` | 141 | 39,833 | 65 / 17,456 | 35 / 10,429 | 41 / 11,948 |

The class (iii) files, by what they are for (x86 reference sizes, to gauge the A64 counterparts):
`Machine/X64/*` 2,608 and `Machine/Commands/*` 1,808 (commands to instructions: the A64 counterpart exists,
`src/Up/*` and `src/Proc/Backend.antt`); `Machine/Encoder.antt` 560 and `Machine/Placed.antt` 323 (bytes of
code in the text); `Control/Entering*` 1,338 (prologue, stack check, receiving arguments);
`Control/Returning.antt` 431; `Control/Running.antt` 249; `Control/Continuing.antt` 209;
`Control/Arguments/*` 1,048, `Control/Passing.antt` 447, `Control/Routines/*` 648 (calls);
`Control/Atomics/Locked.antt` + `Synchronizing.antt` 588; `Control/Floats*` 1,138.

The compiler itself (`backend/`, 3,980 lines) is x86 at its leaves: `X64.antt` 323, the encoders of
`Code.antt` (the `Code` tree of byte pieces, about 80 lines, is neutral), `Commands.antt` 154 (`command_code`),
`Statements/Calls.antt` 196 (`prologue`, `leave`, `return_code`, `go_to`, calls), `Statements/Floats.antt` 75,
`Statements/Atomics.antt` 65; `Control.antt` 313 uses `jump`, `jump_size`, `jump_if_zero`, `command_code`.

## 4. The smallest slice for one statement kind (an assignment to a local, then return), and how far it is

To prove `Implements` for an A64 function `f() { local := word; return local }` through upstream's MIR-side
proof, all of these are needed. The first is done; the rest are not, and the slice does not fit in one round.

| step | what | class | size | state |
|---|---|---|---|---|
| N1 | `executes` out of `Follows`; the A64 `Chip` and its `Follows`; `IsDoneBy` for simple statements at an A64 host | (ii) | patch 42 lines; new 2 files | **checked on the scratch copy (section 5)** |
| N2 | A64 `run_command`: `IsOwed` and the neutral `Performs` give `At` for the rest. Needs: `processor_of a64_chip (mini_abi …)` as the processor `performs` is proved for; the image address from the frame slot `frame_pointer − 8` and not from X27 (a change to `src/Up/Code.antt`'s `address_of` and its proof), since `Core` shows no register that could hold it; `Suits.saved` proved from `IsLaidOut`; `Shows` re-established after the command (the view is mod 2^64) | (ii) for the statement, A64 work for the proof | x86 reference: `run_command` 18 + `station_of` 27 + `is_at` 15 lines of `Control/Running.antt` | not started |
| N3 | An A64 prologue and epilogue for upstream's frame plan (`backend/Frames.antt`): saved X29 at `frame_pointer`, image at −8, result address at −16, X30 in a spare word, homes from 64, the stack check `has_room` against the limit register. The prologue and epilogue of `src/Frame/Code.antt` keep three words at SP − 32 and do not fit that plan | (iii) | x86 reference 1,338 + 431 lines | not started |
| N4 | The compiler takes its leaves from a backend record (`command_code`, `jump`, `jump_if_zero`, `prologue`, `leave`, `return_code`, `go_to`), and `IsAt` for a `Code` tree whose pieces are 4-byte words | (ii) patch to `backend/` and `Machine/Placed.antt` | about 700 lines touched (an estimate from the sizes in section 3, not measured) | not started |
| N5 | `Control/Claims`, `Position`, `Statements`, `Functions` take the (ii-b) lemmas as `Backend` fields; for the slice only `simply_runs`, `sequence_correct`, `return_correct`, `does_nothing` and the function-level lemmas are needed, but `statement_correct` is one mutual recursion over all statements, so either every field is supplied or the recursion is cut down | (ii) | 714 + 322 lines to patch and re-check | not started |

Order: N2 (it fixes the shape of the remaining `Backend` fields against a real use), N3, N4, N5. Until N5 is
checked, no shape beyond `Performs` should be frozen.

Things an A64 host inherits from upstream as they stand and that must be decided, not proved:
`Host.is_for_x86 : declarations.target ≡ x86_64` (the MIR program's layout rules; A64 Linux has the same sizes
and alignments for the types concerned, but the field says x86_64); the `mini_abi` passes values through
`Core` names, so on A64 it is the role view of `slice/src/Chip.antt` that says which register carries what.

## 5. What was checked for N1, and what the patch leaves broken

`sh tools/scratch_slice.sh` copies the unmodified copy to
`/path/to/build/rattle-a64-model/scratch-neutral/`, applies `tools/neutral_patch.py`
there, writes the difference to `patches/neutral-follows.patch`, and runs `antt check` on the scratch copy for:
`assembler/Follows.antt`, `assembler/Running.antt`, `assembler/Lemmas/Running.antt` (patched or depending on
the patch), `Host.antt`, `Invariant.antt`, `Simple.antt` (unchanged text, so the whole statement-to-command
layer against the patched records), and `slice/src` (the A64 chip and the theorem at an A64 host).

Not checked, and known to break under the patch until they are given the new argument: every caller of
`run_counted`, `run_any`, `run`, `run_jump`, `run_branch`, `run_load_address`, `run_jump_out`,
`run_branch_out`, `run_call` (they now take `Executes runner.chip` first), that is the class (iii) files and
the class (ii) files that call them, and `Control/Atomics/Synchronizing.antt` line 74. For x86 the argument is
the old field; threading it is mechanical and is part of N5.

## 6. The script behind the per-file counts

A file is (iii) if a `use` line brings in a module of the x86 encoder or stepper (`assembler/Assembler`,
`Encoding`, `Labels`, `Lemmas/Lengths`, `Lemmas/Symbols`, `RattleMini.X64`, `RattleMiniProof.Machine.X64.*`,
`assembler_theory`) or one of these names from the assembler or x64_refinement mounts: instruction
constructors, `execute`, `CanExecute`, `MayGive`, `access_of`, `destination`, `effective`, `set_register`,
`set_bytes`, `set_xmm`, `set_flags`, `push`, `run`, `take_step`, `run_jump`, `run_load_address`, `from_state`,
`step*`, `Allows`, `Suits`, `AllPass`, `Flags`, `test`, `is_known`, `register_number`, `word_register`.
Otherwise it is (ii) if it brings in `Core`, `Linked`, `From`, `Goal`, `World`, `Runner`, `the_processor`,
`state_of`, `core_of`, `Shows`, `Chip`, `Follows`, `HasCode`, `Abi`, `IsUserAddress`, a register name,
`assume_valid`, `assume_words`, `same_address`, `use_memory`, `has_aborted`, `has_trapped`. Otherwise (i).
Helpers on numbers and bytes (`bit`, `load`, `stored`, `wrap`, `Width`, `word_bytes`, `Holds`, `padded`, …)
count as neutral.
