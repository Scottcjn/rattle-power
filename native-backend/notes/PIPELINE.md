# How Rattle's bootstrap backend makes an executable

Read from upstream commit 3237c1496bb7566637d2bacf51c67d8c984d4e56. Paths are under `rattle/` of
the checkout unless they start with `build/`, which is `rattle/build/` (generated). Each claim is
marked **ran** (I ran it in my own copy and saw it) or **read** (from the source only).

## 1. The stages

`bootstrap.sh:8` and `bootstrap/README.md`: stage 0 is AnTT itself (a Rust program). Stage 1 is
*AnTT evaluating* two things written in AnTT's language: the reference front end
(`reference/`, project `RattleReference`) and the bootstrap backend (`bootstrap/backend/`, project
`RattleMini`, 4,684 lines). No compiler executable exists at this stage: every step is one
`antt nf` process that prints the normal form of a term. Later stages use the main x86-64
compiler and are not involved here.

## 2. From source text to MIR (unchanged by this work) — **ran**

`reference/stage0/stage0.sh --unproved CRATES OUTPUT`, in a work folder that is an AnTT project
named `Build`:

| step | line | what it evaluates |
|---|---|---|
| mounts | 24-25 | `reference/mounts/generate.sh --check`, `bootstrap/mounts/generate.sh` (writes `build/mounts`, `build/x86-model`, `build/call-table`) |
| project | 28-31 | `antt-project.json` by `sed` from `reference/antt-project.json`, adding `RattleMini`, `RattleMiniProof`, `Rattle.link/linux/object` |
| proof first | 37 | `antt check bootstrap/proof/src/Theorem.antt` |
| syntax | 92-112 | `parse_pieces [...]` per batch of files → modules `Syntax<N>_<crate>` |
| names | 114-143 | `read_part`, `name_crate` or `import_crate`/`finish_crate` per crate → `Crate_<crate>`, then `Every` |
| MIR | 145-170 | `translate_batch Seen_<crate> LOW HIGH` per batch of items → modules `Mir<LOW>` |
| whole | 189-190 | `program_of ... (λ id. <binary search over the Mir modules>)` → module `Whole : Source` |
| statics | 193-194 | ids of all statics, from the text of the MIR modules → file `statics` |
| backend | 196 | `bootstrap/assemble.sh made` |

`bootstrap/modules.sh`: `define` (line 10) writes a term as the value of a module; `evaluate`
(line 22) runs `antt nf --whole --step-limit 400000000000 --memory-limit 256GiB src/Step<NAME>.antt value`
in its own process; `each` (line 33) runs calls in parallel (`JOBS`, `JOB_MEMORY`) and retries
failures with half the jobs and twice the memory.

