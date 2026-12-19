# A64 integer model, a verified expression compiler, and a verified word-language compiler, in AnTT

Stages, reported apart: the milestone (sections up to "Proved, tested, neither"), then **Step 1** and **Step 2**,
then **Stages 1 to 4 of the second round**, then **the third round, stages (a) to (e)**, then **the fourth
round, stages (1) to (5)**, then **the fifth**, **sixth**, **seventh** and last **the eighth round** in the final section, which holds the current check and test numbers. Where an earlier section says something is not modelled or not
proved and a later one says it is, the later one is the current state. The milestone's own result files, as first
reported, are in `results/milestone1/` (snapshot of that state:
`/path/to/build/rattle-a64-model/milestone1-snapshot.tar.gz`).

All files here are original work written for the lab (since the eighth round `LongDivision`, `Neutral` and
`Joins` are no longer here: they are mounted from the shared library `neutral/`, which
the POWER sibling owns). They carry NO licence header yet (the lab adds its
own later). Nothing was pushed or published. No upstream file was changed; the slice is checked on a scratch copy of upstream
under the POWER sibling's two patches (`tools/rebase_slice.sh`; the round-6 patch in `patches/` is superseded).
Upstream Rattle/AnTT (Apache-2.0, commit 3237c149) is used read-only: the libraries the project mounts are an
unmodified copy of upstream's files (`tools/copy_upstream.py`, 68 libraries, 2,167 `.antt` files) in
`/path/to/build/rattle-a64-model/upstream-copy/`; they keep upstream's own Apache-2.0 headers. And `antt` is a copy of the binary that the
bootstrap build produced (`src/rattle/build/cargo/release/antt`, x86-64), kept in
`/path/to/build/rattle-a64-model/bin/`.

## What is here

| File | What |
|---|---|
| `src/Word.antt` | fixed-width arithmetic on native numbers (wrapping add/sub/mul, logic, shifts, carry, overflow) |
| `src/State.antt` | machine state: X0..X30, SP, PC, N Z C V, byte memory (a function); the two meanings of register 31 |
| `src/Insn.antt`, `src/Decode.antt` | instructions of the subset, and `decode` from a 32-bit word |
| `src/Exec.antt` | `exec`, `step` (fetch at PC, decode, execute), `steps`, `run` (a list of words); outcomes `next`, `trap`, `stuck` |
| `src/Expr.antt` | source language: `const`, `var`, `bin op a b` with add sub mul and or xor; `eval`; `height`; `size` |
| `src/Compile.antt` | `compile`, `compile_top`: expression to a list of instruction words |
| `src/Steps.antt`, `src/Correct.antt` | what each emitted word does; the induction |
| `src/Theorem.antt` | the two theorems |
| `src/Replay.antt`, `tools/replay.py` | the model run on hardware trace records by `antt nf` |
| `tools/gen_tests.py`, `tools/vm_run.py` | random expressions to ELF files (words from AnTT), and the runner for the ARM machine |
| `src/Small/*.antt` | Step 1: the small machine (`Instructions`, `Machine`, `Loaded`, `Follows`) |
| `src/Guard.antt` | straight-line code with stores kept apart from the code's addresses |
| `src/Lang/*.antt` | Step 2: word-language fragment (`Words`), its compiler (`Code`), theorems (`Proof`) |
| `src/Harness.antt`, `tools/gen_prog.py`, `tools/gen_cmd.py`, `tools/popcount_check.py`, `tools/vm_run_prog.py` | whole-program tests of loads, stores, branches; command tests; the popcount sequence |
| `src/Small/Running.antt` | second round: `Linked`, `Runs`, theorem `runs` |
| `src/Up/*.antt` | second round: compiler and theorems against upstream's own `value`, `after`, `CanCompute`, `CanRun` |
| `tools/gen_up.py`, `tools/m2_run.sh`, `tools/copy_upstream.py` | tests of the `Up` compiler; shipping to the M2; the copy of upstream |
| `results/` | outputs of every run reported below |
| `PROVENANCE.md` | what each instruction's meaning was taken from |

## The model

Subset (64-bit and 32-bit forms, all shift kinds, flag-setting forms included):
ADD/ADDS/SUB/SUBS immediate; ADD/ADDS/SUB/SUBS shifted register; AND/BIC/ORR/ORN/EOR/EON/ANDS/BICS shifted
register; MOVN/MOVZ/MOVK; MADD/MSUB; SVC (outcome `trap imm state`; what the kernel does is not modelled).
Added in Step 1: LDRB/LDRH/LDR (W and X, unsigned scaled offset, zero-extending), STRB/STRH/STR (same form),
B, BL, B.cond, CBZ/CBNZ (W and X), BR, BLR, RET.
Register 31 is the stack pointer for Rd/Rn of ADD/SUB immediate (Rd is the zero register when flags are set) and the
zero register everywhere else (base register 31 of a load or store is SP). Any other word decodes to `none`
and executes as `stuck`: the model says nothing of what follows, and every theorem is about runs that do not reach it.
Not modelled: page rights and faults (a load or store always completes), other addressing modes, sign-extending
loads, pairs, system registers, floating point and vectors, exceptions, more than one thread.
Numbers are unbounded naturals: a register is meant to hold a value below 2^64, and the program counter does not
wrap. `regs k` for k above 30 is not part of the machine.

## The theorems (checked)

`src/Theorem.antt`. `Compiled e s t` says: `t.regs 0 ≡ eval e (s.regs 0)`; every register with number above
`height e` is unchanged; SP, N, Z, C, V and memory are unchanged; `t.pc ≡ s.pc + 4 * suc (size e)`.
X1 .. X(height e) are scratch and nothing is claimed about them.

```
compile_runs : (e : Expr) (s : State) → height e ≤ 15
    → (t : State) × (run (compile_top e) s ≡ some t) × Compiled e s t

machine_correct : (e : Expr) (s : State) → height e ≤ 15 → Loaded s.mem s.pc (compile_top e)
    → (t : State) × (steps (suc (size e)) s ≡ next t) × Compiled e s t
```

In words: for every expression needing at most 15 scratch registers and every state, the emitted words all decode
and complete (none stuck, no trap), and the final state has `eval e x` in X0 where x was in X0. The second
form is about the machine fetching from memory: `Loaded` says the words lie little-endian at the program counter.
Input in X0, result in X0. Code size is exactly `size e + 1` instructions: 4 per constant, 1 per variable use,
1 per operator, 1 final move (`len_compile_top`).

Assumptions, all of them: `height e ≤ 15` (well-formedness: `height` of a leaf is 1, of `bin o a b` it is
`max (height a) (suc (height b))`, so left-nested chains of any length are fine and right-nesting is limited to 15);
for the second theorem, `Loaded`. There is no assumption on the state: `eval` reduces a constant or an input of
2^64 or more modulo 2^64, and so does the code.

How it was checked (final files, nothing from the cache):

```
. ./env.sh && antt check --no-cache src        # exit status 0; 23 modules, 220 declarations admitted, 0 rejected, 0 with holes (the milestone alone was 12 modules, 111)
antt report --no-cache src                     # "verdict": "accepted" (not accepted:with-axioms)
```

Outputs: `results/antt-check-no-cache.txt`, `results/antt-report.json`; source hashes in
`results/SHA256SUMS-src.txt`. No `axiom` is declared and the project file lists none (`trust.assumed` is empty in
the report); there is no hole. The report's `trust.clean` is false for one reason: native arithmetic answered.

Trusted base:
- AnTT (kernel, elaborator, its tactics `grind`, `grind_qf`, `omega`, whose output the kernel checks), its `lib`
  and `lib/native`, and the native extension `nat` (native arithmetic on numerals is trusted by AnTT, not checked).
  The binary is the bootstrap agent's build, not rebuilt by me.
- The definitions the statements are read through: `Word`, `State`, `Insn`, `Decode`, `Exec` (the model), `Expr`
  (`eval`, `height`, `size`), `Compile` only in so far as the statement names `compile_top`, and `Compiled`, `Loaded`.
  `eval` and the model share `Word`'s arithmetic; read `Word.antt` to see that `wadd` and the rest mean what
  they should.
- That the model matches the processor is not proved. It is tested (next section).

## The model against real hardware (tested)

Corpus: `/path/to/build/rattle-harness/corpus-aarch64/corpus-seed{1,2}.jsonl.zst`, collected by
another agent on the Apple M2 (Linux guest, native execution), 78,738 records each. Every record of both files was
replayed, none sampled: `tools/replay.py` writes each record as closed AnTT terms, and `antt nf` evaluates
`A64.Replay.verdict`, which runs `exec_word` on the recorded input state and compares X0..X30, SP and NZCV with the
recorded output (and PC + 4). Evaluation is by AnTT's evaluator on the same definitions the theorems are about;
no extraction, no second implementation.

| | records | agree | disagree | not in the subset |
|---|---|---|---|---|
| seed 1 | 78,738 | 26,774 | 0 | 51,964 |
| seed 2 | 78,738 | 26,774 | 0 | 51,964 |

42 of the corpus's 118 table rows are in the subset and each agrees on all of its records; the other 76 rows decode
to `none` on all of theirs (no row is mixed). Negative control: with one bit of each recorded result flipped, all
9,864 in-subset records of the first 12,000 disagree (`results/replay-mutation-control.txt`).
Both seeds and the control were replayed again after the Step 1 changes to the decoder and `exec`, with the same
counts (`results/replay-seed{1,2}.txt`, `results/replay-mutation-control.txt`).
SVC is not in the corpus, so `trap` is untested. The corpus has no undefined words, so the model's `stuck`
answers were only ever compared against "outside my subset", not against a hardware fault.

```
. ./env.sh && python3 tools/replay.py CORPUS.jsonl WORKDIR --jobs 4      # about 3 minutes a seed
```

## Compiled code on the real machine (tested)

`tools/gen_tests.py` makes random expressions, has AnTT compute `compile_top e` and `eval e x` (`antt nf --whole`),
checks AnTT's `eval` against its own Python evaluator, and wraps the words into a static ELF (bytes written by
hand: ELF header, one PT_LOAD, code). The wrapper around the compiled words is: read 8 bytes from standard input
into X0 (or load argc), then afterwards write X0's 8 bytes to standard output and exit with X0 (the kernel keeps
the low 8 bits). `tools/vm_run.py` ran them on the M2 VM and compared both the 64-bit output and the exit status.

| seed | expressions | words emitted | tests (expression, input) | pass | fail |
|---|---|---|---|---|---|
| 1 | 1,000 | 84,158 | 4,300 (4,000 stdin + 300 argc) | 4,300 | 0 |
| 2 | 2,000 | 141,154 | 8,300 (8,000 stdin + 300 argc) | 8,300 | 0 |
| 3 (after Step 1 changes) | 1,000 | 73,179 | 4,300 | 4,300 | 0 |

Expressions include left chains up to 236 operators, right chains up to height 15, random trees up to depth 7,
and constants at and beyond the 64-bit edges.

## Proved, tested, neither

- Proved (AnTT, no axioms, no holes): the two theorems above, about the model.
- Tested on the M2: the model's 42 instruction rows against 53,548 hardware records; 12,600 runs of compiled code.
- Tested only, not proved: the ELF wrapper (its LDR, STR, SUB/ADD SP, MOVZ, SVC and the kernel's read, write and
  exit); the ELF file format; the Python that prints expressions into AnTT and parses `antt nf` output.
- Neither: `trap`/SVC against hardware; that undefined words fault; anything about X1..X15 after the code; any
  instruction outside the subset; flags or PC wrap-around at 2^64.

## Step 1: model upgrade and the small machine (proved; new instructions tested)

What changed in the model: fetch from memory was there already (`step`, `steps`); loads and stores now use
`load : (count address : ℕ) (bytes : ℕ → ℕ) → ℕ` and `stored : (count address word : ℕ) (bytes : ℕ → ℕ) → ℕ → ℕ`
(`src/State.antt`), written here with the same signatures and recursion as the two functions of those names in
upstream's `assembler/specs/Machine.antt`; branches set the program counter; the outcome `undefined` is now `stuck`.
`run` (a list of words) now refuses anything that is not `plain` (stores and branches included), so the milestone
theorems read as before.

The small machine, `src/Small/`, with upstream's module and definition names: `Instructions` (`Instruction`,
`IsValid`, `encode`: MOVZ, MOVK, ALU register ops, MUL, ADD/SUB immediate, Load, Store, Jump, Call,
JumpIfZero/Nonzero, Return, Svc); `Machine` (`Core` = registers + bytes, `execute`, `destination`, `access_of`,
`CanExecute`, `wrap`); `Loaded` (`Is`, `IsUserAddress`, and `decodes`); `Follows` (`Shows`, `executes`).

```
decodes : (i : Instruction) → IsValid i → decode (encode i) ≡ some (insn_of i)

executes : (i : Instruction) (from to : ℕ) (s : State) (c : Core) → Is c.bytes i from to → Shows s from c
    → CanExecute i to c → Showing (step s) (destination i to c) (execute i to c)

not_stuck : ... same hypotheses ... → step s ≡ stuck → ⊥
```

`Showing (next t) pc c = Shows t pc c`, and `Showing` of a trap or of `stuck` is the empty type. So: if a valid
instruction's word lies at the program counter and the model's state shows the small machine's state, the model's
next step completes and shows `execute i to c` at `destination i to c`. This is the shape of upstream's rule
`Follows.executes`, as a theorem about this model.

Differences from upstream's small machine, all deliberate and all limits:
- no `Linked` record, no `Runs`, no `Chip`/`MayRun`/`Step` relation and no rights: the model is one deterministic
  thread, so `executes` speaks of `step` directly. `access_of` is defined (the byte range a load or store touches)
  but no theorem uses it yet, and `CanExecute` is `⊥` for SVC and `Unit` otherwise.
- `Shows` asks that the registers hold values below 2^64 (`are_words`) and `Is` that the instruction ends below
  2^48 (`IsUserAddress`); flags are not part of `Core`, so B.cond is in the model but not in the small machine.
- 32-bit register forms, shifted operands and flag-setting forms are in the model but not in `Instruction`.

Tests of the new instructions (the corpus has none of them). `tools/gen_prog.py` writes random whole programs
(loads and stores of all four sizes into a data segment, B, BL + RET, BLR, BR, CBZ/CBNZ W and X, compare + B.cond
with all 16 condition codes, the old instructions between them); the expected final X1..X8 and 16 data cells come
from `antt nf` stepping the model itself (`Harness.outcome`), and the ELF files ran on the M2 VM:

| seed | programs | words | loads | stores | b | bl | b.cond | cbz/cbnz | br/blr/ret | pass | fail |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 400 | 40,367 | 3,836 | 3,570 | 1,801 | 577 | 1,353 | 1,170 | 2,057 | 400 | 0 |
| 2 | 1,000 | 102,066 | 9,237 | 9,233 | 4,673 | 1,434 | 3,432 | 2,943 | 5,117 | 1,000 | 0 |

(`results/prog-gen-seed*.txt`, `results/prog-run-seed1-m2.txt`, `results/m2-run-step1.txt`.) These are my own
tests, not the corpus: one program is one comparison of the final state, so a wrong instruction that never changed
a final value would pass. Not tested: backward branches other than the return, faults, unaligned-access traps.

## Step 2: a fragment of Rattle's word language (proved for the fragment; NOT upstream's `command_runs`)

`src/Lang/Words.antt` restates part of upstream's `bootstrap/backend/src/Words.antt` and of its meaning in
`bootstrap/proof/src/Machine/Meaning.antt`, with the same constructor and function names:

- `Word`: `number`, `below`, `above` (frame addresses), `load w address`, `binary op a b` with add, sub, mul, and, or, xor.
- `Command`: `skip`, `then`, `store w to value`.
- `value pointer bytes word`, `after pointer command bytes`, `CanCompute`, `CanRun`.

Not covered (so this is not the word language): `address_of`, `thread_pointer`, `unary` (zero/sign extension,
leading/trailing zeros, count_ones), `multiply_high`, `divide`, `remainder`, the three shifts, `is_equal`,
`is_below`, `is_less`, `choose`, `long_quotient`, `long_remainder`, `compare_bytes`; `branch`, `store_long`, `copy`,
`move_bytes`, `fill_bytes`, `spread`. The definitions are mine and are not imported from upstream, so that they
agree with upstream's on the fragment is by reading, not by proof (differences: `Frame` is just the pointer;
there are no `Rights`, and in their place `CanRun` asks that each store lie apart from the code's addresses).

Compiler (`src/Lang/Code.antt`): frame pointer in X29, a word at depth d into X(d+1), a store computes its
address into X1 and its value into X2.

```
word_runs : (p : ℕ) (w : Word) (d : ℕ) (s : State) → d + height w ≤ 15 → s.regs 29 ≡ p → p < 2 ^ 64
    → CanCompute p s.mem w → (t : State) × Computed p w d s t

command_runs : (lo hi p : ℕ) (c : Command) (s : State) → Fits c → s.regs 29 ≡ p → p < 2 ^ 64
    → CanRun lo hi p s.mem c → (t : State) × (grun lo hi (command_code c) s ≡ some t) × Ran lo hi p c s t

command_runs_in_memory : (lo hi p : ℕ) (c : Command) (s : State) → Fits c → s.regs 29 ≡ p → p < 2 ^ 64
    → CanRun lo hi p s.mem c → lo ≤ s.pc → s.pc + 4 * length c ≤ hi → Loaded s.mem s.pc (command_code c)
    → (t : State) × (steps (length c) s ≡ next t) × Ran lo hi p c s t
```

`Ran` says `t.mem ≡ after p c s.mem`, X16 and up unchanged (X29 among them), SP and flags unchanged, and
`t.pc ≡ s.pc + 4 * length c`. The last theorem is the machine fetching the code from memory; its extra
hypotheses say the code lies in [lo, hi), and `CanRun` keeps every store out of that range, which is why the code
is still there after each store. Unlike upstream's theorem, which is safety-only, this one states the final memory.
It has the same name as upstream's `command_runs` but a different statement (my model, my fragment, no `Performs`).

Real run: `tools/gen_cmd.py` makes random commands (1 to 5 stores, nested words, data-dependent addresses),
has AnTT compute `command_code c` and the cells of `after P c init`, and the ELF files ran on the M2 VM:
600 commands, 1,790 stores, 36,774 words, 600 pass, 0 fail (`results/cmd-gen-seed1.txt`,
`results/cmd-run-seed1-m2.txt`). All 600 change memory.

Population count (decided, tested, not proved): base A64 has no general-register popcount. Chosen: the integer
sequence in `tools/popcount_check.py` (four 64-bit constants, then AND/SUB/ADD with LSR-shifted operands, MUL, and
ORR with a shifted operand as the final shift: 9 instructions + 16 for the constants), because every instruction
of it is already in the model and in the corpus-checked subset. The other choice, FMOV + CNT + ADDV on a vector
register (4 instructions), would put vector state and three unchecked instructions into the trusted model.
Tested on 1,000 values (all single bits, all single zeros, random): model == Python's bit count == M2
(`results/popcount-gen.txt`, `results/popcount-run-m2.txt`). No theorem relates it to `count_ones` yet.

## Proved, tested, neither (all stages)

- Proved (one `antt check --no-cache src`, exit 0, no axioms, no holes): `compile_runs`, `machine_correct`;
  `decodes`, `executes`, `not_stuck`; `word_runs`, `command_runs`, `command_runs_in_memory`; all about the model.
- Tested on the M2: 42 instruction rows on 53,548 corpus records; 16,900 runs of compiled expressions;
  1,400 whole programs with loads, stores and branches; 600 compiled commands; 1,000 popcount values.
- Neither: upstream's own `command_runs`, `Implements`, or any statement that mentions upstream's definitions
  (nothing here imports them); the uncovered constructors; page rights and faults; SVC and the kernel.

## Second round, stages 1 to 4 (current state)

One check covers everything in this file:

```
. ./env.sh && antt check --no-cache src    # exit status 0: 31 module(s), 414 declaration(s) admitted, 0 not; 0 with holes
antt report --no-cache src                 # "verdict": "accepted"; trust.assumed = []; axioms 0 in all 160 modules checked
```

(`results/antt-check-no-cache.txt`, `results/antt-report.json`, `results/SHA256SUMS-src.txt`; a copy of the checked
sources is in `/path/to/build/rattle-a64-model/src-snapshot-final/`.) The 160 modules are the
31 here and the 129 of upstream's that they reach, all elaborated in that run. `trust.clean` is false only because
native arithmetic answered.

### Stage 1: flags, `Linked`/`Runs`, rights and faults (proved; faults tested on the M2)

- `Core` (`src/Small/Machine.antt`) now has `negative`, `zero`, `carry`, `overflow`, `may_read`, `may_write`.
  `Compare` and `JumpIf` (all 16 conditions) are instructions of the small machine.
- The model's `State` has `may_read`, `may_write`; a load or store whose bytes are not all allowed gives the new
  outcome `fault address state` (`src/Exec.antt`). `CanExecute i next c` is `can_execute i c ≡ true`: false for
  SVC, and for a load or store exactly when `access_of` gives a range that is not allowed.
- `executes`, `not_stuck`, `decodes` read as before, over the larger `Core` and `Instruction`.
- `src/Small/Running.antt`: `Linked` (text, start), `Holds bytes l` (every instruction of the text lies encoded at
  its address), `Protected l may_write` (no byte of the text may be written), `core_step`, `core_steps`,
  `Runs n l pc c pc' c' = core_steps n l pc c ≡ some (pc', c')`, and

