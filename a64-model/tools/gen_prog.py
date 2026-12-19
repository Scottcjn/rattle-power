#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""Random whole programs with loads, stores and branches -> expected results from the AnTT model -> static ELF files.

usage: gen_prog.py WORKDIR [--seed S] [--count N] [--faults | --memory | --calls]\n--calls: a corpus of single BL and BLR instructions (records.jsonl): forward, backward, through X10..X17, through X30 itself; the word the call lands on stores X30 in the first memory word, so the link the model gives is compared with the machine's. With A64_MODEL_ASSERT=0 the generator does not itself check the link (for a changed model).\n--faults: some programs get one access to an unmapped address, a store into the text, a load from the text, or a move of the stack pointer off a multiple of 16 followed by a load or store through it or through X9.\nWhere the model ends at a misaligned stack pointer the program must die of SIGBUS. Where the model's run ends in a fault the program must die of SIGSEGV with no output.
With --faults some blocks also set SP into the data area, a multiple of 16, and load or store through it (must succeed).
--memory: a corpus of single loads and stores (records.jsonl): each program sets X1..X8, stores X1..X4 in the first
four cells, sets up a base (X10 or SP: in the data area at any alignment, unmapped, in the text; SP aligned or not), and
runs ONE load or store of the model's only form (unsigned scaled offset; sizes 1, 2, 4, 8; Rt a register or the zero register).
Each program: a prologue that sets X1..X8 and X9 (the data area), a random body, and a fixed epilogue that stores
X1..X8 after the data cells and writes the area to standard output. Branches go forward only, apart from the
BL/BLR + RET blocks, so every program ends. This script only chooses instruction words; what they do is asked of
the model: `antt nf` of Harness.outcome, which steps the model (fetching from its memory) up to the epilogue.
ELF: text at 0x400000 (R+X), data area at 0x500000 (R+W, zero-filled).
"""
import json, os, random, struct, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
MODEL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = "/path/to/build/rattle/src/antt/lib"
TEXT, DATA, CELLS = 0x4000b0, 0x500000, 16
M = 1 << 64

def movz(rd, imm, hw): return 0xd2800000 | hw << 21 | imm << 5 | rd
def movk(rd, imm, hw): return 0xf2800000 | hw << 21 | imm << 5 | rd
def const(rd, v): return [movz(rd, v & 0xffff, 0)] + [movk(rd, v >> 16 * h & 0xffff, h) for h in (1, 2, 3)]
def b(off): return 0x14000000 | (off & 0x3ffffff)
def bl(off): return 0x94000000 | (off & 0x3ffffff)
RET = 0xd65f03c0

def simple(r):
    """one instruction that falls through, on X1..X8 (X9 = data area, read only)"""
    rd, rn, rm = r.randint(1, 8), r.randint(1, 8), r.randint(1, 8)
    k = r.random()
    if k < 0.25:        # load: size, index within the cells
        sz = r.randint(0, 3)
        return 0x39400000 | sz << 30 | r.randrange(CELLS * 8 >> sz) << 10 | 9 << 5 | rd
    if k < 0.5:         # store
        sz = r.randint(0, 3)
        return 0x39000000 | sz << 30 | r.randrange(CELLS * 8 >> sz) << 10 | 9 << 5 | rd
    if k < 0.6:         # add/sub/adds/subs shifted register, 32 or 64 bit
        return r.choice([0x0b000000, 0x4b000000, 0x2b000000, 0x6b000000]) | r.getrandbits(1) << 31 | rm << 16 | rn << 5 | rd
    if k < 0.7:         # and/orr/eor/ands
        return r.choice([0x0a000000, 0x2a000000, 0x4a000000, 0x6a000000]) | 1 << 31 | rm << 16 | rn << 5 | rd
    if k < 0.8:         # adds/subs immediate
        return r.choice([0x31000000, 0x71000000, 0x11000000, 0x51000000]) | 1 << 31 | r.getrandbits(12) << 10 | rn << 5 | rd
    if k < 0.9:
        return 0x9b007c00 | rm << 16 | rn << 5 | rd
    return movk(rd, r.getrandbits(16), r.randint(0, 3))

def block(r, pos):
    """a few words; pos = index of the block's first word in the program (for absolute addresses)"""
    k = r.random()
    if k < 0.5:
        return [simple(r)]
    n = r.randint(1, 3)
    body = [simple(r) for _ in range(n)]
    rt = r.randint(1, 8)
    if k < 0.58: return [b(n + 1)] + body
    if k < 0.70:        # cbz/cbnz, 32 or 64 bit
        return [0x34000000 | r.getrandbits(1) << 31 | r.getrandbits(1) << 24 | (n + 1) << 5 | rt] + body
    if k < 0.84:        # flags from a compare, then b.cond
        cmp_ = r.choice([0x6b00001f, 0x2b00001f, 0x6a00001f]) | r.getrandbits(1) << 31 | r.randint(1, 8) << 16 | rt << 5
        return [cmp_, 0x54000000 | (n + 1) << 5 | r.randint(0, 15)] + body
    if k < 0.90:        # bl to the body, which returns to the b that skips it
        return [bl(2), b(n + 2)] + body + [RET]
    if k < 0.95:        # blr x10
        return const(10, TEXT + 4 * (pos + 6)) + [0xd63f0140, b(n + 2)] + body + [RET]
    return const(10, TEXT + 4 * (pos + 5 + n)) + [0xd61f0140] + body   # br x10 over the body