The MIR is made for the one `Target` that exists: `logic/semantics/language/src/Target.antt:45`
(`x86_64`, `page_size = 4096` at line 54). The record has a field for the target, but there is no
second value of it, and `assemble.sh:97` proves `Whole.declarations.target ≡ x86_64` by `refl`.
Neither the backend nor its proof reads `page_size` (**read**: `grep page_size` finds it only in
the main compiler's theory).

## 3. From MIR to bytes: `bootstrap/assemble.sh`

1. **Survey** (lines 18-40). `survey_runtime`, `first_need Whole`, then rounds of
   `survey Whole [items]` (`backend/src/Survey.antt:163-202`). Each item is compiled with every
   address unknown (`Program.anywhere`, `Program.antt:44`: every item at offset 0) to get one line
   `kind hash size align pointers item` and the items it `needs`. So **code size must not depend
   on addresses**. The statics listed in the file `statics` are needed from the start.
2. **Layout** (lines 49-88, awk). Items sorted by hash go into slots of
   `max(16, round16(size + align + 14))` bytes (line 78); sections start on pages
   (`pages(size) = (int(size/4096)+1)*4096`, line 51; line 81-82). The result is a term `Layout`
   (`Hints`: section sizes, and per section a search tree of batches of entries) and `Statics`.
   The awk only proposes: the backend checks every offset (`Linker/Slots.antt:87-118`, `lay` at 153,
   `Linker.antt:100-114`).
3. **Theorem** (lines 95-104): checks `Target.antt` and `bootstrap/Compiled.antt`
   (`pieces_are_compiled`): x86-64 only.
4. **Pieces** (lines 107-121). `piece Whole Statics Layout i` for `i < piece_count Layout`, each
   `some (n ∷ … ∷ [])` of 64-bit numbers, written out lowest byte first with `printf %016X`, a
   `sed` that reverses the bytes and `basenc --base16 --decode`. There is **no assembler and no
   linker program**: the file is the concatenation of the pieces.

## 4. Inside the backend (`bootstrap/backend/src`)

- `Program.antt:150-158` `piece` → `Linker.piece` with `define` (the contents of an item at an
  offset) and `code_for`.
- `Linker.antt`: the jobs are the header page, the batches of the pointer list, padding, and the
  items of Rodata, Text, Data, Bss, ThreadLocals. `Linker/Quick.antt` packs code straight from
  the `Code` tree into words.
- `Program.code_for` (`Program.antt:111`) → `Control.compiled` / `or_stub`
  (`Control.antt:290-313`). A function that cannot be compiled becomes a **stub** that jumps to
  the runtime's `Overflow`; `assemble.sh:47` reports how many.
- `Control.antt:235-286` `run_statement`, `run_body`, `run_arms`: structured MIR, code built from
  the end backward, every position is a size. It needs from the target only `jump`, `jump_back`,
  `jump_size`, `jump_over`, `jump_if_zero`.
- `Simple.antt` turns a statement into a `Command` of `Words.antt` (a small language of 64-bit
  words: `load`, `unary`, `binary`, `choose`, long division, `compare_bytes`; commands `store`,
  `store_long`, `copy`, `move_bytes`, `fill_bytes`, `spread`, `branch`). `Simple`, `Operands`,
  `Objects`, `Layouts`, `Arithmetic`, `Numbers`, `Frames`, `Words`, `Item`, `Chunks`, `Data`,
  `Symbols`, `Source` have no x86 in them (**read**: their imports), and this work mounts them
  unmodified.
- x86-64 only: `X64.antt` (words to instructions), `Commands.antt` (commands), `Streams.antt`,
  `Statements/Calls.antt`, `Statements/Atomics.antt`, `Statements/Floats.antt`, the instruction
  half of `Code.antt`, `Runtime.antt` and `Runtime/Drafts.antt`.

### The frame and the calls (`Frames.antt`, `Statements/Calls.antt`)

`rbp`-relative: depth 8 the address of the image, 16 the address for the result
(`Frames.antt:25`), 24..64 six spare words for the argument registers (line 28), homes from 64
(line 31), and 256 bytes of temporaries below `rsp` (line 34). `r15` is the stack limit, `r14` the
thread pointer, `r11` carries the result's address into a call; arguments are in the six registers
of `word_register`, the rest at `[rsp + 8*(i-6)]` (`Calls.antt:66-67`). Prologue
(`Calls.antt:133-139`): compare `rsp - (size+8)` with `r15`, jump to `Overflow` if below, push
`rbp`, load the image address relative to the function. Every value is one word: itself or its
address.

### The file (`Linker/Header.antt`, `Linker/Directory.antt`)

`ET_DYN` static PIE with no interpreter, `e_machine 62` (`Header.antt:24`), `e_flags 0`, seven
program headers: PT_PHDR, three PT_LOAD (R, RX, RW; alignment 4096; file offset equal to address;
lines 31-33), an all-zero PT_DYNAMIC, PT_GNU_STACK, PT_NOTE. The header takes one page of 4096
bytes (line 51). Sections in order (`Directory.antt:160-173`): Pointers at 4096, Rodata, Text,
Data, Bss, Tables, ThreadLocals, each padded to `in_pages` (line 157).

**The pointer list is not an ELF relocation table.** `Linker/Slots.antt:79-85` writes, for each
pointer in data, three words `(offset, 8, addend)`. Nothing in the file's dynamic section points
to it (the section is zeros). The **runtime's own start code** applies it (`FillsInPointers`,
`build/mounts/listing/src/Routines.antt:319`), between the markers `PointersStart` and `PointersEnd`
(`Directory.antt:182-183`).

### The runtime (`Runtime.antt`, `build/mounts/listing`, `build/mounts/runtime`)