```
runs : (n : ℕ) (l : Linked) (pc pc' : ℕ) (c c' : Core) (s : State) → Holds c.bytes l
    → Protected l c.may_write → Shows s pc c → Runs n l pc c pc' c'
    → (t : State) × (steps n s ≡ next t) × Shows t pc' c'
```

  In words: n steps of the small machine on a linked text are n steps of the model, none of them a trap, a fault
  or an undefined word, and the model's state still shows the small machine's.
- Differences from upstream that remain: no `Chip`/`MayRun`/`Step` relation (one deterministic thread, `Runs` is a
  function's result, not a relation); 32-bit forms, shifted operands, and the instructions added in stage 3 are in
  the model but not in `Instruction`.
- Test: `tools/gen_prog.py --faults`, seed 3: 1,000 programs (105,375 words) on the M2 VM, 1,000 pass; 415 of them
  die of SIGSEGV exactly where the model says `fault` (access to an unmapped address, a store into the text, a
  load from the text), with no output. Caveat: the test's rights are finer than pages (program words readable
  only; a 4096-byte data area) and the tests use addresses where the model and 4096-byte pages agree.
  (`results/prog-gen-seed3-faults.txt`, `results/prog-run-seed3-faults-m2.txt`.)

### Stage 3 (instructions): the whole corpus is now in the subset (tested)

Added to the model: CSEL/CSINC/CSINV/CSNEG; UDIV, SDIV, LSLV, LSRV, ASRV, RORV; RBIT, REV16, REV32, REV, CLZ, CLS;
UMULH, SMULH; SBFM, BFM, UBFM; EXTR; ADC, ADCS, SBC, SBCS; CCMN, CCMP (register and
immediate); AND/ORR/EOR/ANDS immediate; ADD/ADDS/SUB/SUBS extended register; ADR; MRS/MSR of NZCV (the corpus rows;
W and X forms where the corpus has both).

| | records | agree | disagree | not in the subset |
|---|---|---|---|---|
| seed 1 | 78,738 | 78,738 | 0 | 0 |
| seed 2 | 78,738 | 78,738 | 0 | 0 |

118 of the corpus's 118 table rows are in the subset (was 42). 480 records are PC-relative; the replay runs with
PC = 0 as the record does. Negative control (one bit of each recorded result flipped, all of seed 1): 78,738 of
78,738 disagree. (`results/replay-seed{1,2}.txt`, `results/replay-mutation-control.txt`.) The replay was run on
`Decode`, `Exec`, `State`, `Word`, `Insn` as they are in the final sources (unchanged since; only `Lib`, `Theorem`
(one `pub`), `Small/Running` (two `pub`) and the new `Up` modules differ from the replayed tree).
Re-runs on this model: expression ELFs seed 4, 1,500 of 1,500; programs seed 1, 400 of 400; fragment commands
seed 1, 600 of 600 (`results/m2-run-elf-seed4.txt`, `results/prog-run-seed1-m2.txt`, `results/cmd-run-seed1-m2.txt`).

### Stages 2, 3 (word language) and 4: against upstream's own definitions (proved for the covered constructors)

Instead of first enlarging my re-statement in `src/Lang` (left as it was), branch, choose, the tests, shifts, unary
operations, multiply_high, divide and remainder were done directly against upstream's definitions. `src/Up`
imports, and does not restate: `RattleMini.Words` (`Word`, `Command`, `Unary`, `Binary`), `RattleMini.Item`
(`Places`), `RattleMiniProof.Machine.Meaning` (`Frame`, `Rights`, `AllIn`, `value`, `after`, `apply`,
`apply_unary`, `CanApply`, `CanCompute`, `CanRun`), `RattleMiniProof.Machine.Scene.Fits`, and the lemma
`RattleMiniProof.Machine.Words.value_is_word`.

Compiler (`src/Up/Code.antt`, mine): a word at depth d into X(d+1), scratch X(d+1)..X(d+height); X16, X17
temporaries; X27 = `frame.image`, X28 = `frame.thread`, X29 = `frame.pointer`. `choose` and `branch` are CBZ over the
first side and B over the second. `count_ones` is 64 rounds of (low bit, add, shift right): 194 instructions.

```
word_runs : (frame : Frame) (rights : Rights) (w : Word) (d : ℕ) (s : State)
    → Fits frame → Covered w → d + height w ≤ 15 → Holds frame rights s
    → CanCompute frame rights s.mem w
    → Loaded s.mem s.pc (word_code frame.places w d)
    → len (word_code frame.places w d) < 2 ^ 18
    → s.pc + 4 * len (word_code frame.places w d) < 2 ^ 64
    → (t : State) × Computed frame (word_code frame.places w d) w d s t

command_runs : (frame : Frame) (rights : Rights) (c : Command) (s : State) (lo hi : ℕ)
    → Fits frame → Compiles c → Holds frame rights s
    → CanRun frame rights s.mem c
    → Loaded s.mem s.pc (command_code frame.places c)
    → Sealed rights.may_write lo hi
    → ((x : ℕ) → rights.may_write x ≡ true → x < 2 ^ 64)
    → lo ≤ s.pc → s.pc + 4 * len (command_code frame.places c) ≤ hi → hi < 2 ^ 64
    → len (command_code frame.places c) < 2 ^ 18
    → (t : State) × Finished frame (command_code frame.places c) c s t
```

- `Holds frame rights s`: X29, X28, X27 hold the frame's pointer, thread, image; the state's rights are `rights`.
- `Computed`: `Reaches s t` (some number n with `steps n s ≡ next t`: every step fetched from memory, none a trap,
  fault or undefined word); `t.pc` is the end of the code; X0..Xd, X18 and up, SP, memory and rights unchanged;
  and `t.regs (suc d) ≡ value frame s.mem w` (upstream's `value`).
- `Finished`: `Reaches s t`; `t.pc` at the end; `t.mem ≡ after frame c s.mem` (upstream's `after`); X18 and up, SP,
  rights unchanged.
- `Sealed may_write lo hi`: no address in [lo, hi) may be written; the code lies inside it.
- Both theorems give more than upstream's safety statement (they state the value and the final memory), and they
  are about my A64 model, not about upstream's `Performs`/`Implements`, which are phrased over X64 code.
- The proved bit count: `unary_runs` (private lemma inside `word_runs`) shows the 194-instruction sequence leaves
  `apply_unary count_ones a`, which is upstream's `count_low_ones 64 a`. The earlier 25-instruction sequence of
  `tools/popcount_check.py` stays tested only.

Constructors proved against upstream's definitions:
- `Word`: `number`, `below`, `above`, `address_of`, `thread_pointer`, `load` (all four widths), `unary` with
  `zero_extend`, `sign_extend_from`, `leading_zeros`, `trailing_zeros`, `count_ones`; `binary` with all fifteen
  operations (`add subtract multiply multiply_high divide remainder and or xor shift_left shift_right
  shift_right_signed is_equal is_below is_less`); `choose`.
- `Command`: `skip`, `then`, `branch`, `store`, `store_long`.

NOT proved (the compiler emits the word 0 for them and `Covered`/`Compiles` are empty there, so the theorems say
nothing about any word or command that contains one): `long_quotient`, `long_remainder`, `compare_bytes`;
`copy`, `move_bytes`, `fill_bytes`, `spread`. Also not done: upstream's `Performs`, `command_runs`, `Implements`
themselves, calls, functions, the scene, anything above the word language.

Hypotheses that are mine and not upstream's: `Covered`/`Compiles` (which also bound scratch registers: a word's
`height` at most 15 − depth); code shorter than 2^18 instructions and ending below 2^64; the code range sealed
against writing; writable addresses below 2^64 (used once, for the second half of `store_long`); flags are not
preserved and X1..X17 are scratch.

Real run of this compiler: `tools/gen_up.py`, seed 1: 800 random commands using every covered constructor (uses
listed in `results/up-gen-seed1.txt`: e.g. 515 `branch`, 610 `choose`, 469 `store_long`, 226 `count_ones`, 317
`divide`, 296 `remainder`, 117 `multiply_high`); AnTT computed 92,960 instruction words from `command_code` and the
expected data area from upstream's `after`; on the M2 VM 800 of 800 programs wrote exactly that data area
(`results/up-run-seed1-m2.txt`). 736 of the 800 change memory. Every generated command satisfies `CanRun` by
construction (addresses inside the data area, divisors made odd), so traps and faults of this compiler's code are
not exercised here. No negative control was run for this test.

### Proved, tested, neither (current)

- Proved (the one check above): everything listed in the earlier sections, `runs`, and `word_runs` and
  `command_runs` of `src/Up` against upstream's `value`/`after`/`CanCompute`/`CanRun`.
- Tested on the M2: 118 of 118 corpus rows on 157,476 records; 1,500 + 400 + 1,000 + 600 + 800 programs as above.
- Neither: that the model matches the processor beyond those tests; SVC and the kernel; page-granular rights;
  the seven uncovered constructors; upstream's `Performs`/`Implements`; the ELF wrapper and the Python tools.

## Third round, stages (a) to (e) (current state)

The check of the final files (`. ./env.sh; antt check --no-cache src`, output `results/final-check-nocache.txt`):
`1 library checked together: 37 module(s), 584 declaration(s) admitted, 0 not`, exit status 0, 0 with holes.
`antt report --no-cache src` (`results/final-report.txt`): exit 0, axioms 0, assumed [], kernel items on trust 0.
The 139 upstream modules that the project imports were elaborated in the same run (176 modules in all, none from
the cache). Trusted besides the kernel: AnTT's native arithmetic on number literals ("native-extensions" of the
project file, as upstream uses it). Hashes of the files: `results/SHA256SUMS-src.txt`.

### (a) Evidence gaps

- Corpus replay on the final tree (after the last edit and `antt fmt`; tree hash in
  `results/replay-final-tree-sha.txt`, corpus hashes in `results/replay-final-corpus-sha.txt`): seed 1 78,738 of
  78,738 records agree, seed 2 78,738 of 78,738 (`results/replay-final-seed{1,2}.txt`). Mutation control (one bit
  of each recorded result flipped): 0 agree, 78,738 disagree (`results/replay-final-mutation-control.txt`).
- Negative control for the `Up` compiler test (`tools/up_mutants.py`, `tools/vm_run_mut.py`): 14 compilers, each
  `src/Up/Code.antt` with one small change, and the unchanged one, 150 commands each, run on the M2. Unchanged: 0
  failures. 13 mutants caught (3 to 86 failing programs each). Mutant m14 (sign extension compiled as zero
  extension) was NOT caught by 150 commands; with the 800 commands of the main test it fails 1 program
  (`results/upmut-run-m2.txt`, `results/upmut14-run-m2.txt`). So the main test is weak for `sign_extend_from`: one
  program in 800 tells the two apart.
- Faults of compiled code (`gen_up.py --faults`, seed 5): 600 commands, some with a store into the text or an
  access to an unmapped address, so that upstream's `CanRun` is false. Expected behaviour is the model's own run
  of the compiled code (`Harness.outcome`); `command_runs` says nothing of these. On the M2 600 of 600 behave as
  the model says; 121 die of SIGSEGV where the model faults (`results/upfault-run-seed5-m2.txt`). Limits: the data
  area starts as zeros, runs are at most 400 model steps, and `count_ones` and the byte-loop commands are left out
  of this mode to stay inside that bound.
- Main test again on the final tree: 800 of 800 (`results/up3-run-seed1-m2.txt`).
- The mutant and fault runs were made before the last `antt fmt`; `src/Up/Code.antt` then differed from the final
  file in layout only (diff against the copy the mutant run used).

### (b) The word language against upstream's definitions

Now compiled and proved (`word_runs`, `command_runs` of `src/Up`, against upstream's `value`, `after`,
`CanCompute`, `CanRun`): `compare_bytes`, `copy`, `move_bytes`, `fill_bytes`, `spread`, besides everything of the
second round. NOT done: `long_quotient` and `long_remainder`. Their code is the word 0 and `Covered` is empty for
them. Why: a 128 by 128 bit division needs two-word compares and subtractions with carry (ADCS/SBCS are in the
model and the corpus but have no proved instruction lemma in `src/Up/Insns.antt`), a 129-bit partial remainder when
the divisor is 2^127 or more, and an invariant `n = q * d + r` that `omega` cannot use (it is not linear), so each
step needs hand-written arithmetic. It is work of the size of the whole of stage (b), not a blocker of principle.

### (c) The small machine covers what the compiler emits

`src/Small` `Instruction` has 13 more constructors (divide, three shifts, bit reversal, leading zeros, high
multiply, multiply-subtract, low bit, half, zero and sign extension, set-on-condition); `decodes`, `executes`,
`not_stuck` and `runs` cover them. `src/Up/Emits.antt`: `word_emits` and `command_emits` prove that every word of
`word_code places w d` (for `Covered w`, `d + height w ≤ 15`) and of `command_code places c` (for `Compiles c`),
for code under 2^18 words, is `encode i` of a small-machine instruction `i` with `IsValid i`. What this is not:
the `Up` theorems are still proved directly on the model, not through the small machine's `Runs`.

### (d) Upstream's own terms

- `src/Proc/Processor.antt`: `a64 : Abi → Processor`, an instance of upstream's `RattleFunction.Processor`. Its
  `Registers`, `program_counter`, `MayRun`, `Step` are the model (an instruction is fetched from the image's code
  bytes and executed by `exec_word`). `Tables`, `Passes`, `Returns`, `frame_top`, `is_lent`, `cache` are the fields
  of the parameter `Abi`: no A64 calling convention or cache is defined. Under `atomic` rights nothing runs.
- `src/Proc/Reaches.antt`, proved, in upstream's `Reaches (a64 abi) setting`: `line_reaches` (straight-line code
  that the model's `run` executes), `expression_reaches` (the code of the milestone's expression compiler), and
  `steps_reach` (any n steps of the model that fetch from memory), the last under the hypothesis `OnImage`: every
  state on the way fetches the word that the image's code holds at its program counter. `OnImage` is NOT proved
  for the code of `src/Up` (its theorems give the last state, not the program counters on the way), so
  `command_runs` is not yet a statement in upstream's `Reaches`.
- Not upstream's `Implements`, and no part of it: no function, no MIR side (`by_step`, `by_memory`, `IsEntry`,
  `IsExit`), no call or return. Not upstream's `Performs` either: that is stated over x86 (`Core`, `Register`,
  `Linked`, `Runs`). Where, exactly, and the smallest neutral form: `patches/0001-processor-neutral-performs.patch`
  (the same definitions are checked here as `src/Proc/Neutral.antt`). It is a definition; nothing is proved of it.

### (e) Demonstration

`tools/gen_demo.py`: a static aarch64 ELF (`demo/demo.elf`, 67,584 bytes) that runs a command and a word of
upstream's word language and ends with `exit_group` of the word's value. On the M2 it exits with 42, the number
`antt nf` gives for upstream's `value frame (after frame c init) w` (`results/demo-run-m2.txt`). Table of bytes:
`results/demo-table.txt`: 1,196 of the 1,228 executed bytes are `command_code`/`word_code` (299 words); 32 bytes
(8 words: frame registers, `mov x0, x1`, `movz x8, #94`, `svc #0`) and the 176 bytes of ELF headers are written by
hand. AnTT checked for this program: `Compiles c`, `Covered w`, the height bound, and `Emitted` for both codes
(`demo/T.antt`). NOT checked in AnTT for this program: `CanRun`, `Fits`, `Holds`, the sealed code range, and that
the process the kernel starts is the state the theorems speak of; the kernel and `svc` are outside the model.

### Proved, tested, neither (current)

- Proved (the one check above): everything in the earlier sections; the five new constructors; `word_emits`,
  `command_emits`; the 13 new small-machine instructions; `line_reaches`, `expression_reaches`, `steps_reach`.
- Tested on the M2: both corpus seeds on the final tree; 800 + 600 programs; 15 compilers of the negative
  control; the demonstration.
- Neither: `long_quotient`, `long_remainder`; `OnImage` for compiled code; `Implements`, `Performs`; an A64
  calling convention; the model beyond the tests; SVC and the kernel; the ELF wrapper and the Python tools.

## Fourth round, stages (1) to (5) (current state)

Final check of this tree (`results/r4-check-nocache.txt`, `results/r4-report.json`):
`. ./env.sh && antt check --no-cache src` gave
`1 library checked together: 44 module(s), 624 declaration(s) admitted, 0 not`, exit status 0, with 214 modules of
upstream's libraries elaborated in the same run; `antt report --no-cache src` lists 0 axioms and 0 holes in every
module. Tree: `results/SHA256SUMS-src.txt` (sha256 `c523dea5...ec45364`). Trusted as before: AnTT's kernel and
its native arithmetic (`native-extensions`: nat, char, string), and the definitions of the model itself
(`src/Decode.antt`, `src/Exec.antt`, `src/State.antt`), which are tested against hardware and not proved against
any specification. Statements changed since the third round: `Up.Run.Reaches` now has two more arguments (a
range of addresses), `Finished` has them as parameters, and `Proc.Neutral` has a new shape (below).

### (1) Compiled code in upstream's `Reaches` (proved)

- `src/Up/Run.antt`: `Reaches lo hi s t` is now `(n : N) x (steps n s = next t) x (s.pc % 4 = 0 -> Track lo hi n s t)`
  where `Track` says that each of the n states on the way has `lo <= pc < hi` and `pc % 4 = 0`, and that `t.pc` is
  a multiple of 4. All run lemmas of `src/Up` carry it; `command_runs` now returns
  `Finished frame lo hi (command_code frame.places c) c s t` for the sealed range `[lo, hi)` it is given, and
  `Ran.reaches` is over the code's own extent. `src/Up/Code.antt` (the compiler) did not change (same sha256 as in
  the third round).
- `src/Proc/Kept.antt`: `steps_mem`: any number of completed steps keep `may_write` and every byte that may not
  be written (all 25 instruction forms; from `exec_mem`, `step_mem`).
- `src/Proc/Ranged.antt`: `agrees_of` (code that the image holds and memory holds at the same address agree
  word by word) and `ranged_reaches`: a run of the model that stays in n words from `lo`, with the start pc and
  `lo` multiples of 4, image and memory agreeing there and none of those bytes writable, is upstream's
  `Reaches (a64 abi) setting Goal now` for every goal reached from the end state at every instruction count
  not below the present one. `OnImage` is discharged inside it.
- `src/Proc/Commands.antt`: `command_reaches` and `word_reaches`: the theorems of `Up.Commands` / `Up.Words` as
  statements in upstream's `Reaches (a64 abi) setting`, for any `abi` and `setting`. Hypotheses beyond those of
  `command_runs`: `Placed setting.image pc code` and `pc % 4 = 0`.

### (2) The neutral `Performs`: an A64 backend, and x86 implies it (proved)

