# Trace format `hx-trace-1`

JSON Lines: one JSON object per line, UTF-8. The first line is a `header`
record, then one `test` record per executed instruction, then a `footer`
record. A file without a footer is truncated. Corpora are stored
compressed (`.zst`).

All register values are strings of the form `"0x"` + 16 hex digits (64-bit
values; JSON numbers cannot hold them exactly). Other numbers are JSON
numbers.

## header

| Member | Meaning |
|---|---|
| `type` | `"header"` |
| `format` | `"hx-trace-1"` |
| `harness` | harness version string (no git) |
| `arch`, `isa` | back end name (`"ppc64le"`, `"aarch64"`) and what it targets; a reader chooses its model by `arch` |
| `cpuinfo` | from `/proc/cpuinfo` (first CPU), the lines present: ppc64le `cpu`, `revision`, `model`, `platform`, `machine`, `firmware`; aarch64 `CPU implementer`, `CPU architecture`, `CPU variant`, `CPU part`, `CPU revision`, `Features` |
| `kernel` | `uname`: `sysname`, `release`, `version`, `machine` |
| `page_size` | bytes |
| `seed` | RNG seed; with the harness version it determines every test |
| `date_utc` | start of the run, ISO 8601, UTC |
| `block_addr` | address of the shared state block = value of each test's base register |
| `state` | `gpr_count` and the names of the special registers, in slot order |
| `auxv` | ppc64le: `platform`, `base_platform`, `hwcap`, `hwcap2`, cache block sizes; aarch64: `hwcap`, `hwcap2` |
| `midr_el1` | aarch64: the main ID register of every online CPU as the kernel exposes it (list of strings; empty if not readable) |
| `dmi` | aarch64: `sys_vendor`, `product_name` from the firmware tables (names the hypervisor, if any) |
| `registers` | aarch64: the register rules of the back end in words (slot meaning, base register, SP, exclusions, `pcrel`) |
| `note` | free text given on the command line |

ppc64le: if `cpuinfo` has no `cpu` member or `note` mentions QEMU, the file
did not come from POWER hardware and is not evidence about hardware.
aarch64: `dmi` and `note` say whether a hypervisor ran the guest (the
instructions then still execute on the processor, but identification
registers may be altered: see README).

## test

| Member | Meaning |
|---|---|
| `type` | `"test"` |
| `id` | running number within the file |
| `insn` | the instruction word, `"0x"` + 8 hex digits (the 32-bit value; in memory it is stored little-endian) |
| `mnem` | the harness's table row, e.g. `"addo."`, `"mtxer"` (ppc64le), `"adds_ext_w"`, `"msr_nzcv"` (aarch64) |
| `asm` | assembler text: ppc64le in the syntax of `objdump -M raw`, e.g. `"add r3,r4,r5"`, `"mtspr 1,r9"`; aarch64 in the syntax of `objdump -M no-aliases`, e.g. `"add x1, sp, x3, lsl #2"`, with an `adr` target written as an offset from the instruction, `"adr x3, .+8"` |
| `ops` | operand fields by field name, e.g. `{"rt":3,"ra":4,"rb":5}`, `{"rd":1,"rn":31,"rm":3,"option":3,"imm3":2}`; immediates as signed/unsigned numbers |
| `class` | `boundary`, `random`, `alias`, `special-reg`, `div-edge`, `selftest`; ppc64le also `ra0`, `mr`; aarch64 also `reg31-sp`, `reg31-zr`, `reg31-all`, `alias-form`, `cond`, `bitmask-edge` |
| `base` | number of the register that holds `block_addr` during this test |
| `in` | full initial state (below) |
| `outcome` | `ok`, `fault`, `timeout`, `killed`, `harness_error` |
| `out` | full final state; present only when `outcome` is `ok` |
| `fault` | present only when `outcome` is `fault` (below) |
| `killed_by` | signal name, for `timeout` and `killed` |
| `detail` | text, for `harness_error` |
| `undef` | present only when some result field is ISA-undefined (below) |
| `pcrel` | present only when some result is an address relative to the instruction (below) |

### state (`in`, `out`, `fault.regs`)

ppc64le:

```json
{"gpr":["0x...", 32 values, GPR0 first],"cr":"0x...","xer":"0x...","lr":"0x...","ctr":"0x..."}
```

- `cr`: the 32-bit Condition Register in the low 32 bits; CR field 0 is the
  most significant nibble (bits LT, GT, EQ, SO from the top).
- `xer`: the 64-bit register value. SO = 0x80000000, OV = 0x40000000,
  CA = 0x20000000, OV32 = 0x00080000, CA32 = 0x00040000.
- `in.gpr[base]` is `block_addr` (it is what the register really held).

aarch64:

```json
{"gpr":["0x...", 32 values, X0 first, X30 at index 30, SP at index 31],"nzcv":"0x..."}
```

- `nzcv`: the flags in bits 31:28 (N = 0x80000000, Z = 0x40000000,
  C = 0x20000000, V = 0x10000000); all other bits are zero.
- Register number 31 in an instruction is SP or the zero register
  depending on the operand; the state has no slot for the zero register.
- `in.gpr[base]` is `block_addr`; `base` is never 31.

Room for growth: a later version adds optional members next to `gpr`
(`"fpr"`, `"vsr"`, `"fpscr"`, `"vscr"`) without changing existing ones;
readers must ignore members they do not know.

### fault

`signal` (name), `signo`, `si_code`, `si_addr`, `pc`, `pc_offset` (PC minus
the address of the instruction under test, in bytes), `at_test_insn`
(boolean), `regs` (state at the fault, from the signal context).

### undef

```json
{"gpr":[3],"cr_mask":"0x00000000e0000000","why":"ISA-undefined, do not compare: divide by zero (3.3.9.1)"}
```

`gpr`: register numbers whose final value the ISA leaves undefined.
`cr_mask`, `xer_mask` (each optional): bits of that register that are
undefined. The recorded final values are what the hardware produced; a
checker must not compare them.

### pcrel

```json
{"gpr":[3]}
```

Added for aarch64 (`adr`); no ppc64le record has it. For each listed
register, `out.gpr[n]` holds the value the hardware produced **minus the
address of the instruction under test** (modulo 2^64), so the record does
not depend on where the code was mapped. A replay executes the instruction
at PC = 0 and compares directly. `in` is never adjusted. A reader that
does not know this member would compare a wrong value, so check for it
when `arch` is `aarch64`.

## footer

`{"type":"footer","records":N,"ok":..,"fault":..,"timeout":..,"killed":..,"harness_error":..}`

## Planned extensions (not in version 1)

- Sequences: `insn` becomes a list `insns`; everything else is unchanged.
- Memory: a `mem` member in `in` and `out`, a list of `{"addr","bytes"}`
  regions inside a guarded data area whose address is given in the header;
  faults already carry `si_addr`.
- Branches: a `pc` member in `out` relative to the instruction under test.