def access(r, addr):
    """a load or store of a random size at an absolute address, through X10"""
    sz = r.randint(0, 3)
    return const(10, addr) + [r.choice([0x39400000, 0x39000000]) | sz << 30 | 10 << 5 | r.randint(1, 8)]

def program(r, faults=False):
    ws = []
    for i in range(1, 9):
        ws += const(i, r.getrandbits(64) if r.random() < 0.7 else r.choice([0, 1, M - 1, 1 << 63, 0xffffffff, 1 << 32]))
    ws += [movz(9, DATA >> 16, 1), 0xeb02003f]            # x9 = data area; subs xzr, x1, x2
    n = r.randint(10, 40)
    bad = r.randrange(n) if faults and r.random() < 0.6 else -1
    for k in range(n):
        if k == bad:
            j = r.random()
            if j < 0.4:      # an address that is not mapped
                ws += access(r, r.choice([0, 0x1000, 0x4ff000, 0x600000, 1 << 48, (1 << 48) + 0x500000, 0x500000 + 0x100000]))
            elif j < 0.7:    # a store into the text, which may be read but not written
                sz = r.randint(0, 3)
                ws += const(10, TEXT + 4 * r.randrange(len(ws))) + [0x39000000 | sz << 30 | 10 << 5 | r.randint(1, 8)]
            elif j < 0.85:   # a load from the text: allowed
                sz = r.randint(0, 3)
                ws += const(10, TEXT + 4 * r.randrange(len(ws))) + [0x39400000 | sz << 30 | 10 << 5 | r.randint(1, 8)]
            else:            # the stack pointer moved off a multiple of 16
                k = r.choice([1, 2, 4, 8, 8, 8, 12, 15, 24, 40])
                ws += [r.choice([0xd10003ff, 0x910003ff]) | k << 10]                  # sub / add sp, sp, #k
                if r.random() < 0.75:   # ... and used as the base of a load or store of any size: SIGBUS
                    ws += [r.choice([0x39400000, 0x39000000]) | r.randint(0, 3) << 30 | r.randint(0, 3) << 10 | 31 << 5 | r.randint(1, 8)]
                else:                   # ... and not used as a base: an access through X9 goes on as ever
                    ws += [r.choice([0x39400000, 0x39000000]) | r.randint(0, 3) << 30 | r.randint(0, 3) << 10 | 9 << 5 | r.randint(1, 8)]
        if faults and r.random() < 0.08:    # a real stack: SP into the data area, a multiple of 16, and an access through it
            k = 16 * r.randint(0, 6)
            sz = r.randint(0, 3)
            ws += [0x9100001f | k << 10 | 9 << 5,                                      # add sp, x9, #k
                   r.choice([0x39400000, 0x39000000]) | sz << 30 | r.randrange((CELLS * 8 - k) >> sz) << 10 | 31 << 5 | r.randint(1, 8)]
        ws += block(r, len(ws))
    return ws