- `src/Proc/Neutral.antt` (definitions only, self-contained: it imports upstream's `Processor`, `Reaches`, the
  word language and its meaning, and nothing of A64 or x86). `Backend processor` has fields `Code`, `code`,
  `Placed`, `past`, `Suits`, `IsAt`, `KeepsSaved`. Changes from the third round: `Within` is gone; `Suits : Setting
  -> Frame -> Rights -> State processor -> Type 0` is a field (for x86 it is upstream's `Station`); `IsAt` takes
  the `Setting`; the continuation is given for every count of source steps and of instructions that is not
  smaller than the present ones.
- `src/Proc/Backend.antt`: `a64_backend abi` and the theorem
  `performs : (frame) (rights) (c : Command) -> Compiles c -> Performs (a64 abi) setting (a64_backend abi) frame rights c`.
  What the A64 backend asks: `IsPlaced` (the image holds the code at a multiple of 4, it ends below 2^64 and is
  under 2^18 words), `Suits` (`Fits frame`; the command's rights are the readable and writable parts of
  upstream's `plain_rights` of the state; they reach no address from 2^64 - 1 on; no byte in `image.code` may be
  written), `IsAt` (X27, X28, X29 hold the frame; memory is the given bytes, each below 256; memory holds every
  instruction word of the image's code). `IsAt` at the end is proved again, including that memory still holds the
  image's code. `KeepsSaved`: X18 and up and SP are as they were. Only commands with `Compiles c` are covered
  (not `long_quotient`, `long_remainder`; depth limit as before).
- `src/Proc/FromX86.antt`: `x86_backend runner` (made of upstream's own `Code`, `command_code`, `At`, `past`,
  `Station`, `IsAt`, `KeepsSaved`) and
  `x86_performs : (frame) (rights) (command) -> Neutral.Performs (the_processor runner) runner.setting (x86_backend runner) frame rights command`,
  proved with one use of upstream's `command_runs`, for every command and every `Runner`. So the neutral statement
  follows from upstream's own theorem for x86: it is a generalisation of it, with these differences a reader must
  know: `Suits` demands a `Station` for the state's world whose frame and rights equal the given ones and whose
  stack equals Rsp; `IsValidWorld` is not carried; the converse (neutral implies upstream's `Performs`) is not
  proved and is not expected to hold word for word, because upstream's is over every `Core` that `Shows` allows.
- `patches/0001-processor-neutral-performs.patch`: the two files for upstream's tree (`Machine/Neutral.antt`,
  `Machine/NeutralX64.antt`) and two `pub mod` lines. Applied to a fresh scratch copy of upstream's
  `bootstrap/proof/src`; `antt check src/Machine/Neutral.antt` admitted 2 declarations, exit 0, and
  `antt check src/Machine/NeutralX64.antt` admitted 3, exit 0 (`results/patch-check.txt`; imported modules from
  the cache). The checkout itself was not touched.

### (3) ADCS / SBCS (proved, tested); `long_quotient` / `long_remainder` (NOT done)

- `src/Up/Carry.antt`: `enc_adcs`, `enc_sbcs`; `step_adcs`, `step_sbcs` (the instruction word, run by the model,
  writes `(x + y + c) % 2^64`, resp. `(x + (2^64 - 1 - y) + c) % 2^64`, and sets the carry flag to the carry out;
  N, Z, V as the model computes them); `long_sum` and `long_difference` (pure arithmetic: two such steps add,
  resp. subtract, two-word numbers at 128 bits, and the last carry out is 1 exactly when nothing was borrowed).
- Real run: `tools/gen_carry.py`, seed 3: 300 programs, each a two-word subtraction by SBCS, SBCS and a two-word
  addition with carry-in by ADCS, ADCS; expected values from Python integers; 300 of 300 pass on the M2
  (`results/r4-carry-run-m2.txt`). The two words also disassemble as `adcs` / `sbcs` with `llvm-mc-20`.
- NOT done: no code for `long_quotient` / `long_remainder`, and `Covered` still excludes them. What it needs: a
  128-step shift-and-subtract loop on two-word values (ADCS to shift, SBCS to compare and subtract, CSEL to keep),
  its invariant `a = q * b + r` with `r < b` at 128 bits proved with `loop_runs`, four operand words at depths
  d .. d + 3 (so the height rule of `Compiles` changes), and a new case in `word_runs`.

### (4) Generator and mutant table (tested)

`tools/gen_up.py` has a new command form (`probe`): a 64-bit store of one operator applied directly to
telling operands (an extension of a number whose top bit at that width is set, or a binary operator on two
numbers or loads). Mutant table, one sample size, seed 7, 300 programs for each of 15 compilers (4,500 programs,
`results/upmut4-gen.txt`, `results/upmut4-run-m2.txt`, M2 VM): the unchanged compiler fails 0; every one of the
14 mutants is caught; failures per mutant m01..m14: 7, 69, 115, 71, 84, 13, 9, 22, 6, 28, 171, 43, 8, 10. The
sign-extension mutant m14 now fails 10 of 300 (it failed 0 of 150 and 1 of 800 before). (While these programs
were generated, the copies of `src` held a `Up/Carry.antt` with a missing import; the generator reads only
`Up/Code.antt` and upstream's meaning, so the programs are those of the final compiler text.)
Unchanged compiler on a fresh sample with the new generator: seed 11, 800 commands, 69,824 instruction words,
800 of 800 pass on the M2 (`results/r4-up-gen-seed11.txt`, `results/r4-up-run-seed11-m2.txt`).

### (5) Above commands: a minimal AAPCS64 `Abi` (definitions only) and what a first function needs

`src/Proc/Aapcs.antt`: `aapcs image places : Abi`, so `a64 (aapcs image places)` is a `Processor` with a
calling convention. `Passes` is `IsStart`: at most 8 arguments, argument i in X(i) (each value at most 8 bytes,
its bytes `Holds` as `word_bytes` of the register), X30 a multiple of 4 below 2^47, SP a multiple of 16, X28 the
thread pointer, `stack.start + 4096 <= SP <= end of stack`. `Returns` is `HasReturned`: the result in X0, pc = the
X30 of the start, SP as at the start, X19 .. X29 kept. `frame_top` is the SP at the start, nothing is lent,
`cache` is upstream's `no_cache`. Nothing is proved about it. Not covered: stack-passed and by-address values,
more than 8 arguments, floats and vectors, generic descriptors (upstream's `has_descriptor`).

What a first proved function needs (upstream's `simulates`, `bootstrap/proof/src/Functions.antt:289`, concludes
`Simulation ... start (IsExit ...)` from `At linked.text (function_code ...)` and `IsEntry`):
1. BL, RET (BLR for calls through a pointer) in the model with `decodes` lemmas; `Branch link` and
   `BranchRegister` are already in `Exec`, so this is lemma work, plus STP/LDP or pairs of STR/LDR for the frame.
2. A prologue and epilogue for A64 (upstream's `prologue` in `bootstrap/backend/src/Control.antt` is x86 `Code`):
   save X29, X30 and the callee-saved registers the body uses, set X29/X27/X28 so that `Holds frame` is true,
   check the stack limit; and the proof that after it `IsAt` of `Proc.Backend` holds for the frame's bytes.
3. Upstream's statement compiler (`run_body`, `Control.antt`) emits x86 `Code` through `RattleMini.Code`; its
   proof (`bootstrap/proof/src/Control/*`, 9,816 lines, and `Simple/*`, `Activation/*`) is over `Core`,
   `Station`, `Runs`. Either those are restated over a `Backend` (the neutral `Performs` is the first such
   restatement, for commands only), or a first A64 function is proved directly: a leaf function whose body is one
   command and whose result is one word, with `IsEntry` giving `IsStart`, the command run by `performs`, and
   `IsExit` from `HasReturned`. The direct route needs the MIR side too: `Simulation.Invariant` relating
   upstream's `Thread` at each step of the body to the frame's bytes, which is what `Activation` does for x86.
4. A `Host`-like record for A64 (upstream's `Host linked` ties `places`, `entry`, the linker and the runtime
   routines to x86 `Linked`), at least its `entry` and `places` parts.

### Side result: the native aarch64 `antt`

The final tree (same sha256 of `SHA256SUMS-src.txt`, checked in the VM) and the unmodified upstream copy
(4.4 MB compressed) were shipped to the M2 VM and checked with `~/rattle-antt-native/antt/target/release/antt`
(aarch64 ELF, version line `antt 0.0.0 (build src-60dae24c...)`; built by another agent with 16 codegen units,
LTO off): `antt check --no-cache src` gave 44 modules, 624 declarations admitted, 0 not, 214 dependency
modules elaborated, in 11.77 s (wall 11.81 s, peak memory 610 MB), exit status 0 (`results/r4-native-antt-m2.txt`).
The same command with the x86-64 `antt` on the laptop took 19.88 s. Everything was removed from the VM and the
Mac afterwards.

### Evidence on this tree

| what | result | file |
|---|---|---|
| `antt check --no-cache src` | 44 modules, 624 declarations, exit 0 | `results/r4-check-nocache.txt` |
| `antt report --no-cache src` | 0 axioms, 0 holes, exit 0 | `results/r4-report.json` |
| replay, seed 1 and seed 2 | 78,738 of 78,738 agree, each | `results/r4-replay-seed1.txt`, `-seed2.txt` |
| replay mutation control | 0 of 78,738 agree (as it must be) | `results/r4-replay-mutation-control.txt` |
| `Up` compiler, 800 commands, M2 | 800 pass | `results/r4-up-run-seed11-m2.txt` |
| mutants, 15 x 300, M2 | 14 of 14 caught, unchanged 0 failures | `results/upmut4-run-m2.txt` |
| ADCS/SBCS, 300 programs, M2 | 300 pass | `results/r4-carry-run-m2.txt` |
| demo ELF (same bytes as round 3), M2 | exit status 42 | `results/r4-demo-run-m2.txt` |
| native aarch64 `antt`, M2 VM | 44 modules, 624 declarations, 11.77 s | `results/r4-native-antt-m2.txt` |
| patch on a scratch copy | 2 + 3 declarations, exit 0 | `results/patch-check.txt` |

Not re-run this round: the fault test of compiled code (`gen_up.py --faults`, third round, 600 of 600); the
compiler text is byte-identical to the one it tested.

### Proved, tested, neither (current)

- Proved (AnTT, no axioms, no holes): everything listed in (1), (2), the lemmas of (3), and all earlier rounds'
  theorems, on this tree.
- Tested only: the model against hardware (replay), the encodings against a real machine, the generator's
  expectations.
- Neither: the model's definitions against Arm's specification; `long_quotient` / `long_remainder`; anything
  above commands (`Aapcs.antt` is definitions only); termination or liveness of anything (upstream's theorem is
  safety only, and so are these).

## Fifth round, stages (1) to (5)

One `antt check --no-cache src`: **54 modules, 773 declarations admitted, 0 not, 0 with holes, exit status 0**
(`results/r5-check-nocache.txt`); `antt report --no-cache src`: verdict accepted, `trust.assumed` empty (no
axioms), exit 0 (`results/r5-report.json`). Trusted as before: AnTT's kernel and its native number
extensions (`nat`, `char`, `string`, as upstream's own project files use them), and upstream's definitions that
the statements are about. Tree: `results/SHA256SUMS-src.txt`. No licence headers anywhere.

### (1) `long_quotient` / `long_remainder` (proved; tested on the M2 with a mutant control)

- Arithmetic core, target-independent: `src/LongDivision.antt` is the POWER sibling's file, copied unchanged
  (sha256 `10ba0463...bfd850`; imports only Prim/std/native; here its module path is `A64.LongDivision`). It
  gives `Dividing N D n W R`, `divide_first`, `divides_on`, `divided`. I had written the same arithmetic
  myself first (an invariant `a0 * 2^k + q = (q*b + r) * 2^128 + a`); on the coordinator's instruction that
  proof was dropped and `src/Long/Divide.antt` is now a thin layer over the shared file: `Inv a0 b k r a`
  (k rounds done) is `Dividing a0 b (128 - k) a r` plus `a0 < 2^128`; `inv_start`, `inv_round`, `inv_end`
  come from `divide_first`, `divides_on`, `divided`. Two things the shared file does not state are proved
  in `Long/Divide.antt`, which also imports nothing of A64 but the shared file: `round_fits` (before each
  round the remainder is below 2^127: it follows from `Dividing` and N < 2^128; after it, below the divisor),
  and `round_words` (the round on two-word registers said with carries: what ADCS/SBCS/CSEL compute is
  `round_r` and `round_a`). The shared file needed no change. A consequence of using it: the divisor must be
  positive from the start (`divide_first` asks for it); upstream's `CanCompute` gives exactly that.
- Small machine: three instructions added (`AddCarry`, `SubCarry`, `Select`), with decoding and the
  proof that the model follows them (`src/Small/*.antt`).
- Code (`src/Up/Code.antt`): four operands at depths d..d+3, then `divide_tail`: remainder := 0, count := 128,
  a loop of 11 instructions (ADCS x3 to shift dividend-top into the remainder, CMP to set carry, SBCS x2,
  CSEL x2 on carry, ADCS x2 to shift the quotient bit in, SUB count), then ADD X(d+1), half, #0. `height` of a
  long word is at least 7; `Covered` is now the product of the four operands' (no constructor is left out).
- Theorems: `divide_runs` (`src/Up/Divide.antt`: the loop, fetched from memory, leaves remainder and quotient,
  for a positive divisor); the two new cases of `word_runs` (`src/Up/Words.antt`): X(d+1) holds upstream's
  `value` of `long_quotient half a b c e` / `long_remainder half a b c e`, under upstream's `CanCompute`.
  `word_emits` covers them (`src/Up/Emits.antt`), so `command_runs`, `command_reaches`, `word_reaches` and
  `performs` now hold for every constructor of upstream's `Word` and for the commands as before.
- Test: `tools/gen_up.py` now generates both words (both halves) and a probe of four long divisions;
  seed 11: 800 commands, 161,602 instruction words, 800 of 800 pass on the M2 VM
  (`results/r5-up-gen-seed11.txt`, `results/r5-up-run-seed11-m2.txt`). Mutants m15..m19 change one piece of
  the division code each; all are caught (table in (4)). The programs were generated from a frozen copy of
  the tree made before the rebase onto the shared file; `src/Up/Code.antt`, `src/Compile.antt` and
  `src/Harness.antt` are byte-identical in that copy and in the final tree (sha256 compared).

### (2) BL / BLR / RET, prologue and epilogue, `IsAt` after the prologue (proved; tested on the M2)

- `src/Up/Calls.antt`: words and one-step lemmas for BL forward and backward, BLR, RET, SUB/ADD SP,#imm,
  ADD Xd,SP,#0, ADD SP,Xn,#0, STR/LDR Xt,[SP,#8i], ADR backward; `stored_off`, `stored_bytes`, `load_same`,
  `load_stored`, `low_eight` (a stored word reads back).
- `src/Frame/Code.antt`: `prologue locals quads` (7 words: save X29, X30, X27 in 32 bytes below SP, X29 := that
  address, SP lowered by `locals`, X27 := the image's address by ADR) and `epilogue` (6 words, ending in RET).
- `src/Frame/Runs.antt`: THEOREMS `prologue_runs` (state after it: `Entered`), `epilogue_runs` (`Left`), and
  `restored` (the three saved words read back as the registers if the save area is as the prologue left it).
- `src/Proc/Enter.antt`: THEOREM `enters`: in upstream's `Reaches` over the A64 `Processor`, from a state at
  a prologue that the image holds, every goal is reached that is reached after it with `IsAt` of
  `A64.Proc.Backend` for the frame (pointer SP - 32, thread X28, image 4 * quads below the prologue), so
  `performs` applies to the body's commands. Hypotheses: the image's code is not writable, the 24 bytes
  from SP - 32 are writable, memory holds the image's code and is bytes, SP - 32 - locals ≥ 0.
- Not proved: a theorem that joins prologue, a body's `performs` and the epilogue into one statement (it needs
  the body to keep the save area: `Suits` would have to put it outside the command's rights); a caller's
  side (BL followed by the callee's theorem); that locals lie inside the frame's rights.
- Test: `tools/gen_frame.py`: 40 programs (locals 0..3760) of BL, prologue, a body that records what it sees
  and overwrites X27 and X30, epilogue, RET; all words from `antt nf`. 40 of 40 pass on the M2; four changed
  prologues/epilogues fail 40 of 40 each (`results/r5-frame-gen.txt`, `results/r5-frame-run-m2.txt`).

### (3) A function against upstream's `Implements` (proved for the smallest function only)

- `src/Proc/Leaf.antt`: THEOREM `returns_at_once`: `Implements (a64 (aapcs image places)) setting id`, with
  upstream's `Implements`, `Simulation`, `IsEntry`, `IsExit`, `IsReturn`, `MayBecome` word for word (mounted,
  unmodified), for a function whose code at every entry is one RET and whose every call, in the program,
  returns at once a value of no bytes. The route is the POWER sibling's (`returns_at_once` in its
  `Elfv2.antt`, read on the coordinator's instruction): `assumes` gives `IsWellFormed`, hence memory holds the
  image's word (`word_of_image`); one step of the model (`step_ret`) through `steps_reach`
  (`by_instruction`); `arrives (inl ...)` with `IsExit`. No upstream definition was restated or generalised
  for it, so there is no patch file for this stage.
- NOT done: "body = one command, one-word result". What stands between, exactly:
  1. The MIR side. `Reaches` advances MIR only by `by_step` / `by_memory` / ... on `now.thread`; to use them one
     must know which MIR statement the command is the code of. Upstream ties the two with definitions in
     `bootstrap/proof/src` that are over x86: `Activation` (`Invariant.antt`: fields `host : Host linked`,
     `start : State (the_processor (runner_of host))`, `has_room` over `core_of ... .register R15 / Rsp`),
     `frame_pointer` / `stack_pointer` (Rsp - 8 ...), `Position`, `Continuation`, `Spans`,
     `Control.Position.Invariant` (constructors `at_loop`, `after_a_call`, over `Core`, `Shows`, `Ready`,
     `state_of`, `world_at`), `goal_from`, and the statement proofs in `Control/Statements.antt` that unfold
     `run_body` / `run_statement` (RattleDenotation, processor-neutral) against `statement_code` (x86 bytes).
     These would have to be generalised over a `Processor` and a `Backend` (as `Neutral.antt` does for
     `Performs`), or restated for A64. None of that was written; it is the bulk of upstream's proof.
  2. A one-word result in X0 needs `Holds declarations Stands value (word_bytes X0)` for a real value: the
     link between upstream's `value` of a word and a MIR `Value` (upstream's `Describes` / `Ready`), same files.
  3. Memory: a function with a frame changes the stack below SP, so `IsReturn.memory`
     (`MayBecome ... (is_kept ...)`) and `in_sync` need the stack blocks' facts of `IsCall.stack_is_free` and
     the rights of `plain_rights` (that SP - 32 .. is writable: `is_writable setting memory touched`), which
     `enters` takes as hypotheses today.
  4. Loops are not needed for one command, but `Simulation.is_kept` wants `BothMoved` or an exit; a body of
     one command exits, so (4) is not an obstacle.

### (4) Probe weight and the mutant table (tested)

`gen_up.py`: every program is now `then c (then p1 (then p2 p3))` with three probes of different kinds out of
15 (`PROBES`), each aimed at one mutant's defect. Table, seed 7, 300 programs per compiler, M2 VM
(`results/upmut5-gen.txt`, `results/upmut5-run-m2.txt`); the unchanged compiler fails 0:

| m01 | m02 | m03 | m04 | m05 | m06 | m07 | m08 | m09 | m10 | m11 | m12 | m13 | m14 | m15 | m16 | m17 | m18 | m19 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 64 | 172 | 177 | 174 | 111 | 130 | 74 | 66 | 50 | 81 | 188 | 101 | 67 | 72 | 83 | 75 | 65 | 71 | 75 |

The least is m09 (50 of 300, 16.7%); every mutant fails more than 10% of the programs. Run once.

### (5) `src/Proc/Neutral.antt`

Not changed: byte-identical to round 4 (sha256 `202125c3...35bdbc8`).

### For the POWER sibling

`src/Long/Divide.antt` imports `A64.LongDivision`: under another project name that one import line (or a
mount named `A64`) has to be adjusted. `src/Proc/Backend.antt` differs from round 4 only in three `pub`
(`fetched`, `loaded_of`, `placed_in_code`).

### Evidence on this tree

| what | result | file |
|---|---|---|
| `antt check --no-cache src` | 54 modules, 773 declarations, exit 0 | `results/r5-check-nocache.txt` |
| `antt report --no-cache src` | accepted, 0 axioms, 0 not admitted, exit 0 | `results/r5-report.json` |
| replay, seed 1 and seed 2 | 78,738 of 78,738 agree, each | `results/r5-replay-seed1.txt`, `-seed2.txt` |
| replay mutation control | 0 of 78,738 agree (as it must be) | `results/r5-replay-mutation-control.txt` |
| `Up` compiler incl. long division, 800 commands, M2 | 800 pass | `results/r5-up-run-seed11-m2.txt` |
| mutants, 20 x 300, M2 | 19 of 19 caught, unchanged 0 failures | `results/upmut5-run-m2.txt` |
| call + prologue + epilogue, 5 x 40, M2 | 40 pass; 4 of 4 variants caught | `results/r5-frame-run-m2.txt` |
| faults of compiled code (`gen_up.py --faults`, seed 5), 600, M2 | 600 pass, 121 by SIGSEGV as the model says | `results/r5-upfault-run-seed5-m2.txt` |

Not re-run this round: the ADCS/SBCS programs of `gen_carry.py` (hand-assembled words, independent of `src`;
300 of 300 in round 4), the demo ELF (same bytes as round 3), the native aarch64 `antt` check in the VM.

### Proved, tested, neither (current)

- Proved (AnTT, no axioms, no holes, on this tree): everything in (1), (2), `returns_at_once` of (3), and all
  earlier rounds' theorems.
- Tested only: the model against hardware (replay), the encodings and the generated code against a real
  machine, the generator's expectations.
- Neither: the model's definitions against Arm's specification; a function with a body under `Implements`;
  the join of prologue, body and epilogue; termination or liveness of anything (upstream's theorem is safety
  only, and so are these).

## Sixth round, stages (b), (c), (a)

One `antt check --no-cache src`: **56 modules, 786 declarations admitted, 0 not, 0 with holes, exit status 0**
(`results/r6-check-nocache.txt`); `antt report --no-cache src`: verdict accepted, `trust.assumed` empty (no
axioms), exit 0 (`results/r6-report.json`). Trusted as before: AnTT's kernel and its native number
extensions, and upstream's definitions that the statements are about. Tree: `results/SHA256SUMS-src.txt`.
No licence headers anywhere, `slice/`, the new tools and the plan included (the lab adds them later). The
patch file necessarily quotes lines of upstream's Apache-2.0 text as diff context; it is kept in this folder only.

Changed since round 5 besides the new files: `Suits` of `src/Proc/Backend.antt` (below); `src/LongDivision.antt`
re-synced to the POWER sibling's current file (sha256 `7b30fc94...50125e`, adds `remainder_low`, `two_pos`);
`round_fits` of `src/Long/Divide.antt` now takes its first half from `remainder_low` and my own `twice` and
`two_pos` are gone (its second half, the remainder below the divisor after a round, is not in the shared file,
so `round_fits` stays as the pair). `src/Proc/Neutral.antt` is unchanged (sha256 `202125c3...b35bdbc8`).

### (b) A whole function: prologue, body, epilogue in upstream's `Reaches` (proved; tested on the M2)

- `Suits` (the A64 backend's side condition in the neutral `Performs`) no longer says that the command's
  rights are the processor's. It now says: they are **within** the rights upstream gives a plain instruction
  in the state (`within : AreWithin rights (held_rights ...)`), those reach no address from 2^64 - 1 on and do
  not let the image's code be written, and the command's rights do **not** let the 24 bytes from the frame
  pointer be written (`saved`). `performs` is proved for this weaker demand: it runs the command under the
  processor's rights by upstream's `can_run_more`. The neutral record and `Performs` did not change shape.
- `src/Proc/Enter.antt`: THEOREM `leaves` (the epilogue in upstream's `Reaches`), next to `enters`.
- `src/Proc/Function.antt`: THEOREM `runs_function`. From a state at a prologue that the image's code holds,
  followed by the code of a command c (any that `Compiles`) and an epilogue: every goal is reached that is
  reached from each state as `Returned` says: the program counter is the entry X30; SP, X29, X30, X27 and the
  other registers from X18 up are as at entry; memory is upstream's `after frame c` of the memory with the
  three registers saved (`saved`). The frame is `frame_of`: pointer SP - 32, thread X28, image 4 * quads
  below the prologue. Hypotheses: memory is bytes and holds the image's code; the processor's rights do not
  let the code be written, reach no address from 2^64 - 1 on, and let the 24 bytes from SP - 32 be read and
  written; the command's rights are within them and exclude writing those 24 bytes; upstream's `CanRun` for c
  under the command's rights in the memory the prologue leaves; `Fits` for the frame; bounds (locals < 4096,
  32 + locals ≤ SP < 2^64, the code ends below 2^64 and is under 2^18 words, the program counter a multiple
  of 4, X29, X30, X27 below 2^64, X30 a multiple of 4). The save area survives the body by upstream's
  `after_keeps` and reads back by `restored`.
- The locals: `body_rights full pointer` (what `full` allows, but for writing the 24 bytes from `pointer`)
  with `body_within`, `body_saved` (they meet the two demands above) and `locals_writable`,
  `locals_readable`: the `locals` bytes below the frame pointer are within the body's rights wherever the
  processor's rights have them (and locals ≤ pointer). That the processor's rights have them (that the stack
  below SP is writable in upstream's `is_writable`) is still a hypothesis: it is a fact about the MIR memory.
- Test (`tools/gen_function.py`, seed 21): 100 functions, each a BL from a caller, `prologue`, the code of a
  random command with probes (gen_up.py's, with nothing stored in the save area) ending in three loads from
  the save area, `epilogue`, RET; after the return the caller stores SP, X29 and X27. Expected memory is
  upstream's `after` over `saved`, by `antt nf`, as `Returned.mem` says. 25,055 instruction words, all from
  `antt nf`. On the M2 VM: **100 of 100 pass**. Negative control, same 100 commands: the four changed
  prologues/epilogues fail 100 of 100 each; the 19 changed compilers fail 18 to 70 of 100 each;
  **23 of 23 caught** (`results/r6-function-gen.txt`, `results/r6-function-run-m2.txt`).
- Not shown by the test: registers X18 .. X26 and X28 after the return (the caller observes SP, X29, X27 and
  that it resumes at the next instruction).

### (c) The caller's side of BL (proved; the same M2 run)

- `src/Proc/Call.antt`: THEOREM `calls_function`. From a state at a BL that the image's code holds, with such
  a function `over` words ahead: every goal is reached that is reached from each state as `Called` says:
  at the instruction after the BL, SP and every register from X18 up but X30 as they were, X30 the address
  after the BL, memory `after (callee_frame ...) c (saved SP X29 (pc + 4) X27 memory)`. One `by_instruction`
  for the BL (`step_bl`), then `runs_function`. Hypotheses: those of `runs_function` said of the caller's
  state, and over < 2^25.
- "The callee's result" is that memory: commands of the word language leave no result in a register, and
  `performs` says nothing of X0 .. X17 after a command. A result in X0 needs a statement about a word's
  register after its code, joined to the epilogue; not done.
- Test: every program of (b) is such a call; the caller's stores after the return are part of the expected
  output.

### (a) Upstream's MIR side: sized; the first class (ii) step checked; `Implements` with a body NOT reached

- The written plan is `PLAN-mir-side.md`. In short: the three files named (Invariant, Position, Statements)
  hold **no** instruction-level reasoning: per declaration, 121 lines are target-neutral, 714 are neutral
  after a replacement, 0 are x86 reasoning. Upstream's statement-to-command layer (`Simple.antt` and all it
  imports: 63 files, 18,827 lines) has no x86-reasoning file at all; it is tied to x86 only through
  `Host.follows : Follows chip`, whose field `executes` (the chip runs x86 instructions) no other chip can
  supply. Whole tree by file: 79 / 35 / 42 files, 18,049 / 10,429 / 11,968 lines in the three classes.
- Done and checked on a scratch copy (`sh tools/scratch_slice.sh --no-cache`, output
  `results/r6-scratch-slice.txt`): `patches/neutral-follows.patch` (42 changed lines: `executes` becomes a
  record `Executes` of its own; the x86 run lemmas of `assembler/specs/Lemmas/Running.antt` take it as an
  argument); under it upstream's `Follows.antt`, `Running.antt`, `Lemmas/Running.antt`, `Host.antt`,
  `Invariant.antt` and `Simple.antt` check with their text otherwise unchanged; and `slice/src` (module
  `A64Slice`, 3 modules, 6 declarations): `a64_chip` (the A64 processor as upstream's `Chip`, its registers
  shown under upstream's sixteen names by `role`), THEOREM `a64_follows : Follows a64_chip`, and THEOREM
  `simple_is_done_on_a64`: in an activation whose host is on the A64 chip, every statement that upstream's
  bootstrap compiler turns into a command (assignments to a local among them) is done by that command, in
  upstream's sense `IsDoneBy`. That theorem is upstream's `simple_is_done` applied; what is new is that an
  A64 host can exist. `slice/` is not part of `src` and does not check against the unmodified copy.
- NOT checked under the patch, and known to break until given the new argument: the callers of the x86 run
  lemmas (upstream's class (iii) files and the class (ii) files that call them) and
  `Control/Atomics/Synchronizing.antt`. The scratch run does not touch them.
- NOT done: `Implements` for a function with a one-statement body. The slice needs four more steps (plan,
  section 4): the A64 `run_command` that joins `IsOwed` to the neutral `Performs` (it needs the image address
  from the frame slot and not from X27, since `Core` shows no register that could hold it); a prologue and
  epilogue for upstream's frame plan (the ones of `src/Frame/Code.antt` do not fit it) with the stack check;
  the compiler taking its leaves from a backend record; and Claims / Position / Statements / Functions taking
  the per-target lemmas as `Backend` fields. I stopped here rather than state a weaker `Implements`.
- No new neutral definition was needed this round, so nothing new is frozen: `Neutral.antt` stands as it is,
  and the plan says not to freeze further `Backend` fields before a real use (step N2) fixes their shape.

### For the POWER sibling

- `patches/neutral-follows.patch` and `tools/neutral_patch.py` are target-independent: with them a POWER chip
  needs only its own `Chip` and `Follows` (three facts about the register view) to get `IsDoneBy` for simple
  statements from upstream unchanged. `slice/src/Chip.antt` is the A64 pattern (the `role` table is the only
  design choice).
- `Suits` in "within" form with the save area excluded, and `runs_function` / `calls_function`, are A64 files
  but their shape carries over: upstream's `can_run_more` and `after_keeps` do the work.

### Evidence on this tree

- `antt check --no-cache src` (2026-12-19 07:17 UTC): 56 modules, 786 declarations admitted, 0 not, exit
  status 0 (`results/r6-check-nocache.txt`). `antt report --no-cache src`: verdict accepted, admitted 786,
  not admitted 0, `trust.assumed` 0, exit 0 (`results/r6-report.json`). No source file changed afterwards.
- Replay on this machine, final tree: seed 1 and seed 2, 78,738 records each, all agree, exit 0
  (`results/r6-replay-seed{1,2}.txt`); mutation control on seed 1: 78,738 of 78,738 disagree, exit 1 as
  intended (`results/r6-replay-mutation-control.txt`).
- Function test on the M2 VM (seed 21): `results/r6-function-gen.txt`, `results/r6-function-run-m2.txt`. It
  was generated before the final formatting and the LongDivision re-sync; `src/Up/Code.antt` and
  `src/Frame/Code.antt`, from which every instruction word comes, are byte-identical then and now
  (`results/r6-function-code-sha.txt`), and `tools/gen_up.py` with its new hole mode off draws the same
  commands as the round-5 copy (compared on three seeds, 300 commands each).
- Scratch check, uncached: `results/r6-scratch-slice.txt` (exit status of the slice check 0).
- Hashes: `results/SHA256SUMS-src.txt` (56 files), `results/SHA256SUMS-slice.txt`, `results/r6-tree-sha.txt`.
- Snapshot of this state: `/path/to/build/rattle-a64-model/src-snapshot-round6-final/`.

### Proved, tested, neither (current)

- Proved (AnTT, no holes, no axioms; final files): everything of rounds 1 to 5 as listed above, with `Suits`
  in its new form; `leaves`, `runs_function`, `body_within`, `body_saved`, `locals_writable`,
  `locals_readable`, `calls_function`. On the scratch copy only, under the patch: `a64_follows`,
  `simple_is_done_on_a64`.
- Tested on real hardware (M2 VM, verified, ran it): the function test and its 23 mutants.
  Re-run this round on this machine: both replay seeds and the mutation control.
- Not re-run this round (inferred to stand: the files they exercise did not change, sha256 compared for
  `src/Up/Code.antt` and `src/Frame/Code.antt`): the Up test of 800 programs, the 20-mutant table, the frame
  test, the fault test, `gen_carry`, the demo ELF, the native aarch64 `antt check` in the VM.
- Neither proved nor tested: `Implements` for a function with a body; a register result of a call; that the
  stack below SP is writable in upstream's `is_writable`; X18 .. X26 after a call on hardware.

## Seventh round: the code table, N2, the first statements

One `antt check --no-cache src`: **57 modules, 793 declarations admitted, 0 not, 0 with holes, exit status 0**
(`results/r7-check-nocache.txt`); `antt report --no-cache src`: verdict accepted, `trust.assumed` empty (no
axioms), exit 0 (`results/r7-report.json`). Scratch copy under the patch, uncached
(`sh tools/scratch_slice.sh --no-cache`): library `A64Slice`, **8 modules, 34 declarations admitted, 0 not,
exit status 0** (`results/r7-scratch-slice-nocache.txt`). Trusted as before: AnTT's kernel and its native
number extensions, and upstream's definitions that the statements are about. No licence headers anywhere
(the lab adds them later). `src/Proc/Neutral.antt` and `src/LongDivision.antt` are unchanged
(sha256 `202125c3...b35bdbc8`, `7b30fc94...50125e`); so are `src/Up/Code.antt` and `src/Frame/Code.antt`,
from which every instruction word comes (compared with the round-6 snapshot).

### The model's definition changed: a code table

`State` (`src/State.antt`) has a new field `code : ℕ → ℕ`, and `step` fetches the instruction word from it
(`step s = exec_word (word_at s.code s.pc) s`, `src/Exec.antt`). No instruction changes it (`step_code`,
`reach_code`). Before, `step` fetched from data memory, and every theorem about running code carried
hypotheses that memory holds the code and that no write reaches it (`Sealed`, `HoldsCode`, `Protected`,
`IsAt.code`, `Suits.sealed`). Those hypotheses are gone from the statements; they are not discharged, the
model no longer needs them. The reason: for a thread of upstream's processor the fetch is upstream's
`fetch image`, from the image and not from memory (`code_of image`, `fetched`, `placed_loaded` in
`src/Proc/Processor.antt`, `src/Proc/Reaches.antt`), and upstream's `IsWellFormed` cannot give "the image's
code is not writable" for a state of its two sides, so the old statements could never have been joined to
upstream's invariant. What the model now does NOT say: self-modifying code (a store into the text changes
what runs next on hardware; in the model it does not). The harness (`src/Harness.antt`) puts the program's
words in the table; the replay (`src/Replay.antt`) runs single decoded instructions and does not fetch.

### N2: `run_command` for A64 (proved on the scratch copy; the code tested on the M2)

- `src/Proc/Framed.antt`: `framed_code places c = SUB X27, X29, #8 ; LDR X27, [X27] ; command_code places c`:
  the image's address is taken from the frame slot `frame.pointer - image_depth`, as upstream's x86 code
  does, and not assumed to be in a register. `performs_framed`: for every covered command the framed backend
  has the neutral `Performs` (in `src`, checked there).
- `slice/src/Joins.antt` (NEW, neutral, FROZEN at sha256
  `5e4a02ffb1dd0bcc20b6c9858694c68e4da8bebf9d06783c6ef27b6a514bc684`): the record `Joins runner backend`
  and the theorem `command_runs`. It names no processor: for any `Runner` of the patched upstream and any
  `Backend` (of `Neutral.antt`, unchanged) it says what a backend supplies so that its `Performs` runs
  commands in upstream's `From`, `Station`, `IsAt`, `KeepsSaved`: fields `Covers`, `Asks`, `performs`,
  `suits`, `is_at`, `is_after`. `command_runs` is then upstream's x86 `command_runs` for that backend.
  `Neutral.antt` needed no new field.
- `slice/src/Runs.antt`: `a64_joins` (the framed A64 backend has `Joins`) and `command_runs_a64`.
- `slice/src/Seat.antt`: `Seat`/`host_of`, `Call`/`activation_of`: upstream's `Host` and `Activation` with
  the chip fixed to the A64 chip (needed because `this.host.chip` of an arbitrary host computes to no chip).
- `slice/src/Owed.antt`: **`run_command_a64`, `run_owed_a64`**: upstream's `run_command` and `run_owed`
  (bootstrap/proof/src/Control/Running.antt) for an activation on the A64 chip, with upstream's `IsLaidOut`,
  `HasRegisters`, `IsOwed`, `Ready`, `CanRun`, `AgreeOutside` unchanged. Differences from upstream's
  statements, all of them: the code is the framed A64 code held by the image (`IsPlaced`) where upstream
  has x86 code in the linked text (`At`); the command must be covered (`Compiles`); one extra hypothesis,
  `wrap setting.thread_pointer + 1 < 2 ^ 64` (the thread pointer as a word is not 2^64 - 1). That the
  rights of a plain instruction reach no address near 2^64 is proved from upstream's `IsWellFormed`
  (`plain_low`), not assumed.
- The register view of the slice changed (`word` in `slice/src/Chip.antt`): a register is shown as it is if
  below 2^64, and as 2^64 - 1 otherwise (before: its low 64 bits). The model's registers hold any natural
  number; with the low bits, a core showing the frame pointer would not fix the register. The extra
  hypothesis above is the price: a shown thread pointer of 2^64 - 1 would not fix X28.
- In `Owed.antt` four private helpers restate upstream's `still_has_registers`, `is_aside`, `is_at`,
  `station_of`, because upstream's Control/Running.antt imports the x86 run lemmas, which do not check
  under the patch until `Executes` is threaded through them (the POWER sibling's job). They are proved, not
  assumed; delete them for imports after the rebase.
- Test (M2 VM, seed 7): the framed code of 100 random commands, final memory compared with upstream's
  `after` as computed by `antt nf`: 100 of 100 pass; four mutants of the prefix (no prefix; slot 16 below;
  loaded into X26; the word at the frame pointer) each fail 100 of 100
  (`results/r7-framed-run-seed7-m2.txt`).

### The first statements (N5, cut down): `simple_runs_a64` (proved on the scratch copy)

`slice/src/Statement.antt`: for an activation on the A64 chip and a statement that upstream's compiler turns
into one command (`simple`: an assignment to a local, a store, a vector or bulk operation, a constant
read), if the command is covered and the image holds its framed code, then from a `Ready` core at the start
of the code, with the statement next in MIR's tree, upstream's `At` holds if it holds from every `Ready` core
at the end of the code with the statement done. It joins upstream's `simple_is_done` to `run_owed_a64`. This
is the sub-family for which statement correctness needs no backend field beyond `Joins`: no branch, call or
return is involved. Not tested by a run of its own: the code is `framed_code`, tested above; which commands
`simple` produces for real MIR was not run.

### NOT done this round

- **N3** (prologue and epilogue for upstream's frame plan with the stack check): not started as proof. Two
  blockers found. (1) Upstream's function layer is stated with `mini_abi`, whose `Passes` is the x86
  convention `IsStart`: return address in memory at the stack pointer, `Rsp % 16 ≡ 8`, descriptor in R10,
  result place in R11. With the role `Rsp ↦ SP` an A64 function cannot meet it: a load or store through a
  stack pointer that is not a multiple of 16 faults on Linux (probe below). So either the role of `Rsp`
  goes to a general register, or the A64 backend gets its own `Abi` and upstream's `Activation`/`Invariant`
  are generalised over it. (2) `Entered`, `Planned`, `IsOpen`, `prologue_runs` are in upstream's
  Control/Entering.antt, which does not check under the patch yet.
- **`Implements` for a function with one assignment and a return, result in X0**: not attempted; it needs
  N3 and upstream's return path (same two blockers).
- **The model has no stack-pointer alignment fault.** Probe on the M2 VM
  (`results/r7-sp-alignment-probe-m2.txt`): `SUB SP, SP, #16 ; LDR X0, [SP]` exits 0; `SUB SP, SP, #8 ;
  LDR X0, [SP]` dies of SIGBUS. In the model both run. So the theorems about code that uses SP as a base
  (`prologue_runs`, `epilogue_runs`, `enters`, `leaves`, `runs_function`, `calls_function`) say what
  hardware does only when SP is a multiple of 16 at entry, and their statements do not ask for that (all
  tests had it so). `returns_at_once` is not affected (no memory access) and N2 is not (the framed code does
  not use SP). Fix for a next round: fault in `exec` on an SP-based access with `sp % 16 ≠ 0`, and add the
  hypothesis (the AAPCS64 `Passes` of `src/Proc/Aapcs.antt` already has `is_aligned`).

### The fact assumed in round 6 (b), stated in upstream's terms

Round 6 assumed that the bytes of the frame below the entry SP may be written. In upstream's terms: an
address is writable for a plain instruction iff `is_private setting memory a` (it is in `setting.stack` and
no real block of MIR's memory has the byte) or a block has it and `touched` holds a write there
(`is_writable`, RattleFunction.Operations). Upstream does give this for its own frame:
`IsCall.stack_is_free` says every live own block of the thread lies in `[frame_top, end of stack)`;
`IsWellFormed.owns_stack` says a block with a byte in the stack is own; `IsStart.has_limit` and the
prologue's check (`Activation.has_room`) put the frame above `stack.start + 4112`. From these
`is_unreachable` and `frame_is_writable` (bootstrap/proof/src/Activation/Changes.antt) prove that the frame's
bytes outside MIR's blocks are private, hence writable; both check under the patch for a host on any chip,
and `station` in `slice/src/Owed.antt` uses `is_unreachable` exactly so. `plain_rights` adds nothing here
(the rights are `plain may_read is_writable`). But this is about upstream's frame (between
`stack_pointer this` and the arguments' top of an `Activation`), not about the AAPCS64 frame of
`runs_function`: for that theorem the fact stays an assumption until the A64 function uses upstream's frame
plan (N3).

### Evidence on this tree

- `antt check --no-cache src`: 57 modules, 793 declarations, exit 0 (`results/r7-check-nocache.txt`);
  `antt report --no-cache src`: accepted, `trust.assumed` empty (`results/r7-report.json`).
- `sh tools/scratch_slice.sh --no-cache`: upstream's patched files and the slice, 8 modules, 34 declarations,
  exit 0 (`results/r7-scratch-slice-nocache.txt`). The patch is unchanged (sha256 `b9a6878c...76b3eaa`).
- Replay against the changed model: seed 1 and seed 2, 78,738 records each, all agree, exit 0
  (`results/r7-replay-seed{1,2}.txt`); mutation control on seed 1: 78,738 of 78,738 disagree, exit 1 as
  intended (`results/r7-replay-mutation-control.txt`).
- Fault test against the changed model (M2 VM, seed 5): 600 programs, 600 pass, 121 of them died of SIGSEGV
  as the model says (`results/r7-upfault-run-seed5-m2.txt`); the same counts as round 5.
- Framed test and SP probe: above.
- Not re-run (inferred to stand; the code-emitting files are byte-identical to round 6): the function test
  and its 23 mutants, the Up test of 800 programs, the 20-mutant table, the frame test, `gen_carry`, the
  demo ELF, the native aarch64 `antt check` in the VM.
- Hashes: `results/SHA256SUMS-src.txt`, `results/SHA256SUMS-slice.txt`. Snapshot:
  `/path/to/build/rattle-a64-model/src-snapshot-round7-final/`. The tree before the
  code table: `.../src-pre-codefield/`.
- New tools: `tools/prune_uses.py` (takes unused names off `use` lines, from `antt report`),
  `tools/gen_framed.py`, the framed mode of `tools/gen_up.py` (`A64_FRAMED=1`; off, its output is
  byte-identical to before).

### Proved, tested, neither (current)

- Proved (AnTT, no holes, no axioms; final files, `src`): everything of rounds 1 to 6, restated over the
  code table (fewer hypotheses, as said above); `performs_on`, `performs_framed`. On the scratch copy only,
  under the patch: `a64_follows`, `simple_is_done_on_a64`, `command_runs` (neutral), `a64_joins`,
  `command_runs_a64`, `run_command_a64`, `run_owed_a64`, `simple_runs_a64`.
- Tested on real hardware this round (M2 VM, ran it): the framed code with 4 mutants; the fault test; the SP
  alignment probe. On this machine: both replay seeds and the mutation control.
- Neither proved nor tested: N3; `Implements` for a function with a body; a register result of a call; the
  hardware behaviour of the proved frame code when SP is not a multiple of 16 (known to differ from the
  model); that the thread pointer is not 2^64 - 1.


## Eighth round: the stack pointer's alignment, X25 for upstream's stack pointer, the rebase (superseded by the ninth round where they differ)

One `antt check --no-cache src`: **56 modules, 790 declarations admitted, 0 not, 0 with holes, exit status 0**
(`results/r8-check-nocache.txt`; six warnings, all unused names on `use` lines of older files, as in round 7);
`antt report --no-cache src`: verdict accepted, `trust.assumed` empty (no axioms), exit 0
(`results/r8-report.json`). The slice, uncached, on a scratch copy of upstream under the POWER sibling's two
patches (`sh tools/rebase_slice.sh --no-cache`): library `A64Slice`, **8 modules, 33 declarations admitted,
0 not, exit status 0** (`results/r8-rebase-slice-nocache.txt`); `antt report` there: accepted, `trust.assumed`
empty (`results/r8-slice-report.json`). Trusted as before: AnTT's kernel and its native number extensions,
upstream's definitions that the statements are about, and the model's own definitions (`src/State.antt`,
`src/Exec.antt`, `src/Decode.antt`), which this round changed. No licence headers anywhere (the lab adds them
later). The three coordinator decisions this round acts on (X25 for upstream's stack pointer; the alignment
fault in the model; the rebase onto the sibling's patch) are provisional and reversible; each is one table, one
definition or one script.

Module count: 57 to 56 is minus `Proc/Neutral.antt` and `LongDivision.antt` (now the shared library, below),
plus `Frame/Open.antt`.

### (2) The stack pointer's alignment (model changed; proved; tested on the M2 with a negative control)

**The rule, probed on the M2** (`tools/gen_sp_probe.py`, `tools/vm_run_sp_probe.py`,
`results/r8-sp-rule-probe-m2.txt`, 21 hand-written programs, all as expected; verified, ran it). A load or
store whose BASE register is SP kills the program with SIGBUS exactly when SP, as it is before the
instruction, is not a multiple of 16:

- for every form tried: unsigned offset, unscaled (LDUR), register offset, pre-index, post-index; for 64-bit,
  32-bit and byte accesses; for loads and stores;
- whatever the address is: SP aligned and the address 8 modulo 16 runs (a07); SP misaligned and the address
  aligned dies (a08, a17);
- only for SP as the base: the same address through X1 runs (a11); arithmetic on a misaligned SP runs (a12);
- before the address is looked at: SP = 8, unmapped, gives SIGBUS, SP = 16, unmapped, gives SIGSEGV (a13, a14);
- on the value before any writeback: a pre-index store from an aligned SP runs and leaves SP misaligned (a15),
  and the next access through SP dies (a16).

NOT observable in this harness: whether the fault is taken before or after a writeback (the program is dead).
It does not matter to the model, which has no writeback forms (its only memory instructions are `Load` and
`Store` with an unsigned scaled offset) and whose outcome at a fault claims nothing about the state after it.
This is Linux user mode on this machine (SP alignment checking on for EL0); it is the kernel's setting, not
a fact about every A64 system.

**The model** (`src/Exec.antt`): a new outcome `misaligned : State -> Outcome`, and
`base_ok s rn = cond (eqb rn 31) (eqb (s.sp % 16) 0) true`; `Load` and `Store` give `misaligned s` when
`base_ok` fails, before the access rights are looked at (the order the probe shows). The small-step machine
(`src/Small/Machine.antt`, `can_execute`) asks the same of its loads and stores. Every match on `Outcome` got
the new case (19 places): it is never `next`, so every theorem that says "runs" now has to show the alignment.

**The hypothesis added** (each is in the theorem's statement; all check): `step_store_sp`, `step_load_sp`
(`src/Up/Calls.antt`): `s.sp % 16 = 0`; `prologue_runs`: `s.sp % 16 = 0`; `epilogue_runs`: `s.regs 29 % 16 = 0`
(`src/Frame/Runs.antt`); `enters`: SP a multiple of 16; `leaves`: X29 a multiple of 16 (`src/Proc/Enter.antt`);
`runs_function` (`src/Proc/Function.antt`) and `calls_function` (`src/Proc/Call.antt`): SP a multiple of 16 at
the call (inside, X29 = SP - 32 is then one too, which is what `leaves` needs). Round 7's statement that these
theorems were sound only because the tests happened to keep SP aligned is now a hypothesis and a proof.

**Tests re-run** (verified, ran them; M2 = the Apple M2's Linux VM):

| what | result | file |
|---|---|---|
| replay of the two corpora (78,738 records each) | 78,738 agree, exit 0, each | `results/r8-replay-seed1.txt`, `-seed2.txt` |
| replay, mutation control | 78,738 disagree, exit 1 as intended | `results/r8-replay-mutation-control.txt` |
| does a corpus row use SP as a base? | NO: neither corpus has any record in the loads-and-stores encoding group at all | `results/r8-corpus-sp-base.txt` |
| frame test (prologue, epilogue), 40 sizes, 4 mutants | 0 failures unchanged; 4 of 4 mutants caught | `results/r8-frame-run-m2.txt` |
| function test, 100 programs, 23 mutants | 0 failures unchanged; 23 of 23 caught | `results/r8-function-run-m2.txt` |
| framed code, 100 programs, 4 mutants | 0 failures unchanged; 4 of 4 caught | `results/r8-framed-run-seed7-m2.txt` |
| faults of compiled code (`gen_up.py --faults`, seed 5), 600 | 600 pass, 121 by SIGSEGV; none by SIGBUS (compiled code never uses SP as a base; the generator now asserts it) | `results/r8-upfault-run-seed5-m2.txt` |
| fault test of plain programs with misaligned-SP programs added (`gen_prog.py --faults`, seed 3), 600 | 600 pass: 253 die of SIGSEGV and 43 of SIGBUS exactly where the model says `fault` and `misaligned` | `results/r8-prog-run-seed3-faults-m2.txt` |
| the same 600 programs with expectations from a model WITHOUT the rule (`base_ok` always true) | 43 fail (the 43 SIGBUS programs), exit 1: the test does see the rule | `results/r8-prog-run-seed3-faults-mutant-m2.txt` |

So the replay says nothing about the new rule (no load or store in the corpus); the rule rests on the 21 probes
and the 43 generated programs. The new programs move SP off a multiple of 16 (`SUB`/`ADD SP, SP, #k`) and then
load or store through SP (must die of SIGBUS) or through X9 (must go on). NOT tested by generated programs: an
access through an ALIGNED SP that succeeds, because the harness's model state starts with SP = 0 and no stack
rights (the frame and function tests cover aligned SP).

### (1) Option (a): upstream's stack pointer is X25 (slice changed; proved on the scratch copy)

`role` in `slice/src/Chip.antt` is the ONE table that says which A64 register stands under which of upstream's
sixteen register names. This round `Rsp` moved from the processor's SP to **X25**; nothing else in the slice
names a register for a role except proofs that read the table (`a64_follows`, `saved_same`, `a64_joins`), and
all of them check again. Why X25: a call of the AAPCS64 keeps it; the command code keeps every register above
X17 but X27, so `KeepsSaved` holds of it as it did of SP; it is beside X26, the stack limit. The processor's
SP is left alone: no code of the slice or of `src/Frame/Open.antt` reads or writes it. Both siblings came to
the same choice (a general register) independently, per the coordinator.

Why at all: upstream's discipline has `Rsp = 8 (mod 16)` at a function's first instruction (x86's `call`
pushed the return address) and loads and stores through Rsp; through the A64 SP that is SIGBUS (above). With
X25 the same frames run for real: in the opening test below, 18 of 60 frames have a frame pointer that is
not a multiple of 16.

**What (a) costs** (inferred from the convention, not measured, except where said):

- It is not the AAPCS64. Code compiled this way cannot call or be called by C code directly: a C callee needs
  SP to be a valid, 16-aligned stack with room below it, and would know nothing of X25 as a stack (it does keep
  X25's value). Each foreign call needs a switch (set SP to a real stack, call, come back).
- The kernel writes signal frames below the processor's SP, and unwinders, debuggers and profilers take SP
  (or the X29 chain from SP) to be the stack. If X25's frames live in the same region below SP, a signal
  handler's frame overwrites live frames; so either the X25 stack is a region of its own, or SP is kept below
  it, or signals run on an alternate stack. Nothing in the slice says which; it must be decided before any
  executable is built on this convention.
- A call cannot be a plain BL/RET pair if upstream's layout is kept: the return address has to be in memory at
  [X25] on entry (store it, lower X25, branch; on return load it and branch through a register). That is more
  instructions than BL/RET, an indirect branch the return predictor does not pair with a call, no use of
  return-address signing with SP as the modifier, and landing pads where branch target identification is on.
  NOT built or proved this round: only the callee's opening is (below).
- One callee-saved register less for values, and X16, X17 as scratch in the opening (the AAPCS64 lets code
  clobber them between routines, so that part is conventional).
- By coincidence of upstream's layout, [X29] holds the caller's X29 and [X29 + 8] the return address, which
  is the A64 frame record's shape, so a frame-pointer walker would follow these frames (inferred; not tried).

**What (b) would take** (an own `Abi`, the A64 SP as the stack pointer, the return address in X30): a second
instance of upstream's convention record for `RattleFunction` (entry: SP a multiple of 16, return address in a
register, not in memory), and then upstream's bootstrap proof generalised over it wherever it now reads the
x86 entry state: `IsStart`/`HasReturned`, the frame layout in `Invariant.antt` (frame pointer = entry stack
pointer - 8, return address at the frame pointer + 8), `Control/Entering*`, `Control/Returning`,
`Control/Calls`, `Control/Arguments/*`, `Control/Routines/Calling`. That is a patch to upstream's proof much
larger than the `Executes` threading (which only passes one more argument), and it changes statements, not
only signatures. (a) keeps every upstream statement as it is; the table keeps (b) open: under (b) `role Rsp`
would become the SP again and `view` would need its SP case back (the round-7 version, in the round-7
snapshot).

The native-backend sibling's convention for its running executables: NOT looked at this round (as instructed,
no attempt to align with it).

### (3) The rebase onto the POWER sibling's patches (scripted; checked); what could not be dropped

`tools/rebase_slice.sh [--no-cache]` builds the scratch copy from the unmodified upstream copy, applies the
sibling's `neutral-follows.repathed.patch` and `executes-threaded.patch` (read from the sibling's folder, never
written; sha256 `0c4406d5...` and `932f3541...` on this run), instantiates the shared library for the scratch
copy, and checks upstream's `Host`, `Invariant`, `Simple`, `Control/Running`, `Control/Entering` and then the
slice. It replaces `tools/scratch_slice.sh` and `tools/neutral_patch.py` + `patches/neutral-follows.patch`
(round 6/7; kept for the record, no longer used: the slice now needs the shared library). Re-run it when the
sibling's patches change; `SIBLING_PATCHES=dir` and `RATTLE_NEUTRAL=dir` point it elsewhere.

`tools/apply_sibling.py` maps the patch's source-tree paths to this copy's layout (three of upstream's
libraries sit under `rattle/build/mounts` here). **Nine of the 48 files of the threaded patch are not in this
copy** (the runtime theory's lemmas and the x86 assembler theory's `Chip.antt`: libraries that the bootstrap
proof's project does not mount, so `tools/copy_upstream.py` never copied them); the script names them and
leaves them out. So this folder has NOT re-checked the sibling's claim about the whole bootstrap proof
(2755 modules): only the five upstream files above and the 310 modules the slice reaches.

**The shared library `RattleNeutral`** (`neutral/`, the sibling's, read-only) is
mounted; the private copies `src/Proc/Neutral.antt`, `src/LongDivision.antt`, `slice/src/Joins.antt` are
deleted (they were byte-identical to the shared `Neutral.antt` and `LongDivision.antt`, and `Joins.antt`
differed in the two lines the shared README names). `antt-project.json` mounts
`/path/to/build/rattle-a64-model/neutral-plain` (made by the library's `tools/instantiate.sh` for the unmodified
copy); the scratch project mounts `neutral-scratch`. No change to a shared file was needed.

**NOT dropped: the four private helpers in `slice/src/Owed.antt`** (`still_has`, `aside`, `at_frame`,
`station`). Tried and reverted: under the threaded patch upstream's `still_has_registers`, `is_aside`, `is_at`,
`station_of` sit inside `mod _ {linked} {this : Activation linked} (x86 : Executes this.host.chip)` in
`Control/Running.antt`, so each takes an `Executes` of the host's chip as its first argument although none of
the four uses it, and an A64 chip has none (`TypeMismatch ... Executes (expected)`). The same holds of
`Control/Entering/Opening.antt`: `first_heap`, `KeepsRest`, `is_free`, `IsOpen`, `is_laid_out` are inside a
module with the `x86` parameter and are used with it elsewhere (`IsOpen this x86 0 s`). **Request to the
sibling for its clean-up pass**: declare what does not use `x86` outside the module that takes it (those
nine names at least); callers then drop the argument. I did not patch this myself: it changes call sites in
several upstream files that the sibling's generator owns. `Start.antt`'s `Planned`, `Entered`,
`activation_of`, `outermost` are already free of it.

### N3 as far as it went: the opening of upstream's frame on A64 (proved in the model; tested on the M2)

`src/Frame/Open.antt` (new; needs no patch):

- `opening size quads over`: twelve instructions that do what upstream's x86 prologue does up to the spills,
  instruction for instruction (the table is in the file's head), under the slice's convention: X25 upstream's
  stack pointer, X29 its frame pointer, X26 its stack limit, X8 the result's address, X0 its scratch. The
  stack check is upstream's signed comparison (`CMP`, `CSET` with LT, `CBZ` to the overflow routine).
- THEOREM `opening_runs`: with the code in the table, X25 and X26 below 2^63, `X26 <= X25 - (size + 8)`, the
  24 bytes below X25 writable, the model runs the twelve instructions, staying inside them, to a state where
  X29 = X25 - 8 with the caller's X29 stored there, the image's address is at X29 - 8 and X8 at X29 - 16
  (upstream's `saves_rbp`, `has_image`, `has_result` of `IsOpen`), X25 is lowered by size + 8, no other byte
  changed (stronger than upstream's `KeepsRest`), no register changed but X0, X16, X17, X25, X29, and the
  processor's SP as it was.
- THEOREM `opening_overflows`: if `X25 - (size + 8) < X26`, four instructions to the CBZ's target, memory
  and all registers but X0, X16 unchanged.
- Limits, in the statements: `size + 8 < 4096` (one SUB; upstream has none), registers below 2^63 for the
  signed comparison.
- **Run for real** (`tools/gen_open.py`, seed 4, 60 programs: 40 with room, 20 without, sizes 0..1240, the
  frame pointer not a multiple of 16 in 18): 60 of 60 give the data area the two theorems say; **7 of 7
  mutants of the code are caught** (`results/r8-open-gen-seed4.txt`, `results/r8-open-run-seed4-m2.txt`;
  verified, ran it).

NOT done, and so N3 is NOT reached:

- No statement here mentions upstream's `IsOpen`, `Entered`, `Planned`: the theorems are about the A64 model's
  state. The correspondence to `IsOpen`'s fields above is by reading, not checked.
- Not proved: that the core the registers show after the opening satisfies upstream's `HasRegisters` /
  `IsOpen 0` for an `Activation` on the A64 chip (it needs the entry state's facts from `IsOwnEntry`, registers
  below 2^64 for the `word` view, and `IsOpen` outside the `x86` module, see (3)); the opening run inside
  upstream's `From` (a bridge like `Joins.command_runs`, but for code that is not a command's); the spills
  and `receive_all`; the epilogue; the call sequence that puts the return address at [X25].
- `slice/src/Target.antt`: `ImplementsOn seat f`, upstream's `Implements` with exactly the processor, convention
  and setting that upstream's own `implements` (bootstrap/proof/src/Theorem/Backed.antt) uses, for a host on
  the A64 chip. It is a **statement only** (one checked definition, no proof, nothing uses it). It is ready in
  the sense that its type checks against the rebased upstream; the function with one assignment and a return
  is not proved to satisfy it.

Stage report: this stage stalled on size and on the shape of the threaded patch, and was stopped rather than
weakened.

### The code table: what it assumes about the machine (for comparison with POWER's `Avoids` / `WritesWritable`)

- The model fetches from `State.code`, a table that no instruction changes, and never from `State.mem`.
  Loads read `mem`; stores write `mem` where `may_write` allows. So in the model: a store to an address where
  the table holds an instruction succeeds if the rights allow it, changes the data byte there, and what is
  fetched from that address afterwards is the OLD word; a load from such an address reads `mem`, which the
  model does not tie to `code`.
- Hardware: with the text mapped read+execute and never writable (W^X, what the ELF files of every test here
  ask for), a store into the text is SIGSEGV; the model agrees exactly when `may_write` holds no text address,
  which the harness's rights do (tested: stores into the text are among the 253 SIGSEGV programs above, and
  loads from the text among the passing ones; there `mem` is initialised to hold the program's bytes). With a
  page both writable and executable the machine would run the NEW word (once the instruction cache sees it),
  and the model would be wrong. Nothing in the model forbids such rights: the assumption "no self-modifying
  code" is in the model's DEFINITION (trusted), not a hypothesis that a theorem discharges.
- For a thread of upstream's processor the table is `code_of image`: upstream's own `fetch image` reads the
  image, not memory, so there the table adds no assumption beyond upstream's (`fetched`,
  `src/Proc/Processor.antt`). The framed backend's theorems still ask that the frame's image slot is readable
  and not written (`Suits.reads_image`, `keeps_image`, `src/Proc/Framed.antt`), which the slice gets from
  upstream's `Station` (`a64_joins.suits`).
- The difference from a model that fetches from memory and proves `Avoids`/`WritesWritable`: there "writes
  never reach code" is proved of the compiled code against the model; here it is not stated at all, and
  cannot fail in the model. The memory-fetch route is the stronger claim about a bare machine; the table is
  the same claim as upstream's x86 side makes (which also fetches from the image).

### How `Follows.are_words` is met (for comparison with POWER)

Upstream's `Follows` asks `chip.register registers r < 2 ^ 64` for every register name, of EVERY value of
`chip.Registers`. The A64 model's registers are natural numbers with no bound in the type (`regs : N -> N`),
so the raw register does not satisfy it. `slice/src/Chip.antt`:

- `word x = cond (ltb x (2 ^ 64)) x (2 ^ 64 - 1)`: a register is shown as itself if it is below 2^64 and as
  2^64 - 1 otherwise; `view registers name = word (registers.regs (role name))` is the chip's `register`.
- `word_small : word x < 2 ^ 64` (by cases on the test) gives `are_words` outright, with no invariant on the
  state. `are_halves` is `0 < 2 ^ 64` (the chip shows no vector registers), `has_unknown_flags` is trivial.
- The price is paid where a shown value has to say what the register holds: `word_is : word x = v -> v + 1 <
  2 ^ 64 -> x = v` (a shown 2^64 - 1 could be anything). Hence the hypothesis
  `wrap setting.thread_pointer + 1 < 2 ^ 64` on `run_command_a64`, `run_owed_a64`, `simple_runs_a64` (X28),
  while the frame pointer needs none (upstream's `Fits.pointer < 2 ^ 47`). The other direction is
  `word_exact : x < 2 ^ 64 -> word x = x`.
- Why not the low 64 bits (`x % 2 ^ 64`): then a core that shows the frame pointer would not say what number
  the register holds at all (any x + k * 2^64 shows the same), and `word_is` would have no version.
- What it does NOT give: that registers stay below 2^64. The model's instructions keep them there (each result
  is taken modulo 2^64), but no theorem says so of a whole state; where a proof needs it, it is a hypothesis
  (e.g. `s.regs rn < 2 ^ 64` in the step lemmas, `< 2 ^ 63` in `opening_runs`).

### Assumptions and limits of this round, in one place

- No axioms, no holes (reports above). Trusted definitions changed this round: `Outcome`, `base_ok`, `exec`'s
  `Load`/`Store` clauses, `can_execute`; the alignment rule in them rests on 21 probes and 43 generated
  programs on one machine and one kernel.
- The slice's theorems hold on a scratch copy of upstream under the sibling's two patches (not upstream as
  published), with nine patch files outside this copy.
- Option (a) is a convention of this slice only; no executable uses it; its call sequence is not written.
- `ImplementsOn` is a statement without a proof. N3 is not reached. The four helpers in `Owed.antt` are still
  restatements of upstream's.

### Proved, tested, neither (current)

- Proved (checked, files above): everything of rounds 1 to 7 as restated with the alignment hypotheses;
  `opening_runs`, `opening_overflows`; the slice's `a64_follows`, `a64_joins`, `command_runs_a64`,
  `run_command_a64`, `run_owed_a64`, `simple_runs_a64` with X25 under `Rsp`, on the rebased scratch copy.
- Tested on the M2 this round: the table above, the 21 probes, the opening (60 programs, 7 mutants).
- Neither: the bridge from `Opened` to upstream's `IsOpen`; spills, arguments, epilogue, call sequence under
  option (a); `ImplementsOn` for any function; anything about C interop, signals or unwinding under (a).

## Ninth round: the rest of the frame under X25, the bridge to `IsOpen 0`, signals, memory tests (superseded by the tenth round where they differ)

One `antt check --no-cache src`: **57 modules, 807 declarations admitted, 0 not, exit status 0** (six warnings, unused names on `use` lines of older files, as before) (`results/r9-check-nocache.txt`);
`antt report --no-cache src`: verdict accepted, `trust.assumed` empty (no axioms), exit 0 (`results/r9-report.json`). The slice, uncached, on a scratch copy of
upstream under the POWER sibling's two patches (`sh tools/rebase_slice.sh --no-cache`): **library `A64Slice`, 9 modules, 44 declarations admitted, 0 not, exit status 0**
(`results/r9-rebase-slice-nocache.txt`); `antt report` there: accepted, `trust.assumed` empty, exit 0 (the report itself ran from the cache that the uncached check had just written) (`results/r9-slice-report.json`).
Trusted as before: AnTT's kernel and its native number extensions, upstream's definitions that the statements
are about, and the model's own definitions (`src/State.antt`, `src/Exec.antt`, `src/Decode.antt`), which this
round did NOT change (so the corpus replay of round 8 was not repeated). No licence headers anywhere (the lab
adds them later). The sibling's clean-up (the nine names lifted out of the x86-parameterised modules) had not
been reported when this round ended, so no rebase was done this round; `tools/rebase_slice.sh` is unchanged.

New this round: `src/Frame/Rest.antt` (17 declarations), `slice/src/Bridge.antt` (11 declarations),
`tools/gen_conv.py`, `tools/gen_callcost.py`, `tools/vm_run_callcost.py`, the modes `--memory` and the
real-stack blocks of `tools/gen_prog.py`.

### (1) The rest of upstream's frame plan under option (a) (proved in the model; tested on the M2)

`src/Frame/Rest.antt`. Upstream's x86 code (`Statements/Calls.antt`) against the A64 code here; X25 is upstream's
stack pointer, X29 its frame pointer, X8 the result address, and upstream's `word_register` 0..5 (Rdi, Rsi,
Rdx, Rcx, R8, R9) are X4, X1, X2, X3, X5, X6 by the slice's `role` table:

| upstream | here | words |
|---|---|---|
| `spill_registers n`: `mov [rbp-(24+8i)], reg_i` for i < min n 6 | `spills`: `SUB X17,X29,#64`, then six `STR` (X6, X5, X3, X2, X1, X4 at X17, +8, .. +40) | 7 |
| `receive index home`, a word that came in a register | `receiving index depth`: `SUB X17,X29,#(24+8*index)`; `LDR X16,[X17]`; `SUB X17,X29,#depth`; `STR X16,[X17]` | 4 |
| `leave`: `lea rsp,[rbp+8]`; `mov rbp,[rbp]`; `ret` | `leaving`: `ADD X25,X29,#8`; `LDR X29,[X29]`; `LDR X16,[X25]`; `ADD X25,X25,#8`; `BR X16` | 5 |
| `lea r11,[rbp-depth]`; `call rax` | `calling depth`: `SUB X8,X29,#depth`; `SUB X25,X25,#8`; `ADR X16,+12`; `STR X16,[X25]`; `BR X0` | 5 |

Theorems, each in the style of `opening_runs` (the code table holds the words at the program counter; the
model runs them, staying inside them, to a state that the theorem describes; all checked, no holes):

- `spills_runs`: needs X29 ≥ 64 and the 48 bytes from X29 - 64 writable. Memory after is `spilled`: X4, X1,
  X2, X3, X5, X6 at X29 - 24, - 32, .. - 64; every register but X17 unchanged.
  **A difference from upstream, stated:** all six are spilled whatever the number of parameters. The 48 bytes
  are the frame's own spare words, which upstream's `KeepsRest` lets change, and what `IsOpen.spilled` asks
  for index < n then holds for every n; the cost is up to six stores more than upstream's code.
- `receiving_runs`: index < 6, the spare word readable, the home writable; memory after is the old one with
  the spare word stored at X29 - depth; registers unchanged but X16, X17. **Only the whole-word case.** Not
  covered: a parameter passed by address (upstream's second clause of `receive`), a parameter on the stack
  (index ≥ 6), a home smaller than a word, and `receive_all` as a whole (the composition over a plan's
  parameters is not stated or proved; one `receiving` is).
- `leaving_runs`: the 16 bytes from X29 readable, the word at X29 + 8 a multiple of 4. After (`Left`): the
  program counter is that word, X29 is the word saved at X29, X25 is the old X29 + 16 (8 above its value at
  the function's first instruction, as after x86 `ret`), memory unchanged, registers unchanged but X16, X25,
  X29.
- `calling_runs`: the 8 bytes below X25 writable, X0 a multiple of 4. After (`Called`): at the address in X0,
  X25 lowered by 8 with the address after the `BR` stored there (the state x86 `call` leaves, which is what
  `opening_runs` starts from), X8 = X29 - depth, registers unchanged but X8, X16, X25.
- Two new step lemmas with their decode lemmas: `step_adr` (ADR forward) and `step_br` (BR).

NOT proved: the four pieces joined into one theorem about a whole call and return (each theorem's end state
is the next one's start state by inspection only); arguments 7 and up (`pass` with index ≥ 6); `put`,
`keep_result`, `return_code`; anything in upstream's terms about these (the bridge below stops at the opening).

**Test on the M2 (verified, ran it):** `tools/gen_conv.py`, seed 6: 40 programs, each a caller that sets six
argument registers and runs `calling`, a callee that runs `opening`, `spills`, `receiving` for a random one of
the six arguments into a random home, a body that records X29, X25, X8, X16 and overwrites X16, then
`leaving`, and the caller recording X25 and X29 after the return. The whole data area (return address, saved
X29, image address, result address, six spilled words, the home, the recorded registers) is compared with
what the four theorems and `opening_runs` say. The frame pointer is not a multiple of 16 in 19 of the 40, and
the processor's SP is never touched. Result: **40 of 40 pass; 12 of 12 mutants caught** (each mutant changes
one piece of text in a code definition of a copy of `Rest.antt`; 11 fail all 40 programs, the mutant "result
address above the frame pointer" fails 38: with depth 0 it is the same code)
(`results/r9-conv-gen-seed6.txt`, `results/r9-conv-run-seed6-m2.txt`). Two earlier runs of this test failed
on the unchanged code because of mistakes in the generator (an expected value, then two branch distances not
adjusted when the program grew); in those runs "12 of 12 caught" meant nothing. The run reported is the one
after both fixes, on the formatted final file (the generator's copy was compared with `src/Frame/Rest.antt`).

**The return address in memory: the sequence and its cost against BL/RET.** The call is four instructions
where the AAPCS64 has one (`SUB X25`; `ADR X16`; `STR X16,[X25]`; `BR X0` against `BLR X0`), plus the same
`SUB X8` that upstream has as `lea r11`; the return is three (`LDR X16,[X25]`; `ADD X25`; `BR X16`) where a
non-leaf AAPCS64 function has two (`LDP X29,X30,[SP],#16`; `RET`) and a leaf has one. In bytes: 20 for the
call (BL: 4), 20 for `leaving`. Timed on the M2 (`tools/gen_callcost.py`, 2^27 calls of an empty function,
best of 5; `results/r9-callcost-m2.txt`; verified, ran it, on one machine, in a VM, one microbenchmark):

| sequence | one call site | two call sites of one function |
|---|---|---|
| `BL` / `RET` | 0.87 ns per call | 0.72 |
| `BL` / callee saves and reloads X30 / `RET` | 0.87 | |
| X25 sequence, return by `LDR X16`; `BR X16` (**what `leaving` does**) | 0.87 | 1.16 |
| X25 sequence, return by `LDR X30`; `RET` | 4.03 | 3.89 |

So a `RET` that no `BL` went before costs about 3 ns a call on this processor (inferred: its return
prediction misses every time), and that is why `leaving` ends in `BR X16` and nothing here uses X30. With one
call site the X25 sequence costs nothing measurable; with two sites of the same function it is 1.16 against
0.72 ns, the indirect branch being predicted less well than a paired return. A function called from many
sites in turn would be worse than this table shows; that was not measured. The alternative that keeps the
return predictor (`BL` to the callee, whose first instruction stores X30 at [X25 - 8]) would change the entry
state that upstream's proof starts from (the return address would not yet be in memory at the first
instruction), so it is a change to the convention's statement, not to the code only; it is not done here.

### (2) The bridge: from `Opened` to upstream's `HasRegisters` and the fields of `IsOpen 0` (proved on the scratch copy)

`slice/src/Bridge.antt`. For a `Call seat` (the slice's `Activation` on the A64 chip), the model state
`state_of code readable writable call.start.cpu` at the function's first instruction, and a state `t` with
`Opened call.plan.size quads` between them (what `opening_runs` gives), under the two hypotheses that the entry
X25 is at least 24 and below 2^64:

| field of upstream's `IsOpen 0` | lemma here | further hypothesis |
|---|---|---|
| `registers : HasRegisters this s` | `opened_has_registers`, upstream's record itself | none |
| `keeps_incoming` | `opened_keeps_incoming`, written out (upstream's `incoming_words` is private) | none |
| `keeps_rest : KeepsRest s.bytes` | `opened_keeps_rest`, written out; from `opened_keeps` (every byte outside the 24 from frame pointer - 16 is unchanged, which is stronger) | none |
| `saves_rbp` | `opened_saves_rbp` | entry X29 < 2^64 |
| `has_image` | `opened_has_image` | the ADR is `quads` instructions after `linked.start`; `linked.start` < 2^64 |
| `has_result` | `opened_has_result` | entry X8 < 2^64 |
| `spilled` | nothing to prove for count 0 | |

and `opened_keeps_return` (upstream's `IsLaidOut.has_return_address`). The core is
`core_of a64_chip (cpu_of t)`; `frame_pointer`, `entry_core`, `load`, `image_depth`, `result_depth` are
upstream's own. So **every field of `IsOpen 0` is proved for the state after the A64 opening, but the record
`IsOpen 0` itself is not built**, because it cannot be named:

**What waits for the sibling's clean-up, precisely.** Under `executes-threaded.patch`, in
`bootstrap/proof/src/Control/Entering/Opening.antt` the module that holds `KeepsRest`, `is_free`, `in_frame`,
`IsOpen`, `is_laid_out` and the `Reaching` lemmas takes `(x86 : Executes this.host.chip)`, which no A64 chip
can supply. Waiting on it: (i) the record `IsOpen count s` (all seven fields are ready for count 0; it is one
record expression once the name is free); (ii) `KeepsRest` as upstream's name (the statement is proved);
(iii) `is_laid_out`, which turns `IsOpen` into `IsLaidOut this (outermost this) …` and needs `in_frame` and
`is_free` from the same module; (iv) the four helpers restated in `Owed.antt` (round 8). `incoming_words` is
not blocked by the patch but is private upstream (it would need `pub`). Not waiting on the clean-up but not
done: `IsOpen n` for n > 0 (the `spilled` field after `spills`, and the six fields carried across `spills`
and `receiving`; the model theorems are there, the bridge is not); that the hypotheses "< 2^64" hold of a
real entry state (they are assumptions of the lemmas; the slice's `word` view makes them necessary).

### (3) Signals and the X25 stack: the decision

**What upstream's x86 runtime does (read, not run; from the native-backend sibling's `notes/PIPELINE.md` and
upstream's `runtime`, `listing` and `linux` specs in the unmodified copy):** `Start` finds argv, envp and
auxv, calls `sysinfo` and `getrlimit`, maps its own stack region with `mmap` (`MapsStack`), enters it
(`EntersStack`), sets r15 (the limit) and r14 (the thread pointer), sets SIGPIPE to `SIG_IGN` (the one
`rt_sigaction` the Linux spec counts as ordinary: `is_ordinary` in `linux/src/specs/Observe.antt`), calls
main, and `exit_group`s. It installs no signal handler and no alternate signal stack; the spec says "Anything
else, such as a fork, a signal handler or a bad pointer, counts as a crash". Stack overflow is a breakpoint
instruction (the process dies of SIGTRAP), a panic is `ud2` (SIGILL). So on x86 the kernel never builds a
signal frame: no handler exists to run.

**Decision for A64 under option (a):** the X25 stack is its own region, mapped by the runtime as upstream maps
its stack; the processor's SP is left where the kernel put it at process start (the kernel's initial stack,
a multiple of 16) and no compiled code moves it or uses it as a base; the runtime installs no handler, as
upstream; **no `sigaltstack`**. Reasons:

- With no handler installed the kernel writes no signal frame anywhere, so nothing about signals touches the
  X25 stack; this is the same argument as upstream's x86 side makes, and it does not depend on where SP is.
- If a handler were ever installed (by C code linked in later, say), the kernel would build its frame below
  the processor's SP, which is on the kernel's initial stack: mapped, aligned, and disjoint from the X25
  region. `sigaltstack` would add a system call that upstream's `Start` does not make (a new line in the
  observable behaviour that upstream's Linux spec would have to allow) for no gain over that.
- The other choice, the real SP kept below the X25 stack inside the same region, would need SP moved in every
  prologue and epilogue (two more instructions each, and SP must stay a multiple of 16 whenever it is used as a
  base while upstream's frames put X25 at 8 mod 16), and it would put the kernel's writes into the very region
  the proof describes. It buys protection against a handler that the runtime never installs.

**What keeps the model honest.** The model has no signal delivery: its only outcomes are a step, a fault
(`segv`), a misalignment, or an undecodable word, and a fault ends the run. That is faithful exactly as long
as the kernel does not write into the process's memory between instructions, which holds while no handler is
installed. This is an ASSUMPTION about the runtime to be built ("the A64 `Start` installs no handler; only
SIGPIPE → SIG_IGN"), not a theorem; it is the same assumption upstream's proof makes through its Linux spec.
Verified by running: every M2 test of rounds 8 and 9 that uses X25 runs with SP on the kernel's initial stack
and X25 in a separate area (no fault is provoked in those; the fault tests of (4) and (5) show a fault ending
the process with its signal when no handler is installed). Inferred, not
tested: that the kernel writes no user memory for ignored or default-action signals; the A64 forms of
`Overflow` (a `BRK`) and `Panic` (an undefined word) are not written and not in the model's decoder. The
A64 `Start` itself does not exist; `opening_runs` assumes the stack limit in X26 and the 24 bytes below X25
writable, which `Start` would have to establish.

### (4) A real stack in the generated fault programs (tested on the M2)

`tools/gen_prog.py --faults` now gives each block probability 0.08 of pointing SP into the data area
(`ADD SP, X9, #16*j`) and then loading or storing through SP inside the observed bytes, so the positive case
of the alignment rule (SP a multiple of 16, the access succeeds) is generated too. Seed 3, 600 programs: 499
contain such a block (1133 blocks); the model says 229 programs fault and 44 are misaligned;
**M2: 600 pass, 0 fail** (`results/r9-prog-gen-seed3-faults.txt`, `results/r9-prog-run-seed3-faults-m2.txt`;
verified, ran it).

### (5) A load/store corpus (own format; tested on the M2 with four model-mutant controls)

The shared harness cannot express memory records: its `TRACE_FORMAT.md` lists a `mem` member and a guarded
data area only under planned extensions, and its base register "is never 31". **What it would take** (the
harness is not mine to edit): the planned `mem` member in `in` and `out`, a data area whose address is in the
header, a base register (SP included) that the generator may point into it, and a fault record that names
the signal. Until then: `tools/gen_prog.py --memory` writes single load/store programs and
`records.jsonl` in a format of this folder (its header line says it is NOT hx-trace-1): per program the
instruction word, the class, the outcome the model gives, and X1..X8 and the memory cells after.

Seed 9, 1800 programs, every addressing form the model has (unsigned scaled offset; sizes 1, 2, 4, 8; base a
general register or SP; Rt a register or the zero register), both outcomes:

| class | LDR ok / SEGV / BUS | STR ok / SEGV / BUS |
|---|---|---|
| base SP, aligned, in the data area | 199 / 0 / 0 | 201 / 0 / 0 |
| base SP, not a multiple of 16, in the data area | 0 / 0 / 98 | 0 / 0 / 102 |
| base SP, aligned, unmapped | 0 / 100 / 0 | 0 / 100 / 0 |
| base SP, not a multiple of 16, unmapped | 0 / 0 / 97 | 0 / 0 / 103 |
| base a register, in the data area, any alignment | 183 / 0 / 0 | 217 / 0 / 0 |
| base a register, in the text | 95 / 0 / 0 | 0 / 105 / 0 |
| base a register, unmapped | 3 / 103 / 0 | 3 / 91 / 0 |

**M2: 1800 pass, 0 fail** (499 SIGSEGV and 400 SIGBUS, as the model says)
(`results/r9-memory-corpus-gen-seed9.txt`, `results/r9-memory-records-seed9.jsonl`,
`results/r9-memory-corpus-run-seed9-m2.txt`; verified, ran it). Controls, the same corpus against a changed
model: no alignment rule, 400 fail; a store with Rt = 31 stores SP, 13 fail; the load offset not scaled, 42
fail; a store checks the read right, 105 fail (`results/r9-memory-corpus-model-mutants-m2.txt`). Limits: the
unscaled-offset control is weak (memory beyond four cells is mostly zero); accesses just past the end of the
data area are not generated (the real page is larger than the model's rights there); one machine, one kernel.

### Assumptions and limits of this round, in one place

- No axioms, no holes (reports above). No trusted definition changed this round.
- The bridge lemmas hold on a scratch copy of upstream under the sibling's two patches (not upstream as
  published), and carry "< 2^64" hypotheses on entry registers.
- The record `IsOpen 0` is not built (see (2)); `ImplementsOn` is still a statement without a proof; N3 is
  not reached.
- The frame pieces are proved one by one, not joined; `receive_all`, stack arguments and by-address
  parameters are not covered; all six registers are spilled always.
- No handler is installed: an assumption about a runtime that is not written.
- Option (a), the BR X16 return and the six-spill choice are provisional; each is one definition.

### Proved, tested, neither (current)

- Proved (checked, files above): everything of round 8; `spills_runs`, `receiving_runs`, `leaving_runs`,
  `calling_runs`, `step_adr`, `step_br`; on the scratch copy, `opened_has_registers` and the six written-out
  fields of `IsOpen 0`, `opened_keeps`, `opened_keeps_return`.
- Tested on the M2 this round: the whole call (40 programs, 12 mutants), the call cost, the fault programs
  with a real stack (600), the memory corpus (1800, four controls).
- Neither: `IsOpen 0` as upstream's record; `IsOpen n`, n > 0; a whole call as one theorem; `receive_all`;
  the A64 `Start`, `Overflow`, `Panic`; `ImplementsOn` for any function; C interop and unwinding under (a).


## Tenth round: one call-and-return theorem, `IsOpen n`, `receive_all`, the entry in upstream's terms, the runtime routines, the rebase (superseded by the eleventh round where they differ)

One `antt check --no-cache src`: **60 modules, 842 declarations admitted, 0 not, exit status 0** (six warnings, unused names on `use` lines of older files, as before) (`results/r10-check-nocache.txt`);
`antt report --no-cache src`: verdict accepted, `trust.assumed` empty (no axioms), exit 0 (`results/r10-report.json`). The slice, uncached, on a scratch copy of
upstream under the POWER sibling's two RunsX86 patches (`sh tools/rebase_slice.sh --no-cache`): upstream's `Control/Running.antt` (14) and `Control/Entering.antt` (19) admitted there, then **library `A64Slice`, 14 modules, 71 declarations admitted, 0 not, exit status 0**
(`results/r10-rebase-slice-nocache.txt`); `antt report` there: accepted, `trust.assumed` empty, exit 0 (the report ran from the cache that the uncached check had just written) (`results/r10-slice-report.json`).
Both checks were run on the final files (after formatting); the two M2 tests were then generated again from those files with new seeds and run again (`results/r10-call-m2-seed6.txt`, `results/r10-start-m2-seed7.txt`: same outcome as the first runs).

Trusted as before: AnTT's kernel and its native number extensions, upstream's definitions that the statements
are about, and the model's own definitions (`src/State.antt`, `src/Exec.antt`, `src/Decode.antt`), which this
round did NOT change (so the corpus replay of round 8 was not repeated). No licence headers anywhere (the lab
adds them later). The provisional choices of round 9 stand and each is still one definition: the return is
`BR X16` (`leaving`), all six argument registers are spilled (`spills`), the X25 stack is its own mapped
region with no handler (`start`).

New files: `src/Frame/Whole.antt` (17 declarations), `src/Frame/Routines.antt` (6), `src/Proc/Convention.antt`
(12); `slice/src/Plain.antt`, `Spilled.antt`, `Receive.antt`, `Opens.antt`, `Enters.antt`;
`tools/gen_call.py`, `tools/gen_start.py`, `tools/vm_run_start.py`. Changed: `slice/src/Bridge.antt`,
`slice/src/Owed.antt`, `slice/src/Target.antt` (comment), `tools/rebase_slice.sh`.

### The rebase onto the sibling's cleaned patches (scripted; checked)

`tools/rebase_slice.sh` now applies, from `ppc64-model/patches/neutral-follows/` (read, never written),
`neutral-follows.RunsX86.patch` (sha256 `a99995c9030adee6483f761ba9bd2eb2e2ce8165f4d0c4d00e3a611f987c5daa`)
then `executes-threaded.RunsX86.patch` (sha256
`21eb69e5093a4ebebf6bc910d3a4d29d8d750da6094d4075aeee7a3e2f24de92`). The round-8 pair can still be named with
`SIBLING_PATCH_FILES`. The record is `RunsX86` now; nothing in the slice names it. As before, the patch touches
nine files of upstream's runtime theory that my copy of upstream does not hold (its `build/mounts` is not
populated); the script lists them and leaves them out, and nothing the slice imports needs them.
The optional `in-frame-pub.RunsX86.patch` is NOT applied and not needed: the slice uses `is_laid_out`, which
calls `in_frame` inside upstream's own module. `incoming_words` was already public.
First the unchanged round-9 slice was checked on the new pair, uncached: 9 modules, 44 declarations, exit 0
(`results/r10-rebase-RunsX86-nocache-first.txt`). Verified (ran it).

What the clean-up let me drop or build:
- `slice/src/Owed.antt`: the four private helper copies are gone; it imports upstream's `station_of`, `is_at`,
  `still_has_registers`, `is_aside` (5 declarations now).
- `slice/src/Bridge.antt`: `opened_is_open` is upstream's record `IsOpen 0` for the state after the A64
  opening, and `opened_is_laid_out` is upstream's `IsLaidOut`, by upstream's own `is_laid_out`.

### (1) One call-and-return theorem (proved in the model's processor level; tested on the M2, 13 mutants)

`src/Proc/Convention.antt`, `runs_call`, in upstream's `Reaches` over the A64 `Processor`: the caller's
`calling depth`; in the callee `opening size quads over`, `spills`, `receiving index d`, the framed code of any
command c that the compiler covers (`performs_framed`), `returning rdepth`, `leaving`. Conclusion (`Returned`):
the program counter is at the instruction after the call; X25 and X29 are as before the call; **X0 is the word
at the callee's frame pointer - rdepth** (upstream's convention: the result word in Rax, whose role X0 has;
`returning` is upstream's `put Rax (word_at depth)`); memory is exactly upstream's
`after frame c (entry_mem ...)`, where `entry_mem` is the memory the call, the opening, the spills and the
one received argument leave (`body_mem` of `src/Frame/Whole.antt`); X18 and up but X25, X27, X29 are as they
were; the processor's SP is unchanged. The caller's side of the result, `keeping` (upstream's `keep_result`:
store X0 at X29 - depth), is a separate model theorem `keeping_runs` (two instructions), not inside
`runs_call`.

Hypotheses of `runs_call`, all of them: the seven pieces are in the image at their addresses; the 80 bytes
below the caller's X25 may be read and written by a plain instruction, so may the home, and the result's
place be read; the command's rights are within a plain instruction's and do NOT allow writing the 24 bytes
below the caller's X25 (the image's address, the saved frame pointer, the return address: that is how
`leaving` is known to read back what `calling` and `opening` wrote); c can run (upstream's `CanRun`) in
`entry_mem`; the stack limit leaves room (the overflow branch is not in this theorem); number bounds
(X29 < 2^64, 104 <= X25 < 2^63, X26 < 2^63, sizes and depths below 4096, 72 <= d, addresses below 2^64,
alignment of the two program counters); upstream's `Fits` for the callee's frame; `Compiles c`.
Limits: ONE register argument is received (index < 6, a whole word); the body is a command, not MIR; nothing
here is in upstream's `From` (that is (2) and (5), on the scratch copy).

M2 test, `tools/gen_call.py` (seed 4, 30 cases, 14 variants, 420 programs of 81 words): caller, call,
`keeping`, callee with a body that adds a number to the received argument into the result's home and copies
one spare word to a static item (so the image's address in the frame is used). Expected memory is computed by
`antt nf` from upstream's `after` over `body_mem`, plus the `keeping` store and three recorded registers.
Unchanged source: 30 of 30 pass; 13 text mutants (spills, leaving x3, calling x2, receiving x2, returning x2,
keeping x2, the framed prefix) each fail 30 of 30 (`results/r10-call-m2-seed4.txt`). Verified (ran it).

### (2) `IsOpen n`, `receive_all`, stack arguments, small homes (proved on the scratch copy)

- `slice/src/Spilled.antt`, `spilled_is_open`: from upstream's `IsOpen 0` of a core that the model state shows,
  after the model's `spills` the state is upstream's `IsOpen count` **for every count** (the A64 code always
  spills six). `spills_run_a64` is upstream's `runs_spills` in upstream's `From`.
- `slice/src/Receive.antt`: upstream receives arguments with a COMMAND of its word language
  (`receive_all plan count`: per parameter a copy of the home's size from a spare word, or from the caller's
  stack above the frame pointer for index >= 6, through the address for a value that is not a word). So the
  A64 code for all of it is the framed code of that command, already proved: `receive_all_compiles` (the A64
  compiler covers every command `receive_all` gives) and `receives_a64` (upstream's own `receives_all` joined
  to `run_command_a64`): from `IsOpen (length parameters)` to upstream's `Ready` for the body.
  `spills_and_receives_a64` composes the two. **Stack arguments (index >= 6), homes smaller than a word and
  by-address parameters are covered on the callee's side by this theorem**, with no new code.
- What is NOT covered: the CALLER's side of stack arguments (upstream's `pass` for index >= 6 writes them at
  its stack pointer before the call; no A64 code or theorem for that, so `HasArgument` for them is assumed
  through upstream's `IsOwnEntry`); `receiving` of `src/Frame/Rest.antt` (one register argument, a whole
  word) is now only the model-level stand-in used in `runs_call` and its M2 test.
- No M2 run is specific to `receive_all` commands: their code is the command compiler's, tested in rounds
  5 to 7 (copy, load, below, above all covered there). Inferred, not run this round.
- Hypothesis upstream does not need: the six argument registers hold numbers below 2^64 (the slice shows a
  register that is not below 2^64 as 2^64 - 1, while the spill stores its low 64 bits).

### (3) The "< 2^64" hypotheses of the bridge

- **Discharged**: the entry stack pointer (X25) below 2^64 and at least 24: `top_bounds` in
  `slice/src/Bridge.antt` derives both from upstream's `is_ordered` (the frame is inside the stack and below
  2^47) and the slice's `word`. They are no longer module hypotheses. In `Opens.antt` the limit register X26
  is bounded the same way from upstream's `has_limit`.
- **Discharged on the caller's side, in the model**: `called_words` (`src/Frame/Whole.antt`): after `calling`
  from a state with X29 < 2^64, the callee's X29 and X8 are below 2^64. Not yet joined to the slice (the
  slice has no A64 call statement yet).
- **Still hypotheses**, and why: entry X29 (Rbp) and X8 (R11) below 2^64, and the six argument registers:
  upstream's `IsStart`/`IsOwnEntry` say nothing that bounds the caller's frame pointer or a word argument,
  because on x86 a register is a word by the chip; with the slice's view (`word`, saturating) the facts about
  the view do not bound the model's number. `linked.start < 2^64`: not derived (upstream has it below 2^47
  somewhere in `Host`; I did not find a public lemma). The root cause is one design point: the model's
  registers hold any natural number. A model invariant "every register is below 2^64, kept by every step"
  would remove all of these at once; it does not exist yet.

### (4) A64 `Overflow`, `Panic`, a `Start` sketch; the native backend's convention against option (a)

`src/Frame/Routines.antt`: `overflow_routine` = BRK #0, `panic_routine` = the permanently undefined word 0
(upstream: one x86 breakpoint, one undefined instruction; upstream's proof never runs them, being at the
overflow routine's entry ends the run). `stops`: the model's run stops at either word (it decodes neither;
it does not tell SIGTRAP from SIGILL). `start region quads to_panic` is a SKETCH with nothing proved of it
(the model gives a supervisor call no meaning): mmap of a region, top 4096 bytes the thread's block (X28),
X25 below it, X26 = region + 4112 (upstream's reserve), X29 = 0, `calling 0` of the function, exit_group
with X0. It does not do upstream's arguments/environment/stack-size/settings work.

M2 test, `tools/gen_start.py` (seed 5, 30 cases x 6 variants; whole ELF files, no register set before
`start`): bodies that return a number (exit status must be it), that recurse for ever (must die of SIGTRAP
through the opening's limit test), that branch to the panic routine (SIGILL). Unchanged: 30 of 30; five
mutants caught (read-only region and wrong X25: 30 of 30 fail; overflow routine = undefined word, limit
outside the region, panic routine = breakpoint: the 10 programs of the kind concerned fail)
(`results/r10-start-m2-seed5.txt`). Verified (ran it).

**A finding from the first run (verified, ran it; that output was overwritten by the rerun):** with an
address hint of 0, Linux in the M2's VM gave the region an address NOT below 2^47 (48-bit user addresses),
and all 20 non-panic programs went to the panic routine through the start's own test. Upstream's proofs take
every address to be below 2^47 (x86-64's user space; `is_low`, `Fits`). So on A64 Linux (a) every mapping
the runtime asks for needs an address hint below 2^47 (the sketch asks for 2^36), and (b) the first stack
that Linux gives a process is above 2^47 there, so code that uses the kernel's stack as upstream's stack
cannot meet upstream's `is_low` at all. That is a second reason for option (a)'s own region.

The native-backend sibling's working A64 convention (read: `native-backend/src/Runtime.antt`, `src/Calls.antt`,
`targets/a64/Machine.antt`; nothing copied) against option (a):

| | native backend (runs on the M2) | option (a) (proved pieces) |
|---|---|---|
| upstream's stack pointer | SP, kept a multiple of 16 | X25; SP left where Linux put it |
| call / return | BLR X9 / RET through X30; the prologue stores X29 and X30 | ADR X16 + store at [X25 - 8] + BR X0 / load + BR X16 |
| frame layout | [fp] caller's fp, [fp + 8] return address, [fp + 16 + 8n] stack arguments | the same three (upstream's) |
| word at depth 8 | unused | the image's address (upstream's) |
| image | X27 set once by Start, never written | X27 reloaded from [fp - 8] before each command (`framed_code`) |
| arguments | X0 .. X5 | X4, X1, X2, X3, X5, X6 (the roles of rdi, rsi, rdx, rcx, r8, r9) |
| result / its address / callee | X0 / X10 / X9 | X0 / X8 / X0 |
| thread, limit | X28, X26 | X28, X26 |
| work registers | X1 .. X8, X16, X17; temporaries in 256 bytes above SP | X1 .. X15, X16, X17; no temporaries in memory |
| overflow test | computed with the word compiler's operators; jump through the image register | SUB, CMP, CSET, CBZ relative |
| Overflow / Panic | BRK #0 / UDF #0 | the same two words |
| frame size | any (a constant in four instructions) | size + 8 < 4096 |
| below the stack pointer | nothing kept | nothing kept below X25; SP never moved |
| stack memory | the kernel's first stack (above 2^47 on this VM) | a mapped region below 2^47 |

What must become the same code: the frame layout already is. Cheap to align either way: argument registers,
result-address and callee registers (one table: `role` here, `argument`/`result_address` there). Real
decisions: (i) SP against X25 with the return address in X30 against on the stack. The proved pieces need
upstream's `Rsp` to be a register the model can move freely with unaligned intermediate values (X25);
the native backend avoids that by never having SP off 16 and paying 256 bytes of temporaries. (ii) The image:
a fixed X27 is simpler and is what upstream's `Station` wants only as a memory word; `framed_code`'s reload
costs two instructions per command and could be dropped if X27 were proved never written. (iii) The limit
of 4095 on the frame size here must go (a constant load as there). (iv) The 2^47 bound above.

### (5) Towards upstream's `Implements`: the entry in upstream's own terms (proved on the scratch copy); NOT reached

- `slice/src/Plain.antt`, `plain_runs_a64`: a run of the model through plain instruction words that the image
  holds, in upstream's `From`. This is the piece that lets A64 code that is not a command's code stand where
  upstream steps through x86 instructions.
- `slice/src/Opens.antt`: `opening_reaches_a64` (the entry state reaches, in upstream's `Reaches`, what is
  reached from every `IsOpen 0` core after the A64 opening) and `entering_reaches_a64` (the same through the
  spills, to `IsOpen count`).
- `slice/src/Enters.antt`, **`enters_a64`: upstream's `prologue_runs` after its test, for A64 code**: from the
  state at a function's entry, with the image holding the opening, the spills and the framed code of
  `receive_all`, to upstream's `Ready this (outermost this) (get_elem? arguments) start.memory`. With
  `simple_runs_a64` (round 7) a statement that is one command then runs from `Ready` to `Ready`.
- Hypotheses of `enters_a64` beyond upstream's: the frame's size + 8 < 4096; entry X29, X8 and the six
  argument registers below 2^64; the thread pointer not 2^64 - 1; where the opening is in the image
  (`pc - 4 * quads = linked.start`, `linked.start < 2^64`, distances below 2^18). The slice's `Call` carries
  upstream's `has_room`, so this is the case in which the frame fits.

**`ImplementsOn` is still a statement without a proof. Where it stalls, exactly:**
1. Upstream's `Implements` is a `Simulation` (`bootstrap/proof/src/Functions.antt`, `simulates`,
   `body_simulates`): an invariant kept over steps, with `Progresses`, calls and exits. Its helper lemmas
   (`begins`, `overflows`, `unless_fault`, `past_tables`, `has_room_if`, `from_state` in
   `Control/Entering.antt`; `progresses`, `forgets`, `IsRunning` in `Functions.antt`) are not `pub` and stand in
   `x86`-parameterised blocks. The sibling's clean-up left exactly such names in place (79 non-public
   declarations that do not use `x86`). Without them public I would have to copy them, which I did not do.
   REQUEST for the POWER sibling / coordinator: make those of them that do not use `x86` public and move them
   out (at least `begins`, `overflows`, `overflow_is_low`, `unless_fault`, `past_tables`, `has_room_if`,
   `from_state`, `progresses`, `forgets`).
2. The branch to the overflow routine is proved in the model (`opening_overflows`, round 8) but not joined to
   upstream's abort (`host.entry overflow`).
3. The return: `returning` and `leaving` are proved in the model; upstream's `function_ending` / `IsExit` for
   them is not written in the slice.
4. The slice's `Seat` still assumes `target ≡ x86_64` (`is_for_x86`). The native-backend patch's `aarch64`
   target is said to equal `x86_64` field for field; not tried (no integer layout reached).

### Assumptions and limits of this round, in one place

- No axioms, no holes (reports above). No trusted definition changed this round.
- Everything in `slice/` holds on a scratch copy of upstream under the sibling's two RunsX86 patches, not on
  upstream as published.
- `start` is unproved; it and the two routines are tested only by the 180 programs above.
- `runs_call` receives one register argument and has a command for a body; the overflow branch is outside it.
- Hypotheses listed under (1), (2), (3), (5). The "< 2^64" ones on entry registers are artefacts of the
  model, true of any real machine state.
- No handler is installed; SP is not used by compiled code: assumptions about a runtime that is a sketch.

### Proved, tested, neither (current)

- Proved (checked, files above): everything of round 9; `runs_call`, `returning_runs`, `keeping_runs`, the
  frame read-back lemmas, `spilled_reads`, `called_words`, `stops`; on the scratch copy: `opened_is_open`,
  `opened_is_laid_out`, `top_bounds`, `spilled_is_open`, `spills_run_a64`, `receive_all_compiles`,
  `receives_a64`, `spills_and_receives_a64`, `plain_runs_a64`, `opening_reaches_a64`, `entering_reaches_a64`,
  `enters_a64`.
- Tested on the M2 this round: the whole call with result word (30 x 14 programs), the start sketch and the
  two routines (30 x 6 programs).
- Neither: `ImplementsOn` for any function; the overflow branch and the return in upstream's terms; the
  caller's side of stack arguments; a proof of `start`; C interop and unwinding under (a).

## Eleventh round: registers below 2^64 by construction, upstream's `prologue_runs` for A64 with both branches, the shared `Seat`/`Owed`, the target, the 2^47 measurements (superseded by the twelfth round where they differ)

One `antt check --no-cache src`: **61 modules, 911 declarations admitted, 0 not, exit status 0**
(`results/r11-check-nocache.txt`); `antt report --no-cache src`: verdict accepted, `trust.assumed` empty (no
axioms), exit 0 (`results/r11-report.json`). The slice, uncached, on a scratch copy of upstream under the POWER
sibling's THREE patches (`sh tools/rebase_slice.sh --no-cache`; `neutral-follows.RunsX86.patch` sha256
`a99995c9…5daa`, `executes-threaded.RunsX86.patch` `21eb69e5…de92`, `public-helpers.RunsX86.patch`
`d482acee…8375`): upstream's `Control/Running.antt` (14) and `Control/Entering.antt` (19) admitted there, then
**library `A64Slice`, 16 modules, 78 declarations admitted, 0 not, exit status 0**
(`results/r11-rebase-slice-nocache.txt`); `antt report` there: accepted, `trust.assumed` empty, exit 0
(`results/r11-slice-report.json`; it ran from the cache the uncached check had just written). Both checks ran
on the final files, after formatting. No licence headers anywhere (the lab adds them later).

**Not proved: `Implements`.** It is not closed and no M2 run of a whole function in upstream's terms was made
this round; what is missing is listed at the end of this section. Nothing in this round produces new code,
so no new code ran on the M2; the only M2 work is the address-layout measurement of stage 4.

### Stage 1. Registers are below 2^64 (proved), and the hypotheses that said so are gone

- **Model change (trusted definitions changed):** BL and BLR now store `(pc + 4) % 2^64` in X30
  (`src/Exec.antt`, two lines); before, the link was the unreduced number. The corpus replay was run again on
  the final tree: seed 1, 78,738 of 78,738 records agree, exit 0 (`results/r11-replay-seed1.txt`). The corpus
  holds no BL or BLR record, so the two changed lines are NOT exercised by it; seed 2 and the mutation control
  were not repeated. `step_bl`, `step_bl_back`, `step_blr` take `s.pc + 4 < 2^64`.
- **THEOREM (`src/Width.antt`, 68 declarations).** `Narrow s`: X0..X30 and SP of s are below 2^64.
  `exec_kept`: every instruction form of the model keeps it (for a decoded instruction: `fine_decode` shows
  that what `decode` returns has the shape `exec_kept` asks of loads and bitfield moves); `word_keeps`,
  `step_keeps`, `steps_keep`: one word, one step, any number of steps. No hypothesis but `Narrow` of the
  state before.
- **The processor (trusted definition changed):** `Registers` of `src/Proc/Processor.antt` has a field
  `narrow` (the registers are below 2^64); `cpu_of` takes the proof; `Step` gives it for the state after.
  `MayRun` is unchanged, and **THEOREM `may_step`**: whenever `MayRun` holds there is a `Step`, so narrowing
  the states removes no step of the processor (the proof is `word_keeps`). This is the design chosen over the
  POWER sibling's "show the registers modulo 2^64": that would have restated every model lemma; here the
  model's lemmas are unchanged and only the lifting lemmas thread a proof (`fit`).
- **Removed from the slice:** the saturating `word` view and `word_small`, `word_exact`, `word_is`
  (`view` is the plain register now); the hypotheses "entry X29 < 2^64", "entry X8 < 2^64", "X1..X6 < 2^64",
  `wrap thread_pointer + 1 < 2^64`, and the thread-pointer half of `Asks`. `Asks` is now only `Low` (a plain
  instruction's rights reach no address from 2^64 - 1 on), and `asked_a64` proves it for every station.
- **Still hypotheses** (none about register sizes): `plan.size + 8 < 4096`; the entry at a multiple of 4,
  `quads` words after the image's start; `quads + 8 ≤ 2^18`, `over < 2^18`, `4 * quads ≤ pc`, the end of the
  code below 2^64; `linked.start < 2^64` in `opening_runs_a64`/`enters_a64` (in `prologue_runs_a64` it is
  derived from upstream's `places_fit`).

### The shared `Seat` and `Owed` (clean swap; done)

`slice/src/Seat.antt` is now three abbreviations of RattleNeutral.Seat at the A64 chip (`host_of`, `Call`,
`activation_of`); `run_command_a64`, `run_owed_a64` and `simple_runs_a64` are RattleNeutral.Owed's
`run_command`, `run_owed`, `simple_runs` at the framed A64 backend with `asked_a64`. What had to change on my
side: `a64_joins` is `unfoldable pub` and `saved_same` `pub` (`slice/src/Runs.antt`), because the shared
statements are in terms of `joins.Covers`, `joins.Asks`, `backend.Placed`, which must compute. Nothing differs
in the statements. The files before the swap are in `…/rattle-a64-model/r11-pre-swap/`.

### Stage 2. The overflow branch joined to upstream's abort (proved); the return NOT joined

- **THEOREM `opening_overflows_a64`** (`slice/src/Overflows.antt`; `overflows_from_a64` is the same in
  upstream's `From`): at a function's own entry, if the image holds the A64 opening and
  X25 - (size + 8) < X26, the entry state reaches the goal in upstream's `Reaches`: the model runs four
  instructions to the overflow routine's entry (`opening_overflows`), and there upstream's own `overflows`
  (made public by the third patch) gives `aborts`. Hypotheses beyond upstream's: `size + 8 < 4096`, alignment,
  `over < 2^18`, the end below 2^64, and that `over` lands where upstream's `places` puts `Runtime.Overflow`.
- **THEOREM `prologue_runs_a64`** (`slice/src/Prologue.antt`): upstream's `prologue_runs` for the A64 code,
  from `IsOwnEntry` and `Planned` only (no `Call` assumed): both branches of the stack test (`by_test` on
  upstream's `has_room` inequality), upstream's `begins` (MIR passes its reserves and faults unless the call
  is well typed), then `entering_runs_a64` and `receives_a64`, to upstream's `Ready` for the body in the
  activation that upstream's own `activation_of` builds, with MIR's tree at the body. For this
  `slice/src/Bridge.antt` and `Opens.antt` were restated in upstream's `From` for any registers that show the
  entry's core and any thread (`opening_runs_a64`, `entering_runs_a64`); the `Reaches` forms remain.
  Names of the third patch used: `overflows`, `begins`. Not needed after all: `has_room_if`,
  `overflow_is_low`, `unless_fault`, `past_tables` (inside `begins`), `progresses`, `forgets`, `IsRunning`
  (they are for a body with calls; see below).
- **Not done: `returning`/`leaving` to `function_ending`/`IsExit`.** Upstream's `function_ending` is
  `return_runs` (`Control/Returning.antt`), all of whose helpers are private and inside a block that takes
  `x86`: `is_out` (builds `IsExit`), `IsLeaving`, `HasResult`, `HasGone`, `signature`, `has_passing`, `limits`,
  `same_result`, `as_declared`, `is_hidden`, `Reaching`; and its input `Returns` (`Control/Position.antt`)
  carries upstream's x86 `Code` placed in `linked.text`. None of them uses an x86 instruction except `leaves`,
  `by_word`, `by_place`, `returns`, `return_runs` (`step x86`, `puts_word x86`, `run_command x86`). **These
  wait for a fourth patch** (public, outside the `x86` block): the eleven names above, and `frame_at_exit`.
  With them the A64 `leaves` is `leaving_runs` plus `is_out`.

### Stage 3. `target ≡ x86_64` (checked on a separate scratch copy)

The native-backend sibling's patch 0001 (sha256 `ed4e6ad1…b96c`) applied to a copy of upstream's language
library only (`…/rattle-a64-model/scratch-target/`; test files in `tools/target-test/`):
`aarch64 ≡ x86_64` **holds by `refl`** (the two records have the same fields; 4096-byte pages), checked
uncached; control: `power64le ≡ x86_64` by `refl` is rejected (`4096` against `65536`)
(`results/r11-target-refl.txt`). What it buys: `Seat.is_for_x86` is met by a program whose target is
`aarch64`, and upstream's lemmas take the equation, never the name, so nothing needs the literal `x86_64`.
What it does not buy: a kernel with 16 or 64 KiB pages. The sibling's proposed `target ≡ lp64le page` with
`4096 ≤ page` suits A64 (it covers 4, 16 and 64 KiB) and would make the hypothesis read honestly.
Verified (ran it) for the `refl`; the rest inferred from reading.

### Stage 4. The 2^47 finding, measured on the M2 VM (verified, ran it)

Kernel 7.0.0-44-generic aarch64, `CONFIG_ARM64_VA_BITS=48`, 4 KiB pages: user space is 2^48
(`results/r11-m2-va-layout.txt`, `tools/m2_va_layout.py`).

| layout | un-hinted `mmap` | vdso | initial stack |
|---|---|---|---|
| default | 0xf028f7ab0000 (above 2^47) | 0xf028f852b000 | 0xfffffff60000 |
| `setarch -R` | 0xfffff7530000 (above) | 0xfffff7ffa000 | ends at 2^48 |
| `setarch -L` or `ulimit -s unlimited` | 0x503cca1c1000, 0x5d4508621000 (below 2^47) | below | 0xffffcdbd3000 (above) |
| any | hint 0x700000000000 honoured; `MAP_FIXED_NOREPLACE` honoured | | |

Upstream's 2^47 is in its specifications, not only its proofs (197 occurrences in my copy): what is mapped is
below 2^47 (`IsWellFormed.is_mapped`, function/Agreement.antt), the stack region ends below it
(threads/Build.antt `has_stack`), readable addresses (execution/Environment.antt), the linker's
`in_user_space`, the return address (`IsUserAddress`), and x86's `goto`.
A real A64 process **can** meet: everything about memory the program maps itself (with an address hint, as
`start` does for the X25 stack, or under the legacy layout where every un-hinted mapping lands near 2^46) and
about the image (linked at 0x400000). It **cannot** meet, on a 48-bit kernel, any statement that covers the
kernel's own choices under the default layout: the initial stack is always just below 2^48 (no personality or
rlimit moves it; verified for `-R`, `-L`, unlimited stack), and un-hinted mappings and the vdso are above
2^47 unless the legacy layout is on. Options: (a) hint every mapping and never touch the initial stack (what
`start` does; the theorem then speaks only of what the program maps); (b) require the legacy layout
(`personality(ADDR_COMPAT_LAYOUT)` or an unlimited stack rlimit) for the un-hinted mappings: it does not fix
the initial stack; (c) generalise the bound as a patch (a `user_top` of the target: 2^47 for x86_64, 2^48
here), which is the honest one and touches those specification files. The POWER sibling reports all of its
mappings below 2^47 on the Talos, so this is A64-specific.

### Stage 5. `Implements`: NOT closed. What exists and what is missing

Exists, in upstream's terms: the entry to `Ready` for the body (`prologue_runs_a64`, both branches), a
statement that is one command (`simple_runs_a64`), the statement `ImplementsOn` (`slice/src/Target.antt`).
Missing: (1) the return to `IsExit` (stage 2, waits for the fourth patch); (2) the walk over the body:
upstream's `body_correct`/`statement_correct`/`Continues`/`Position`/`Spans` are stated over upstream's x86
`Code` in `linked.text`, so the one-assignment-and-return body needs its own small walk from MIR's tree
(`run_body … >>= returned_value`) to `simple_runs_a64` and the return; (3) then `Simulation` with the
invariant `start ≡ now` (as upstream's `stub_simulates`), which needs nothing more for a body without calls.
No M2 run was made for stage 5 because there is no theorem for it to accompany.

### Assumptions, complete

No axiom, no hole. Trusted: AnTT's kernel and native number extensions; upstream's definitions; the model's
definitions (`State`, `Exec` with this round's BL/BLR change, `Decode`); the processor (`Processor.antt`, with
the narrow `Registers`); the sibling's three patches to upstream (read from its folder, applied by script to a
scratch copy only); the provisional choices of round 9, each still one definition.


## Twelfth round: the return's input record, the body walk, `Implements` modulo ONE named hypothesis, the whole function on the M2 (superseded by the thirteenth round where they differ)

One `antt check --no-cache src`: **61 modules, 911 declarations admitted, 0 not, exit status 0**
(`results/r12-check-nocache.txt`); `antt report --no-cache src`: accepted, `trust.assumed` empty, exit 0
(`results/r12-report.json`). `src` did not change this round. The slice, uncached, on the scratch copy of
upstream under the POWER sibling's three patches (`sh tools/rebase_slice.sh --no-cache`, same three sha256 as
the eleventh round): **library `A64Slice`, 18 modules, 89 declarations admitted, 0 not, exit status 0**
(`results/r12-rebase-slice-nocache.txt`); `antt report --no-cache` there: accepted, `trust.assumed` empty,
exit 0 (`results/r12-slice-report.json`). Both on the final files, after formatting; the files in `slice/src`
and `src` are byte-identical to the checked scratch copies. No licence headers anywhere (the lab adds them
later). The fourth patch (upstream's `Returning.antt` names) was not announced when the round closed
(sibling README last changed 03:43, no such patch file), so the return join is still a hypothesis.

### (1) The A64 input record for a return, and the body walk (`slice/src/Walk.antt`; proved on the scratch copy)

- `ReturnsA64 scope value memory pc s`: upstream's `Returns` (bootstrap/proof/src/Control/Position.antt) with
  the A64 code in place of upstream's x86 `return_code`. Fields: `source`, `locals`, `depth`;
  `is_word result_type ≡ true`; `as_word context plan source ≡ some (word_at depth)` (upstream's own
  function: the operand is a word in the frame); `depth < 4096`; the image holds
  `returning depth ++ leaving` at `pc`; upstream's `reads` and `ready` unchanged. Narrower than upstream's
  record: no constant operand, no `address_at`, no result returned through memory.
- `ReturnJoin goal`: the statement of upstream's `return_runs` (Control/Returning.antt) with `ReturnsA64`
  for `Returns`, all else upstream's own vocabulary (`Scope`, `Heap`, `has_type`, `IsExit`, `At … (pure
  value)`). **Not proved.**
- THEOREM `body_runs_a64`: for `statement ⨾ return source ⨾ skip` with `late_method statement ≡ none`,
  `simple … statement ≡ some command`, `Compiles command`, the statement's framed code at `from`, the
  return's code after it, `ReturnJoin goal`, the exit continuation, and `Ready this (outermost this) locals`:
  `At this goal start.frames (run_body context types body locals >>= λ flow. or_fault (returned_value …))`.
  The walk uses upstream's moves only (`regrouped`, `unless_fault`, `along`, `at_fault`, `bind_found`,
  `pure-bind`): the statement by `simple_runs_a64`; the return as upstream's `return_correct`; the end as
  upstream's `function_ending` (a result of the wrong type faults in MIR). It uses `ReturnJoin` exactly
  once.

### (2) `Implements` for A64 modulo one hypothesis (`slice/src/Simulates.antt`; proved on the scratch copy)

- THEOREM `implements_a64 : (seat) (f) → (∀ site start, callee.id ≡ f → (own : IsOwnEntry …) → Laid site
  start own) → ReturnRuns seat → ImplementsOn seat f`. `ImplementsOn` is upstream's `Implements` unchanged
  (`slice/src/Target.antt`).
- The simulation is upstream's `stub_simulates` shape: invariant `start ≡ now`, kept by one run from entry
  to exit (`prologue_runs_a64`, both branches of the stack test, then `body_runs_a64`), goal
  `IsExit ⊎ (BothMoved × ((start ≡ next) ⊎ CallsThen …))`; `IsEntry` to `IsOwnEntry` as upstream's
  `simulates` (no instances in a seat).
- **What is not proved, all of it:**
  1. `ReturnRuns seat` = `ReturnJoin` for every call and goal: the return join (from a core `Ready` at
     `returning depth ++ leaving` with the tree at `pure value`, the goal is reached once `IsExit` holds).
     ONE hypothesis. It closes when upstream's private helpers of `Returning.antt` are public (fourth patch
     asked for: `is_out`, `IsLeaving`, `HasResult`, `HasGone`, `signature`, `has_passing`, `limits`,
     `same_result`, `as_declared`, `is_hidden`, `Reaching`, `frame_at_exit`), with `returning_runs` and
     `leaving_runs` (src/Frame/Whole.antt, Rest.antt; proved at the model level) for the instructions.
  2. `Laid site start own`, a premise of the statement and not a hole in the proof: what the program and the
     image are at the entry (upstream's `Planned`; the body's shape; `late_method statement ≡ none`;
     `simple`, `Compiles`, `as_word`, `receive_all` giving what they give; the five placements; the
     prologue's numeric side conditions). Upstream derives the like from its compiler and linker; for A64
     nothing derives it: there is no A64 function compiler in AnTT, and the theorem is about any image that
     is laid out so. **Not checked: that `Laid` can hold at all** (no inhabitant was built), so the theorem
     could be vacuous in principle; the M2 run below is the evidence that the layout is a working function.
- Scope: a function whose body is ONE simple statement and then the return of a word that is in the frame.
  No calls, no blocks, loops or branches, no other return forms.

### (3) The whole function on the M2 (`tools/gen_whole.py`; model-level test, verified, ran it)

Seed 12, 36 cases x 7 variants = 252 ELF files of 122 words, every instruction word from `antt nf`: `start`,
two words that set the argument registers X4 and X1, then in `Laid`'s order `opening`, `spills`,
`framed_code` of upstream's `receive_all plan 2` (computed by AnTT for a plan with three one-word homes),
`framed_code` of `store Bits64 (below d2) (binary OP (load (below d0)) (load (below d1)))` (six OPs),
`returning d2 ++ leaving`, then the overflow and panic routines. The program must exit with OP of the
arguments (low 8 bits) and write nothing. **M2: unchanged 36 pass, 0 fail; 6 of 6 mutants caught** (result
in X1; a spill in the wrong slot; frame pointer 8 high; add compiled as sub; return address read 8 high; xor
compiled as or) (`results/r12-whole-gen-seed12.txt` with the byte table of program 0,
`results/r12-whole-m2-seed12.txt`). Limits: the statement's command is written by hand in upstream's word
language, NOT computed by upstream's `simple` from a MIR statement (that needs a whole `Context`); the
overflow branch is not taken in these programs (round 10's `gen_start.py` took it); it tests the code, not
the theorem's hypotheses (`Ready`, the heap) and not `IsExit`; one machine, one kernel.

### (4) Housekeeping (verified, ran it)

- Replay after the BL/BLR change: seed 2, 78,738 of 78,738 records agree, exit 0
  (`results/r12-replay-seed2.txt`); mutation control on 12,000 records of seed 1, 0 agree, exit 1 as it must
  (`results/r12-replay-mutation-control.txt`).
- BL/BLR records, own format: `tools/gen_prog.py --calls` (seed 12, 600 programs: BL forward, BL backward,
  BLR through X10..X17, BLR through X30 itself, BLR to a lower address; 120 each). The word the call lands
  on stores X30, so the link is in the output. The generator itself checks that the model's link is the
  call's address + 4 in all 600. **M2: 600 pass, 0 fail** (`results/r12-call-corpus-gen-seed12.txt`,
  `results/r12-call-records-seed12.jsonl`, `results/r12-call-corpus-run-seed12-m2.txt`). Controls: a model
  whose BL link is the address + 8 fails 240 (all BL records); the same for BLR fails 360 (all BLR records)
  (`results/r12-call-corpus-model-mutants-m2.txt`). Limit: a link that wraps past 2^64 (what the `% 2 ^ 64`
  is for) cannot be reached in user mode and is not tested.
- `tools/prune_uses.py`: a `use Module as Name` line whose name is unused is now dropped (it tripped the
  assertion before). `tools/project.py` takes `A64_MODEL` (a changed copy of the model, for controls).

### (5) `user_top`, option (c): design note (for the shared neutral README; the sibling owns that file)

Counted in my unmodified copy of upstream: `2 ^ 47` occurs 197 times in 120 `.antt` files. By path (proof =
under `/Proofs/`, `/Lemmas/`, `/proof/src/`, `*_theory/`, `*_performs/`): **35 occurrences in 21
specification files, 162 in 99 proof files** (one of the 162, bootstrap/proof/src/Host.antt:156, is a field
of the `Host` record, `places_fit`, so it is a hypothesis in a proof file; the shared `Seat` copies it).
Other spellings of the number (decimal, hex) occur 0 times. The 35, by what they say:
- the definition: `IsUserAddress address = address < 2 ^ 47` (build/mounts/assembler/src/specs/Loaded.antt:27);
- the linker: `in_user_space` (link/specs/Placement.antt:56, Internal/Elf.antt:138);
- the memory model and agreement: Agreement.antt:97 (already written with `x86_64.page_size`),
  execution/Environment.antt:56, Representation.antt:111,128 (`after.pc < 2 ^ 47`),
  threads/{Loaded:50, Machine:236,273,382, Build:89,96,101, Runs:134, Stubs:323,333,371},
  behavior/Budget.antt:39 (`bytes_for`);
- the tables ABI: tables/model/{Encoding:309,313,345, Executable:104,106,110, Reads:111, Queries:70},
  x64_refinement/specs/Internal/TableRuntime.antt:226,236;
- x86 only: x64/specs/Exec.antt:51 (`goto`), x86_processor/specs/Instruction.antt:183, and the runtime's code
  constants (runtime/specs/Routines.antt:106,203 and the listing's copy), which are instruction operands.
Smallest per-target parameter: ONE number, `user_top : ℕ`, a field of the target record next to the page
size (RattleLanguage.Target), with `x86_64.user_top = 2 ^ 47` so that every x86 proof still closes by
unfolding. The 29 non-x86 specification sites read it through the one definition (`IsUserAddress`, or
`address + k ≤ target.user_top`); the 162 proof sites need one lemma each way (`user_top ≤ 2 ^ 63` or the
weaker fact each proof really uses, mostly "below 2^63 / fits a signed displacement / no wrap at 2^64"),
not the number. The 6 x86-only sites stay literal. For A64 the measured facts (eleventh round, M2, 48-bit
VA): un-hinted `mmap` and the stack are ABOVE 2^47, so `user_top = 2 ^ 47` is honest only for programs that
ask for their addresses (as `start` does) and do not use the kernel's stack; `user_top = 2 ^ 48` matches the
machine but needs the proofs' real bound to be at least that. Not done, not tested: this is a note.

### Assumptions and limits of this round, in one place

- No axioms (`trust.assumed` empty for `src` and for the slice). Trusted as before: AnTT and its native
  number extensions; upstream's definitions; the sibling's three patches (they make names public and thread
  a parameter; read, not audited line by line); the A64 model in `src` (tested, not proved against Arm's
  specification).
- `implements_a64` rests on `ReturnRuns` (not proved) and takes `Laid` as a premise (not shown inhabited).
- The slice is checked on a scratch copy of upstream, not on upstream's checkout.
- Provisional decisions unchanged, each one definition: X25 for Rsp; the alignment fault in the model; BR X16
  to return; always spilling six; the X25 region with no handler.

## Thirteenth round: the return join proved, `Laid` from the code in the image, a closed `Implements`, its exact code on the M2 (current state)

One `antt check --no-cache src`: **64 modules, 924 declarations admitted, 0 not, exit status 0**
(`results/r13-check-nocache.txt`); `antt report --no-cache src`: accepted, `trust.assumed` empty, exit 0
(`results/r13-report.json`). The slice, uncached, on the scratch copy of upstream under the POWER sibling's FOUR
patches (`sh tools/rebase_slice.sh --no-cache`; the fourth is `function-layer-public.RunsX86.patch`, sha256
`b8ec07eb…2703`; it makes upstream names public): upstream's `Host` 11, `Invariant` 25, `Simple` 5, `Running` 14,
`Entering` 19, `Returning` 21 admitted, 0 rejected, then **library `A64Slice`, 23 modules, 172 declarations
admitted, 0 not, exit status 0** (`results/r13-rebase-slice-nocache.txt`); `antt report --no-cache` there: accepted,
`trust.assumed` empty, exit 0 (`results/r13-slice-report.json`). All on the final files, after formatting, with the same
`antt` binary as the earlier rounds; the checked copies are byte-identical to `src` and `slice/src`. The native
extensions nat, char and string are trusted, as before.

### (1) The return join is a theorem (`slice/src/Returning.antt`)

`return_runs_a64` replaces the hypothesis `ReturnRuns`, which no longer exists. It uses upstream's own `IsLeaving`,
`HasResult`, `HasGone`, `is_out` and `word_found`, and the model theorems `result_runs` (new, `src/Frame/Result.antt`) and
`leaving_ends` (new, `src/Frame/Leaves.antt`). The last BR is taken as one separate step (`src/Proc/Last.antt`), so
nothing is asked of the return address's alignment.

`implements_a64 : (seat) (f) → (∀ site start, callee.id ≡ f → (own : IsOwnEntry …) → Laid site start own) →
ImplementsOn seat f`. `Laid` is the only hypothesis left. Changes to `Laid` since the twelfth round: `is_a_word` is asked
only of the type that the result has (weaker premise); one statement became a list (`steps`, `AreSimple`); `depth` became
upstream's `Passed`.

### (2) `Laid` from the code, and one closed example

- `slice/src/Function.antt`: `function_code_a64` (opening, spills, framed `receive_all`, framed statements, result,
  leaving); `compiled_a64` computes it from a MIR function with upstream's `receive_all`, `simple`, `as_word`;
  `fits_compiled`; `laid_a64`; and `implements_function_a64 : (seat) (f) → linked.start % 4 ≡ 0 → (every entry of f has
  way 1 and a place) → (every place of f `IsBuilt`) → ImplementsOn seat f`. `IsBuilt` = the program has the function, it
  `Fits`, and the linked text holds the code there.
- What of that upstream's linker theorems have the shape of (bootstrap/proof/src/Theorem/Backed.antt): `was_entered` (the
  entries), `has_function` (the text holds the code), `host_in` (the fields of `Seat`). They are about upstream's x86
  compiler; for A64 they would have to be proved over an A64 one. **Not done.**
- `slice/src/Example.antt`: **`example_implements : ImplementsOn example_seat example_id`, with no hypothesis.** The MIR is
  `fn f(a: u64, b: u64) -> u64 { a.wrapping_add(b) ^ a }`, written by hand in upstream's syntax (no Rust compiler made
  it); the plan, the received arguments, both statements' commands and the place of the result are computed by upstream's
  functions. 112 instruction words.
- Read it for what it is: the linked text holds this one function and nothing at the overflow routine's place; no
  start state that is an entry of it is exhibited (so the theorem is not shown to speak of at least one run);
  `is_for_x86` still says that the program's declarations are for the x86-64 target, as upstream's `Host` asks.

### (3) The exact words on the M2 (`tools/gen_example.py`, `tools/vm_run_example.py`)

The words are the output of `antt nf … example_code`, put unchanged at the addresses the seat names (base 0x400000,
function at 4096, overflow routine at 8192). The start routine, the caller stub and the checks around them are not
part of any theorem. Each program checks the whole 64-bit result, X25, X29, X19 to X21, X26 and X28.

- `example_code`: 41 of 41 programs right (40 pairs of 64-bit arguments, and one with no room on the stack, which must reach
  the overflow routine); 8 of 8 mutants caught (`results/r13-m2-example.txt`).
- `answer_code` (below): 41 of 41; 8 of 8 mutants caught (`results/r13-m2-constant.txt`). It takes no arguments, so its
  40 programs differ only in registers it must ignore.
- For information, each word in turn replaced by NOP: 62 of 112 and 19 of 30 are noticed. The others are words these
  programs cannot notice (MOVK of zero quarters, spills of unused registers, the saved image address, and the like).

### (4) Widened

- Any number of simple statements before the return (`slice/src/Steps.antt`, `body_runs_a64` by induction).
- The result may be a constant (`numbering`, four words) as well as a word of the frame. `address_at` is proved too
  (`addressing`), but upstream's `as_word` never gives it for a returned operand, so no function reaches that case.
- `slice/src/ExampleConstant.antt`: `fn answer() -> u64 { 0x1122334455667788 }`: `Fits` and its code (30 words); no seat and
  no closed `Implements` of its own.

### Not done

Calls, branches and loops in the MIR body, results that are not one word, statements that are late bound or that `simple` refuses, an A64 linker or whole-program theorem,
an entry state for the example. The replay corpus was not run again: no file that says what an instruction means
changed this round (in `src` only `Frame/Leaves`, `Frame/Result`, `Proc/Last` are new, two parent modules name them,
and `steps_add` in `Up/Run.antt` is public).