`Runtime.antt:73-86`: `Start` (`StartCode`: finds argv/envp/auxv, `sysinfo`, `getrlimit`, claims the
stack, records settings, applies the pointer list, sets `r15`, `r14`, ignores SIGPIPE, calls main,
`exit_group`), `Panic` = `ud2` (line 79), `Overflow` = a breakpoint (line 92), `MapPages`,
`UnmapPages`, `RemapPages`, `Spawn`, `Wait`, `Wake`, one wrapper per allowed system call, and three
zeroed blocks (`Settings`, static 2001 for the program's arguments, `IgnoreAction`). All of it is
x86-64 assembly given as listings (`RattleListing`) and assembled by upstream's proved assembler
(`Runtime/Drafts.antt`). `library/os` (and so `std`) needs the system-call wrappers, the map
routines and the threads; `library/core` alone needs none of them.

## 5. What upstream hard-codes for x86-64 or 4 KiB pages

| where | what |
|---|---|
| `logic/semantics/language/src/Target.antt:45-54` | the only `Target`; `page_size = 4096` |
| `bootstrap/assemble.sh:97` | `Whole.declarations.target ≡ x86_64` |
| `bootstrap/assemble.sh:51,81,82` | awk: pages of 4096 |
| `bootstrap/backend/src/Linker/Directory.antt:157,162,168,182,183,187` | `in_pages`, section starts, markers: 4096 |
| `bootstrap/backend/src/Linker/Header.antt:24` | `e_machine` 62; line 27 `e_flags` 0 |
| `bootstrap/backend/src/Linker/Header.antt:31-33` | PT_LOAD alignment 4096 |
| `bootstrap/backend/src/Linker/Header.antt:51` | header page of 4096 bytes |
| `bootstrap/backend/src/Linker.antt:111-112` | image `+ 8 * 4096 < 2^31` |
| `bootstrap/backend/src/Linker/Slots.antt:94` | an item's alignment ≤ 4096 |
| `bootstrap/backend/src/Runtime.antt:40,44` | `reserve = 4112` (4096 + 16), `table_space = 4096` |
| `build/mounts/link/src/specs/Link.antt:43,47,107` | the linker's specification: `8 * 4096`, `+ 4096` |
| `build/mounts/listing/src/Routines.antt:196,199` | `RoundsDownToPages`: shift by 12; `+ 4095` |
| `build/mounts/listing/src/Launch.antt:101` | `add rbx, 4096` |
| `build/mounts/listing/src/Routines.antt:160,162` | `0x7fff_ffff` limit in a system-call routine |
| `compiler/backend/refinement/function/src/Agreement.antt:97` | addresses `< 2^47` (main compiler's theory; not on this path) |
| `bootstrap/backend/src/X64.antt`, `Commands.antt`, `Streams.antt`, `Statements/*.antt`, `Runtime*.antt`, half of `Code.antt` | x86-64 instructions |
| `bootstrap/proof/src/Machine/Meaning.antt:54,67` with `bootstrap/backend/src/X64.antt` | `divide` has a meaning only for a divisor above 0; the x86-64 `div` faults on 0 (SIGFPE, seen with `divz`), which no word says. A target whose division doesn't fault needs its own test (`src/Risc.antt`, `operate`) |
| `library/heap/src/alloc.rt:21,80` | `MAX_ALIGN`, `DECLINING` = 4096: the heap takes pages to be 4096 bytes. Where Linux's are larger, `munmap` of a 4096-byte range would take the rest of the large page along; `Runtime.unmap_code` here unmaps only whole pages of Linux's (it reads the size from the auxiliary vector) |
| `library/third_party/rust/std/src/fs/directory.rt:21`, `…/fs/tree.rt:18` | `O_DIRECTORY = 0o200000`, `O_NOFOLLOW = 0o400000`: x86-64's values. On 64-bit POWER and AArch64, Linux has 0o40000 and 0o100000 (compared with the headers: `tests/abi/`), and MIPS and macOS have others again. `src/Abi.antt` and, for macOS, `targets/m64/Numbers.antt` turn the flags |
| `library/std/src/intrinsics.rt:176,217`, `library/std/src/os/linux.rt:5817` | `fstat`, `newfstatat`: `struct stat` is laid out differently on each target. The routines write x86-64's, from the tables in `src/Abi.antt` or, on macOS, in `targets/m64/Runtime.antt` |
| `reference/RULES.md:52` | not an x86 matter, but it decides what a control can show: in the reference front end, overflow, division by zero, an index past the end and a lossy cast are undefined. Only `core`'s own checks (`unwrap`, `checked_add`, `get`) panic |

Why 4 KiB alignment cannot simply be kept on POWER: the Talos II kernel has 64 KiB pages
(**ran**: `getconf PAGESIZE` = 65536). Linux maps each PT_LOAD from its page-rounded start, so
with segments 4 KiB apart the read-write segment's first page would be the same 64 KiB page as
the end of the text, mapped a second time without execute permission. Sections here are therefore
64 KiB apart on all four targets (the 4 KiB aarch64 guest and macOS, with 16 KiB pages, accept that too).