SIZES = ["b", "h", "w", "x"]
def memory_record(r, i):
    """One load or store under test, after a fixed kind of setup. Returns the words and what the record is."""
    ws = []
    for j in range(1, 9):
        ws += const(j, r.getrandbits(64) if r.random() < 0.8 else r.choice([0, 1, M - 1, 1 << 63, 0xffffffff]))
    ws += [movz(9, DATA >> 16, 1), 0xeb02003f]
    ws += [0xf9000000 | j << 10 | 9 << 5 | (j + 1) for j in range(4)]                 # cells 0..3 hold X1..X4
    load = r.getrandbits(1); sz = r.randint(0, 3); size = 1 << sz
    rt = 31 if r.random() < 0.1 else r.randint(1, 8)
    cls = ["x-area", "x-area", "x-unmapped", "x-text", "sp-aligned", "sp-aligned", "sp-misaligned", "sp-unmapped-aligned",
           "sp-unmapped-misaligned"][i % 9]
    idx = 0
    if cls == "x-area":                         # any alignment of the address, inside the 128 bytes that are written out
        off = r.randrange(0, 121)
        idx = r.randrange((CELLS * 8 - off) >> sz)
        ws += const(10, DATA + off); base = 10
    elif cls == "x-unmapped":
        ws += const(10, r.choice([0, 0x1000, 0x4ff000, 0x600000, 1 << 48, (1 << 48) + 0x500000, 0x500000 + 0x100000])); base = 10
        idx = r.randrange(0, 4096)
    elif cls == "x-text":                       # the text may be read, not written
        ws += const(10, TEXT + 4 * r.randrange(len(ws))); base = 10
    elif cls == "sp-aligned":
        k = 16 * r.randint(0, 6); idx = r.randrange((CELLS * 8 - k) >> sz)
        ws += [0x9100001f | k << 10 | 9 << 5]; base = 31
    elif cls == "sp-misaligned":                # in the data area, readable and writable, but not a multiple of 16
        k = r.choice([1, 2, 3, 4, 7, 8, 8, 8, 9, 12, 15, 24, 40, 56, 72]); idx = r.randrange(0, 4)
        ws += [0x9100001f | k << 10 | 9 << 5]; base = 31
    else:
        a = r.choice([0x1000, 0x4ff000, 0x600000, 1 << 40])
        a = a if cls == "sp-unmapped-aligned" else a + r.choice([1, 4, 8, 12])
        ws += const(10, a) + [0x9100015f]; base = 31; idx = r.randrange(0, 8)       # add sp, x10, #0
    w = (0x39400000 if load else 0x39000000) | sz << 30 | idx << 10 | base << 5 | rt
    ws.append(w)
    return ws, {"type": "test", "id": i, "insn": f"0x{w:08x}", "mnem": ("ldr" if load else "str") + "_uoff_" + SIZES[sz],
                "ops": {"size": sz, "imm12": idx, "rn": base, "rt": rt}, "class": cls}

def call_record(r, i):
    """One BL or BLR under test. The word it lands on stores X30 in cell 0, so the link is in the output."""
    ws = []
    for j in range(1, 9):
        ws += const(j, r.getrandbits(64))
    ws += [movz(9, DATA >> 16, 1), 0xeb02003f]
    keep = 0xf900013e                                   # str x30, [x9]
    fill = lambda n: [movk(r.randint(1, 8), r.getrandbits(16), r.randint(0, 3)) for _ in range(n)]
    cls = ["bl-forward", "bl-back", "blr", "blr-x30", "blr-far"][i % 5]
    n = r.randint(1, 40)
    if cls == "bl-forward":
        w = bl(n + 1); ws += [w] + fill(n) + [keep]; ops = {"imm26": n + 1}
    elif cls == "bl-back":                              # b over; L: keep; b end; fill; over: bl L; end:
        w = bl(-(n + 2)); ws += [b(n + 3), keep, b(n + 2)] + fill(n) + [w]; ops = {"imm26": (-(n + 2)) & 0x3ffffff}
    elif cls == "blr":
        rn = r.choice([10, 11, 12, 13, 14, 15, 16, 17])
        w = 0xd63f0000 | rn << 5; ws += const(rn, TEXT + 4 * (len(ws) + 5 + n)) + [w] + fill(n) + [keep]; ops = {"rn": rn}
    elif cls == "blr-x30":                              # the target is X30 as it was, the link is written after
        w = 0xd63f0000 | 30 << 5; ws += const(30, TEXT + 4 * (len(ws) + 5 + n)) + [w] + fill(n) + [keep]; ops = {"rn": 30}
    else:                                               # a BLR whose target is far below: the word after `b over`
        rn = r.choice([10, 17])
        w = 0xd63f0000 | rn << 5
        ws += [b(n + 3), keep, b(n + 6)] + fill(n) + const(rn, TEXT + 4 * (len(ws) + 1)) + [w]; ops = {"rn": rn}
    return ws, {"type": "test", "id": i, "insn": f"0x{w:08x}", "mnem": "bl" if w >> 26 == 0x25 else "blr", "ops": ops, "class": cls}

