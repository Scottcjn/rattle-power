# One index of the lab's proposed changes to upstream Rattle

Upstream commit 3237c1496bb7566637d2bacf51c67d8c984d4e56. Every patch below applies with
`patch -p1` in the folder that holds `rattle/`. Written 2026-12-19 (round 3). Nothing here has
been sent anywhere.

Two sets, from two of the lab's folders, that eventually form one proposal: *make the bootstrap
backend and its proof ready for a second processor*.

## A. From the proof siblings: `ppc64-model/patches/neutral-follows/`

Not copied here; the files stay in that folder, which this one only reads. sha256 prefixes as
read on 2026-12-19.

| # | File | Touches | What |
|---|---|---|---|
| A1 | `neutral-follows.RunsX86.patch` (a99995c9030adee6) | `compiler/backend/x86/assembler/specs/Follows.antt`, `…/Lemmas/Running.antt` | moves `executes` out of `Follows` into a record of its own, `RunsX86` |
| A2 | `executes-threaded.RunsX86.patch` (21eb69e5093a4ebe) | 45 files: `bootstrap/proof/src/Control/…` and the x86 runtime and assembler theory | threads `(x86 : RunsX86 …)` through upstream's bootstrap proof, to the declarations that need it |
| A3 | `in-frame-pub.RunsX86.patch` (a34209bdbdd42512) | `bootstrap/proof/src/Control/Entering/Opening.antt` | makes `in_frame` `pub`; one word; optional |

Their own record of what was checked: `ppc64-model/results/patch-runsx86.txt` (74 libraries,
52,151 declarations admitted, 0 not: read, not rerun by me).

## B. From this folder (`patches/`)

| # | File | Touches | What |
|---|---|---|---|
| B1 | `0001-language-targets-power64le-aarch64.patch` | `third_party/minirust/logic/semantics/language/src/Target.antt` | two more values of `Target` |
| B2 | `0002-bootstrap-linker-elf-machine-flags-alignment.patch` | `bootstrap/backend/src/Linker/Header.antt` | `e_machine`, `e_flags` and the alignment from the target |
| B3 | `0003-bootstrap-target-as-parameter.patch` | `bootstrap/backend/src/Index.antt`, `bootstrap/assemble.sh` | `source_for target`, with `source_of = source_for x86_64` |
| B4 | `0004-link-spec-name-the-page.patch` | `compiler/backend/link/specs/Internal/Sections.antt`, `…/Link.antt` | the page size gets a name |
| B5 | `0005-std-fs-target-numbers-in-one-module.patch` | 6 files under `library/` | the file system's x86-64 numbers gathered in one module (libraries, not the backend) |

How each was checked is in `README.md` beside this file.

## Which are independent, which conflict

**As text** (ran, 2026-12-19): no file is touched by two patches of different sets, and within
B no file is touched twice. Each of A1, A2, A3, B1 to B5 passes `patch -p1 --dry-run` on the
same clean copy of the commit, so the eight apply in any order.

| Pair | As text | In meaning |
|---|---|---|
| A2 and A3 | both touch `Control/Entering/Opening.antt`; the siblings ship A3 as a separate step after A2 (their README) | A3 is optional |
| A1 → A2 | disjoint files | **dependent**: A2 needs A1's record |
| B1 → B2, B3 | disjoint files | **dependent**: B2 and B3 use B1's new targets |
| B4 | disjoint | independent of everything |
| B5 | disjoint | independent of everything (not the backend) |
| A (all) and B1 | disjoint | **complementary, no conflict expected**: A makes the proof say "the x86 chip runs this" in one record; B1 lets the language name a second target. A second chip then needs its own record beside `RunsX86` and one of B1's targets |
| A2 and B3 | disjoint: A2 doesn't touch `bootstrap/backend/src/Index.antt`, and B3 doesn't touch `bootstrap/proof` | **expected independent**: B3 keeps `source_of` with its old meaning, which is what the proof's statement names (`bootstrap/proof/src/Index.antt` cites `x86_64` 9 times and is touched by neither set) |
| A2 and B2 | disjoint | **expected independent**: B2 changes the header's bytes only for the new targets; for `x86_64` the values are the old ones |
| A2 and B4 | disjoint | independent: A doesn't touch the linker's specification |

**Not done:** AnTT has not checked A and B applied together. Each set was checked alone (A by
the siblings, with their numbers above; B by me, `README.md`). "Expected independent" above
is from the file lists and from reading what each changes, so it is inferred. The combined
check is upstream's `bootstrap/proof` `Theorem.antt` with all eight applied, which is a
single-job run of tens of minutes with about 9 GB (the figure from B's own checks); it is the
first thing to do before this becomes one proposal.

## What the one proposal still lacks, after A and B

1. The page size as a parameter of the bootstrap linker and its proofs (B4 names it in the
   specification only; `README.md`, "What the patches do not do", lists the 40 places).
2. A statement for a second chip: A gives the seam (`RunsX86`), the siblings' models give the
   chips, and nothing yet says "a program compiled for POWER or AArch64 does what its MIR does".
3. The calling convention and the 2^47 bound, which differ between the running backend and
   the proved pieces: `../notes/CONVENTIONS.md`.
