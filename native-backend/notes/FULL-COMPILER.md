# The full compiler and this backend

Written 2026-12-19, round 3. Every claim is marked **ran** (I ran it and saw the result) or
**read** (from reading upstream's files at commit 3237c149) or **inferred**. Nothing here is
proved.

## The short answer

The full compiler (`build/rattle`, sha256 f33002fb…47e0, copied to `$L/full/rattle`) contains
only x86-64 code generators. It has no step that writes code for another processor, and no step
that hands MIR to the small bootstrap backend. **read**: its steps are `build`, `interface`,
`codegen-interface`, `shims`, `mir`, `bodies`, `export`, `object`, `imports`, `link`,
`interpret`, `expand`, `logic`, `contracts`, `theorem`, `typing`, `verdict`, `test-list`;
`object` "writes machine code", and `compiler/backend/codegen/src/lib.rt` is marked
`#![targets("x86_64-linux")]`.

But its front end can feed this backend, through tools that upstream ships for another purpose
(rechecking a proved program with AnTT alone, `bootstrap/recheck/`):

```
main.rt + library sources
  └─ listing mir        (upstream's compiler/cli/listing: the full front end → one file of MIR)
  └─ listing terms all  (the same tool: every MIR item as an AnTT term)
  └─ quote.awk          (upstream's bootstrap/recheck/quote.awk, unmodified → Mir*.antt, Indices.antt)
  └─ Whole.antt         (source_of limits indices main, as recheck.sh writes it)
  └─ assemble-native.sh (this backend: survey, pieces, link → ELF for ppc64le or aarch64)
```

`scripts/full-front.sh` does the first four steps and `scripts/build-full.sh TARGET NAME` the
last. **ran**: a program takes 60 to 70 s per target at 4 jobs.

What that buys over the stage-0 route of rounds 1 and 2:

- the whole dialect that the full front end accepts (`fn main()` that returns unit or a
  `Result`, `format!`, traits, closures, collections), where stage 0's reference front end took
  minutes and refused several programs;
- real panic messages with file and line, and overflow checks;
- upstream's tests can be built as they are.

## What had to be done

| What | Where | Note |
|---|---|---|
| A copy of the compiler | `$L/full/rattle` | copied from the checkout's `build/`, never run inside it |
| The `listing` tool | `$L/full/listing` (13.9 MB) | built by that compiler as an unproved build, 2 s; **ran** |
| One change to it | `tools/listing-all/main.rt` | `file`/`terms` take `all` in place of a list of crates. Upstream's tool keeps only the crates of a list, because a recheck is about the proved crates; a build needs the libraries too. 9 lines. |
| `compiler/antt` | `$L/full/without-antt` | upstream's own `bootstrap/recheck/without-antt.sh` makes a stand-in, so that the tool builds without AnTT's library |

`source_of` in upstream's `bootstrap/proof` has `x86_64` written into its statement (**read**:
`Index.antt` lines 14 and 75 to 94). This backend's derived copies take the target as a
parameter (patch 0003), so the quoted MIR is the same for every target: the same
`Whole.antt` is given to the p64, a64, mips64 and m64 builds. **ran**.

## Results on real hardware (round 3)

See README.md, "Results: the four targets" and "Round 3", for the table of all 26 `tests/first_programs` and the other tests.

## What the MIR assumes about the target

The MIR that `listing mir` writes is made for x86-64: layouts, `usize` of 64 bits, little
endian, and the library's choice of system calls and constants. For POWER and ARM (`MIPS64.md` and `MACOS.md` say what differs there):

- **Layouts and endianness** are the same (LP64, little endian). **inferred** from the tests
  passing; no proof compares them.
- **System calls**: the libraries name calls, not numbers, so `src/Numbers.antt` gives each its
  number. But they name x86-64's *older* calls too (`mkdir`, `symlink`, `lstat`, `open`, ...),
  which AArch64 doesn't have, so `Numbers.olds` rewrites 14 of them to the newer calls. **ran**
  for `mkdir`, `symlink`, `lstat` (tests/lab/files_more.rt, both machines); the other 11 are
  **inferred** from the same code path.
