# Proposed changes to upstream, as patches

Against Rattle at commit 3237c1496bb7566637d2bacf51c67d8c984d4e56, paths from the repository's
top. Nothing here has been sent anywhere, and the checkout was not touched: the patches were
made and checked in scratch copies under the build area (`patch-scratch/`).

**None of this is a proof about a second target.** Each patch leaves every existing definition
with the value it had, which is why upstream's existing proofs still check. They make room for a
second target; they do not port anything.

| patch | file | what it does |
|---|---|---|
| `0001-language-targets-power64le-aarch64.patch` | `third_party/minirust/logic/semantics/language/src/Target.antt` (which `logic/semantics/language/src/Target.antt` links to) | adds two values of `Target`, `power64le` and `aarch64`, beside `x86_64` |
| `0002-bootstrap-linker-elf-machine-flags-alignment.patch` | `bootstrap/backend/src/Linker/Header.antt` | `headers_for machine flags align`, with `headers = headers_for 62 0 4096` |
| `0003-bootstrap-target-as-parameter.patch` | `bootstrap/backend/src/Index.antt`, `bootstrap/assemble.sh` | `source_for target`, with `source_of = source_for x86_64`; `assemble.sh` checks the target named by `RATTLE_TARGET` (default `x86_64`) |
| `0004-link-spec-name-the-page.patch` | `compiler/backend/link/specs/Link.antt`, `compiler/backend/link/specs/Internal/Sections.antt` | the eight `4096`s of the linker's specification become one name, `PAGE = 4096` |

## How each was checked

`patch-scratch/each.sh` (in the build area) does this for each patch alone: copy the unmodified
tree, apply the one patch with `patch -p1`, and run, in `rattle/bootstrap/proof`,

```
antt check -j 1 --no-cache --process-memory 9GiB --step-limit 400000000000 --memory-limit 256GiB src/Theorem.antt
```

which is the check that upstream's `reference/stage0/stage0.sh` runs first. `Theorem.antt` loads
the language (with `Target`), the bootstrap backend (with `Header` and `Index`), the linker's
specification through `build/mounts/link` (links to the patched files) and upstream's proofs
about them. The results are in `README.md` of the folder above ("Patches").

Not checked: the main compiler's own proofs that use the linker's specification
(`compiler/backend/link/proofs`, `lemmas`), which need upstream's Bazel build; `assemble.sh` was
only parsed (`bash -n`), not run, after patch 0003.

## What the patches do not do, and what a real second target needs after them

1. `PAGE` and `headers_for` are names. Giving `PAGE` another value breaks upstream's proofs where
   they say 4096 themselves: `bootstrap/proof/src/Link/Items.antt:115,132,133`,
   `Link/Program.antt:90,100,136,158,215,220,241,243,252,287,291,311,377`,
   `Link/Sections.antt:42,51,53,56,59`, `Link/Slots.antt:73`, and the bootstrap linker's own
   `Linker/Directory.antt:157,162,168,182,183,187`, `Linker/Header.antt:51`,
   `Linker/Slots.antt:94`, `Linker.antt:111`. The page has to become a parameter of the linker
   and of those proofs (this folder's `derive/derive.py` does it by text for the unproved build).
2. `Target.page_size` is one number. Linux on 64-bit POWER has 64 KiB or 4 KiB pages and on
   AArch64 4, 16 or 64 KiB, chosen by the kernel that the program meets, not by the compiler. The
   patch writes 65536 and 4096, the sizes on the two machines used here. A correct model needs
   two numbers (what new pages are aligned to, at least; what `munmap` rounds to, at most) or a
   size that the program reads when it starts. `library/heap` takes 4096 (see
   `notes/PIPELINE.md`, section 5).
3. `has_fetch = λ _ _. false` on both new targets says that only adding and subtracting are one
   step. On these processors every update is a loop around a reservation, adding included; what
   `max_atomic_size` and `has_fetch` should mean there is a question for upstream.
4. The loader model (`Rattle.linux.specs.Executable`), the processor model, the calling
   convention and the runtime listing are x86-64's. A second target needs each of them.

## 0005 (round 3): the file system's target numbers in one module

`0005-std-fs-target-numbers-in-one-module.patch`, against `rattle/library`. The library has
x86-64's `O_DIRECT`, `O_DIRECTORY`, `O_NOFOLLOW` and the size of `struct stat` as constants in
four files (`library/third_party/rust/std/src/fs/{options,directory,tree}.rt`,
`library/std/src/fs/status.rt`). The patch moves them to one new module,
`library/std/src/fs/target.rt`, with a table of the three targets' values in its comment, and
changes nothing else: an x86-64 build is the same.

Checked (ran, 2026-12-19): the patch applies to a clean copy (`patch -p1 --dry-run` in the folder that holds `rattle/`); the full
compiler builds upstream's `tests/files` against the patched libraries as an unproved build, and
the executable is byte for byte the one from the unpatched libraries (sha256 e275f7ab… both) and
prints upstream's expected output. **Not checked:** the libraries' proofs (`rattle theorem`,
which needs upstream's Bazel build); they should not see the change, since the constants keep
their values and no contract names them, but I did not run them.

What it does not do. Rattle has one target and no way to choose a file or a constant by target
(`docs/REFERENCE.md`: "That is the only target so far"), so the patch only gathers the numbers.
The field offsets in `status.rt` (`Metadata::of`, 20 offsets, and its contract's `status_of`)
and the older system calls that AArch64 lacks (`mkdir`, `symlink`, `lstat`, ...) stay as they
are. This folder handles all three in the runtime instead, per target, from its own tables:
`src/Abi.antt` (flags, `struct stat`), `src/Numbers.antt` (`olds`). The values were written from
memory, then compared with the kernel's headers on the laptop, the Talos II and the M2 guest
(`tests/abi/all.txt`, 203 lines each, no difference from the tables), then with the kernel's
behaviour (`tests/abi/abi_behaviour.c`, 27 checks on each machine, no failure).