def epilogue():
    ws = [0xf9000000 | (CELLS + i) << 10 | 9 << 5 | (i + 1) for i in range(8)]      # str x(i+1), [x9, #8*(CELLS+i)]
    ws += [0xd2800020, 0xaa0903e1, movz(2, 8 * (CELLS + 8), 0), 0xd2800808, 0xd4000001,   # write(1, x9, n)
           0xd2800000, 0xd2800ba8, 0xd4000001]                                              # exit(0)
    return ws

def elf(words):
    code = b"".join(struct.pack("<I", w) for w in words)
    off = 64 + 2 * 56
    assert 0x400000 + off == TEXT
    eh = b"\x7fELF" + bytes([2, 1, 1, 0]) + bytes(8) + struct.pack("<HHIQQQIHHHHHH", 2, 183, 1, TEXT, 64, 0, 0, 64, 56, 2, 0, 0, 0)
    ph = struct.pack("<IIQQQQQQ", 1, 5, 0, 0x400000, 0x400000, off + len(code), off + len(code), 0x10000)
    ph += struct.pack("<IIQQQQQQ", 1, 6, 0, DATA, DATA, 0, 0x1000, 0x10000)
    return eh + ph + code

def main():
    from gen_tests import parse_lists
    a = sys.argv[1:]
    work = a[0]
    seed = int(a[a.index("--seed") + 1]) if "--seed" in a else 1
    count = int(a[a.index("--count") + 1]) if "--count" in a else 300
    r = random.Random(seed)
    faults = "--faults" in a
    memory = "--memory" in a
    calls = "--calls" in a
    recs = []
    if calls:
        made = [call_record(r, i) for i in range(count)]
        progs = [m[0] for m in made]; recs = [m[1] for m in made]
    elif memory:
        made = [memory_record(r, i) for i in range(count)]
        progs = [m[0] for m in made]; recs = [m[1] for m in made]
    else:
        progs = [program(r, faults) for _ in range(count)]
    os.makedirs(os.path.join(work, "antt/src"), exist_ok=True)
    os.makedirs(os.path.join(work, "elf"), exist_ok=True)
    import project; project.write(os.path.join(work, "antt/antt-project.json"), "G")
    open(os.path.join(work, "antt/src/Lib.antt"), "w").write("pub mod T\n")
    with open(os.path.join(work, "antt/src/T.antt"), "w") as f:
        f.write("from A64.Harness use outcome\nfrom Prim.Native.Nat use ℕ\nfrom std.List use List, [], ◌∷◌\n\n")
        f.write("pub outs : List (List ℕ)\nouts =\n    [ " + "\n    , ".join(
            f"outcome {TEXT} [ {', '.join(map(str, ws))} ] {TEXT + 4 * len(ws)} {DATA} {CELLS}" for ws in progs) + "\n    ]\n")
    p = subprocess.run(["antt", "nf", "--whole", "--step-limit", "40000000000", os.path.join(work, "antt/src/T.antt"), "outs"],
                       capture_output=True, text=True, cwd=os.path.join(work, "antt"))
    if p.returncode != 0:
        raise SystemExit(p.stdout[-3000:] + p.stderr[-3000:])
    outs = parse_lists("\n".join(l for l in p.stdout.splitlines() if "note:" not in l))
    assert len(outs) == count, (len(outs), count)
    kinds = {}
    nfault = nbus = 0
    with open(os.path.join(work, "elf/manifest.tsv"), "w") as mf:
        for i, (ws, o) in enumerate(zip(progs, outs)):
            assert len(o) in (1, 2, 8 + CELLS), f"program {i}: the model neither reached the epilogue nor faulted ({len(o)} values)"
            open(os.path.join(work, f"elf/p{i}"), "wb").write(elf(ws + epilogue()))
            if len(o) == 1:        # the model's run ended in a fault at address o[0]
                nfault += 1
                mf.write(f"p{i}\tSEGV\n")
            elif len(o) == 2:      # the model's run ended at a load or store through a stack pointer o[0], o[1] = o[0] % 16
                assert o[1] != 0 and o[1] == o[0] % 16
                nbus += 1
                mf.write(f"p{i}\tBUS\n")
            else:
                want = b"".join(struct.pack("<Q", v) for v in o[8:] + o[:8])
                mf.write(f"p{i}\t{want.hex()}\n")
            for w in ws:
                key = ("load" if w >> 22 & 0xff == 0xe5 else "store" if w >> 22 & 0xff == 0xe4 else
                       "b" if w >> 26 == 5 else "bl" if w >> 26 == 0x25 else "b.cond" if w >> 24 == 0x54 else
                       "cbz/cbnz" if w >> 25 & 0x3f == 0x1a else "br/blr/ret" if w >> 25 == 0x6b else "other")
                kinds[key] = kinds.get(key, 0) + 1
    if calls:
        import json, collections
        tab = collections.Counter()
        with open(os.path.join(work, "records.jsonl"), "w") as f:
            f.write(json.dumps({"type": "header", "format": "a64-model call records (NOT hx-trace-1)", "arch": "aarch64", "seed": seed,
                                "data_addr": f"0x{DATA:x}", "text_addr": f"0x{TEXT:x}",
                                "note": "the word the call lands on stores X30 in the first memory word; out is what the AnTT model says"}) + "\n")
            for rec, o, ws in zip(recs, outs, progs):
                assert len(o) > 2, "the model's run of a call record ended in a fault"
                at = TEXT + 4 * max(k for k, w in enumerate(ws) if f"0x{w:08x}" == rec["insn"])
                rec["pc"] = f"0x{at:x}"; rec["link"] = f"0x{o[8]:016x}"
                if os.environ.get("A64_MODEL_ASSERT", "1") == "1": assert o[8] == at + 4, (rec, hex(o[8]))
                rec["out"] = {"gpr1_8": [f"0x{v:016x}" for v in o[:8]], "mem": [{"addr": f"0x{DATA:x}", "words": [f"0x{v:016x}" for v in o[8:]]}]}
                f.write(json.dumps(rec) + "\n"); tab[rec["class"]] += 1
            f.write(json.dumps({"type": "footer", "records": len(recs)}) + "\n")
        print("records by class (in every one the model's link is the call's address + 4):", dict(sorted(tab.items())))
    if memory:
        import json, collections
        tab = collections.defaultdict(lambda: [0, 0, 0])
        with open(os.path.join(work, "records.jsonl"), "w") as f:
            f.write(json.dumps({"type": "header", "format": "a64-model memory records (NOT hx-trace-1: that format has no memory member yet)",
                                "arch": "aarch64", "seed": seed, "data_addr": f"0x{DATA:x}", "text_addr": f"0x{TEXT:x}",
                                "note": "outcome is what the AnTT model says; the run on the machine must agree, program by program (manifest.tsv)"}) + "\n")
            for rec, o in zip(recs, outs):
                rec["outcome"] = "ok" if len(o) > 2 else "fault"
                if len(o) <= 2: rec["fault"] = {"signal": "SIGSEGV" if len(o) == 1 else "SIGBUS"}
                else: rec["out"] = {"gpr1_8": [f"0x{v:016x}" for v in o[:8]], "mem": [{"addr": f"0x{DATA:x}", "words": [f"0x{v:016x}" for v in o[8:]]}]}
                f.write(json.dumps(rec) + "\n")
                tab[(rec["mnem"][:3], rec["class"])][0 if len(o) > 2 else len(o)] += 1
            f.write(json.dumps({"type": "footer", "records": len(recs)}) + "\n")
        print(f"{'insn':<5}{'class':<24}{'ok':>6}{'SIGSEGV':>9}{'SIGBUS':>8}   (what the model says)")
        for key in sorted(tab): print(f"{key[0]:<5}{key[1]:<24}{tab[key][0]:>6}{tab[key][1]:>9}{tab[key][2]:>8}")
        by = collections.Counter((rec["ops"]["size"], rec["ops"]["rt"] == 31) for rec in recs)
        print("by size (0..3):", [sum(v for k, v in by.items() if k[0] == z) for z in range(4)], " with the zero register as Rt:", sum(v for k, v in by.items() if k[1]))
    print(f"programs: {count}  words: {sum(map(len, progs))}  by kind: {dict(sorted(kinds.items()))}  programs the model ends in a fault: {nfault}; in a misaligned stack pointer: {nbus}")

if __name__ == "__main__":
    main()