- **Constants and structs** in the libraries are x86-64's: see `src/Abi.antt` and patch 0005, and for macOS `targets/m64/`.
- **Not handled**: 233 of the 302 call names in the libraries' MIR have no routine here (69
  have: 54 rows of `Numbers.rows`, the 14 older calls, and `report`). A
  program that reaches one stops with status 133 at that call (the build lists it as "not
  compiled"). `ioctl` numbers and several socket options differ on POWER (tests/abi/all.txt).

## Functions that aren't compiled

The small backend leaves out what it can't compile, and such a function traps if called. With
the full front end the counts are small (**ran**, see the table in README.md). Three kinds were
seen:

1. a system call without a routine here (named by `$L/tmp/stubname.py` from the MIR);
2. floating point. Upstream's small backend compiles the four operations, the comparisons
   and the conversion between the precisions, and nothing else (its own stage 1 lists
   `mul_add`, `sqrt`, `ceil`, `floor`, `round`, `trunc`, ... as not compiled). In particular it
   does not compile an integer cast to a float (`x as f64`), a float cast to an integer, a
   square root or a rounding to a whole number, which 10 of the 26 `tests/first_programs` use
   in their own code or reach through the libraries' formatting. This backend had no floats
   at all until this round; `src/Floats.antt` now has upstream's set and those four.
   `mul_add` is still not compiled;
3. `bank` has one generic function that isn't compiled (`callee 13897609943367572646`); its name
   isn't in the listing. Upstream's small backend for x86-64 leaves out the same one (**ran**:
   `build-full.sh x86 bank`, the same line in its `stubs`).

## Retargeting the full compiler's own backend: what it would take

This is the other road: making `rattle object` and `rattle verdict` write POWER or AArch64
code, with upstream's theorem. Sizes are lines counted in the copy of the checkout
(`find … | xargs cat | wc -l`), **ran** 2026-12-19:

| Folder | Rattle lines | AnTT lines | What it is | For a new target |
|---|---|---|---|---|
| `compiler/backend/x86/` | 4,424 | 24,901 | instructions, encodings, assembler | **replace**: a new folder per target. The models exist as siblings' work (`ppc64-model`, `a64-model`) and as `targets/*/Machine.antt` here, but those are AnTT terms, not Rattle code with contracts |
| `codegen/baseline/` | 28,730 | 108,161 | one-pass generator, the simplest | **port first**: it alone gives a working compiler (`--baseline`) |
| `codegen/quick/` | 53,333 | 345,889 | dev preset, gives values registers | port second |
| `codegen/optimizing/` | 256,981 | 661,243 | O3, two more IRs | port last; most of it is above the instruction level, the selection and emission layers are not |
| `codegen/common/`, `specs/`, `proofs/`, `lemmas/` | 299 | 108,417 | the shared statement and theory | the statement (`codegen/specs/Program.antt`) names x86-64's machine; it needs the target as a parameter, as patches 0001 and 0003 do for the small backend |
| `refinement/` | 19 | 148,972 | what it means for machine code to do what MIR does | written over the x86 model's states; needs to be made generic over a machine, or copied |
| `abi/` | 19,745 | 72,574 | layouts, tables, foreign calls | layouts carry over (LP64 LE); the foreign-call part is the C ABI, which is per target (ELFv2, AAPCS64) |
| `runtime/` | 2,815 | 19,437 | Start, Spawn, panics, the stack guard | rewrite the machine-code parts; this folder's `src/Runtime.antt` (about 900 lines) is the same job done for the small backend |
| `object/`, `link/` | 11,071 | 12,742 | objects and the linker | relocations and the ELF header are per target; patch 0002 shows the header part |
| `passes/` | 82,369 | 347,223 | MIR to MIR | target independent (**inferred**; 30 of its files mention x86) |
| `build/`, `bodies/`, `fallback/`, `hooks/`, `profile/` | 19,574 | 14,351 | drivers | a target option |

So a `--baseline` compiler for one new target is on the order of 4,400 + 28,700 + 2,800 lines
of Rattle to write again (36 thousand), with about 150 thousand lines of proofs behind them if
the theorem is to be kept, and the 149 thousand lines of `refinement/` to be made generic
first. All three generators: about 345 thousand lines of Rattle and 1.2 million of AnTT. These
are counts of what exists for x86-64, not estimates of effort; how much of the generators is
written against the instruction set and how much against an abstract machine I did not
measure (**unknown**).

The language itself would need the new targets (patch 0001 has POWER and ARM), and the libraries the constants
(patch 0005) and the system-call table split by target.

## Which proofs there are, and aren't

- Upstream's theorem (`codegen/specs/Program.antt`, and `bootstrap/proof` for the small
  backend) is about x86-64 only. **read**.
- This backend's own files check with AnTT with no admitted step, but what they state is small:
  see README.md, "What AnTT checked". No statement says that the code of a program does what its
  MIR does on POWER or AArch64. **Unproved.**
- The route above adds nothing proved. A program built by it is exactly as trustworthy as the
  tests it passed.
