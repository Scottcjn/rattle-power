#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""Random commands of upstream's word language (RattleMini.Words) -> code from src/Up/Code.antt and expected
memory from upstream's own `after` (RattleMiniProof.Machine.Meaning), both computed by `antt nf` -> ELF files.

usage: gen_up.py WORKDIR [--seed S] [--count N] [--faults] [--prefix NAME]
--faults: the data area starts as zeros and some commands get an access that upstream's CanRun does not allow (a
  store into the text or to an unmapped address, a load from an unmapped address), sometimes on one side of a
  branch only. What is expected then comes from the model's own run of the compiled code (Harness.outcome): where
  it ends in a fault the program must die of SIGSEGV with no output; where it reaches the end, the data area must
  be the model's. The theorem `command_runs` says nothing of these programs.
Environment A64_MODEL: a copy of this folder whose src/Up/Code.antt is used as the compiler (for mutants).
Covers every constructor that `Covered` / `Compiles` admit: number, below, above, address_of, thread_pointer,
load, unary (all five), binary (all fifteen), choose, long_quotient, long_remainder (both halves), compare_bytes;
skip, then, branch, store, store_long, copy, move_bytes, fill_bytes, spread.
Every command is `then (a random command) (then p1 (then p2 p3))` where p1, p2, p3 are three probes of different
kinds out of the 15 of `PROBES`: each kind is a short command whose result is wrong under a compiler that gets
one particular thing wrong (see up_mutants.py), stored at its own place near the end of the data area.
The ELF sets X27 = image, X28 = thread, X29 = pointer, runs the code, and writes the data area to standard output.
Environment A64_FRAMED=1 (set by gen_framed.py): the code is `framed_code` of src/Proc/Framed.antt, X27 starts as
  an address that is not the image, and the 8 bytes below the frame pointer hold the image's address.
Text at 0x400000 (R+X), data at 0x500000 (R+W, 2048 bytes). Every generated command satisfies upstream's CanRun
by construction: addresses stay inside the data area and divisors are made odd.
"""
import json, os, random, struct, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
MODEL = os.environ.get("A64_MODEL") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FAULTS = False
FRAMED = os.environ.get("A64_FRAMED") == "1"   # gen_framed.py: the code is `framed_code` of src/Proc/Framed.antt
HOLE = False      # gen_function.py: nothing is stored in the 24 bytes from P (a function's save area)
TEXT, IMAGE, DATA, P, THREAD, AREA = 0x4000b0, 0x400000, 0x500000, 0x500400, 0x500600, 0x800
PLAIN = ["add", "subtract", "multiply", "multiply_high", "and", "or", "xor", "shift_left", "shift_right",
         "shift_right_signed", "is_equal", "is_below", "is_less"]
WIDTHS = ["Bits8", "Bits16", "Bits32", "Bits64"]
used = {}

def note(k): used[k] = used.get(k, 0) + 1

def clear(v, room): return not HOLE or v + room <= P or v >= P + 24

def bad(r, store):
    """an address that may not be accessed: unmapped, or (for a store) in the text"""
    note("bad address")
    v = r.choice([0, 8, 0x7000000 + 8 * r.randint(0, 1000)] + ([IMAGE + 8 * r.randint(0, 40)] if store else []))
    return f"number {v}", 1

def addr(r, depth, store=False):
    """a word whose value is an address in the data area with at least 16 bytes of room"""
    if FAULTS and r.random() < 0.12: return bad(r, store)
    k = r.random()
    if k < 0.25: note("below"); return f"below {r.randint(16, 0x400)}", 1
    if k < 0.5: note("above"); return f"above {r.randint(24 if HOLE else 0, 0x3f0)}", 1
    if k < 0.65:
        n = r.randint(0, 5000)
        while not clear(DATA + n % (AREA - 16), 16): n = r.randint(0, 5000)
        note("address_of"); return f"address_of (static_item {n})", 1
    if k < 0.75 or depth == 0: note("thread_pointer"); return "thread_pointer", 1
    w, h = word(r, depth - 1)          # data-dependent: P - 0x400 + (w and 0x7f0)
    note("below"); note("number"); note("add"); note("and")
    return f"binary add (below 1024) (binary and ({w}) (number {1008 if HOLE else 2032}))", max(1, 1 + max(h, 2))

def fixed(r, room):
    """an address word whose value is known here, with at least `room` bytes of the data area after it"""
    while True:
        k = r.random()
        if k < 0.3: n = r.randint(16, 0x400); t, v = f"below {n}", P - n; note("below")
        elif k < 0.6: n = r.randint(0, 0x3f0); t, v = f"above {n}", P + n; note("above")
        elif k < 0.9: n = r.randint(0, 5000); t, v = f"address_of (static_item {n})", DATA + n % (AREA - 16); note("address_of")
        else: t, v = "thread_pointer", THREAD; note("thread_pointer")
        if DATA + AREA - v >= room and clear(v, room): return t, v

def near(r, v, room):
    """an address word within 24 bytes of v, so that ranges overlap"""
    while True:
        w = v + r.randint(-24, 24)
        if DATA <= w and DATA + AREA - w >= room and clear(w, room):
            note("above") if w >= P else note("below")
            return (f"above {w - P}" if w >= P else f"below {P - w}"), w

def small(r, depth, most):
    """a count word: at most `most` (a power of two, minus one, when data-dependent)"""
    if depth == 0 or r.random() < 0.5:
        note("number"); return f"number {r.randint(0, most)}", 1
    w, h = word(r, depth - 1); note("and"); note("number")
    return f"binary and ({w}) (number {most})", max(h, 2)

def number(r):
    note("number")
    return f"number {r.choice([0, 1, 2, 63, 64, (1 << 63), (1 << 64) - 1, r.getrandbits(64), r.getrandbits(16), r.getrandbits(6), (1 << 64) + r.getrandbits(40)])}", 1

def word(r, depth):
    k = r.random()
    if depth >= 1 and not FAULTS and r.random() < 0.06:
        sub = min(depth - 1, 1)
        a, ha = word(r, sub); b, hb = word(r, sub); c, hc = word(r, sub); e, he = word(r, sub)
        op = r.choice(["long_quotient", "long_remainder"]); note(op); note("or"); note("number")
        return (f"{op} {r.choice(['low', 'high'])} ({a}) ({b}) (binary or ({c}) (number 1)) ({e})",
                max(7, ha, 1 + hb, 2 + max(hc, 2), 3 + he))
    if depth == 0 or k < 0.15: return number(r)
    if k < 0.33:
        a, h = addr(r, depth - 1); note("load")
        return f"load {r.choice(WIDTHS)} ({a})", h
    if k < 0.38: return addr(r, depth - 1)
    if k < 0.40:
        note("address_of"); return f"address_of (local_item {r.randint(0, 9)})", 1
    if k < 0.46 and not FAULTS:
        a, va = fixed(r, 32)
        b, vb = near(r, va, 32) if r.random() < 0.6 else fixed(r, 32)
        c, hc = small(r, depth - 1, 31); note("compare_bytes")
        return f"compare_bytes ({a}) ({b}) ({c})", max(4, 2 + hc)
    if k < 0.56:
        a, h = word(r, depth - 1)
        u = r.choice(["zero_extend", "sign_extend_from", "leading_zeros", "trailing_zeros"] + ([] if FAULTS else ["count_ones"])); note(u)
        if u in ("zero_extend", "sign_extend_from"): u += " " + r.choice(WIDTHS)
        return f"unary ({u}) ({a})", h
    if k < 0.66:
        t, ht = word(r, depth - 1); a, ha = word(r, depth - 1); b, hb = word(r, depth - 1); note("choose")
        return f"choose ({t}) ({a}) ({b})", max(ht, ha, hb)
    a, ha = word(r, depth - 1); b, hb = word(r, depth - 1)
    if k < 0.76:
        op = r.choice(["divide", "remainder"]); note(op); note("or"); note("number")
        b, hb = f"binary or ({b}) (number 1)", max(hb, 2)      # never zero
    else:
        op = r.choice(PLAIN); note(op)
    return f"binary {op} ({a}) ({b})", max(ha, 1 + hb)

def item(n):
    """the address DATA + n, for n below AREA - 16"""
    note("address_of"); return f"address_of (static_item {n})"

def seq(cs):
    for _ in cs[1:]: note("then")
    out = cs[-1]
    for c in reversed(cs[:-1]): out = f"then ({c}) ({out})"
    return out

def lively(r, room):
    """an offset in the data area, in one of the blocks of 64 random bytes, with `room` bytes left in the block"""
    return 128 * (r.choice([0, 1, 2, 3, 4, 5, 6, 9]) if HOLE else r.randint(0, 9)) + r.randint(0, 64 - room)

def probe(r, kind, slot):
    """a command of the given kind that stores what it finds at DATA + slot (and up to 24 bytes after)"""
    def num(v): note("number"); return f"number {v}"
    def keep(w, at=0): note("store"); return f"store Bits64 ({item(slot + at)}) ({w})"
    x = r.getrandbits(64)
    if kind == "subtract":
        note("subtract"); return keep(f"binary subtract ({num(x)}) ({num(r.randint(1, (1 << 63) - 1))})")
    if kind == "is_below":
        note("is_below"); return keep(f"binary is_below ({num(x)}) ({num(x ^ (1 << r.randint(0, 63)))})")
    if kind == "copy":
        n = r.randint(4, 24); note("copy")
        return f"copy {n} ({item(1280 + r.randint(0, 600))}) ({item(lively(r, 2 * n))})"
    if kind == "choose":
        note("choose"); return keep(f"choose ({num(0)}) ({num(x)}) ({num(r.getrandbits(64) | 1)})")
    if kind == "store_long":
        note("store_long"); return f"store_long ({item(slot)}) ({num(x)}) ({num(x ^ (1 + r.getrandbits(63)))})"
    if kind == "shift_right":
        note("shift_right"); return keep(f"binary shift_right ({num(x | (1 << 63))}) ({num(r.randint(1, 63))})")
    if kind == "compare_bytes":
        a = lively(r, 8); b = a + 64 * r.randint(1, 3); note("compare_bytes"); note("store"); note("store")
        return seq([f"store Bits8 ({item(a)}) ({num(1)})", f"store Bits8 ({item(b)}) ({num(2)})",
                    keep(f"compare_bytes ({item(a)}) ({item(b)}) ({num(1)})")])
    if kind == "move_back":
        n = r.randint(9, 30); a = lively(r, 64); note("move_bytes")
        return f"move_bytes ({item(a + r.randint(1, 8))}) ({item(a)}) ({num(n)})"
    if kind == "trailing_zeros":
        note("trailing_zeros"); return keep(f"unary (trailing_zeros) ({num(x)})")
    if kind == "fill":
        n = r.randint(3, 40); note("fill_bytes")
        return f"fill_bytes ({item(lively(r, 64))}) ({num((n + r.randint(1, 200)) % 256)}) ({num(n)})"
    if kind == "below":
        note("below"); note("load"); return keep(f"load Bits64 (below {r.randint(8, 56)})")
    if kind == "spread":
        size = r.randint(1, 8); count = r.randint(1, 6); note("spread")
        return f"spread ({item(lively(r, 64))}) {size} {count}"
    if kind == "remainder":
        note("remainder"); return keep(f"binary remainder ({num(x | (1 << 63))}) ({num(r.getrandbits(40) | 3)})")
    if kind == "sign_extend":
        w = r.choice(WIDTHS[:3]); bits = {"Bits8": 8, "Bits16": 16, "Bits32": 32}[w]; note("sign_extend_from")
        return keep(f"unary (sign_extend_from {w}) ({num(x | (1 << (bits - 1)))})")
    assert kind == "long"
    bits = r.randint(1, 128); divisor = r.getrandbits(bits) | (1 << (bits - 1))
    a, b = num(x), num(r.getrandbits(64)); c, e = num(divisor % (1 << 64)), num(divisor >> 64)
    out = []
    for i, (op, half) in enumerate([("long_quotient", "low"), ("long_quotient", "high"), ("long_remainder", "low"),
                                    ("long_remainder", "high")]):
        note(op)
        if i < 3: out.append(keep(f"{op} {half} ({a}) ({b}) ({c}) ({e})", 8 * i))
        else:     # the last one through a register above X1, and narrower
            note("add"); note("store")
            out.append(f"store Bits32 ({item(slot + 24)}) (binary add ({num(0)}) ({op} {half} ({a}) ({b}) ({c}) ({e})))")
    return seq(out)

PROBES = ["subtract", "is_below", "copy", "choose", "store_long", "shift_right", "compare_bytes", "move_back",
          "trailing_zeros", "fill", "below", "spread", "remainder", "sign_extend", "long"]

def probed(r, c):
    kinds = r.sample(PROBES, 3)
    return seq([c] + [probe(r, k, 1920 + 32 * i) for i, k in enumerate(kinds)])

def command(r, depth):
    k = r.random()
    if FAULTS and k >= 0.5:
        to, ht = addr(r, 1, True); v, hv = word(r, r.randint(0, 2)); note("store")
        return f"store {r.choice(WIDTHS)} ({to}) ({v})"
    if depth > 0 and k < 0.3:
        a = command(r, depth - 1); b = command(r, depth - 1); note("then")
        return f"then ({a}) ({b})"
    if depth > 0 and k < 0.5:
        t, h = word(r, r.randint(0, 3)); a = command(r, depth - 1); b = command(r, depth - 1); note("branch")
        assert h <= 15
        return f"branch ({t}) ({a}) ({b})"
    if k < 0.53: note("skip"); return "skip"
    if k < 0.60:
        size = r.randint(0, 40); to, vt = fixed(r, 64)
        while True:
            fr, vf = near(r, vt, 64) if r.random() < 0.5 else fixed(r, 64)
            if vf == vt or vt + size <= vf or vf + size <= vt: break
        note("copy"); return f"copy {size} ({to}) ({fr})"
    if k < 0.67:
        to, vt = fixed(r, 64); fr, vf = near(r, vt, 64) if r.random() < 0.7 else fixed(r, 64)
        c, hc = small(r, 2, 63); assert hc <= 13
        note("move_bytes"); return f"move_bytes ({to}) ({fr}) ({c})"
    if k < 0.72:
        to, vt = fixed(r, 64); b, hb = word(r, r.randint(0, 2)); c, hc = small(r, 2, 63); assert hb <= 14 and hc <= 13
        note("fill_bytes"); return f"fill_bytes ({to}) ({b}) ({c})"
    if k < 0.77:
        size = r.randint(1, 8); count = r.randint(1, 7); to, vt = fixed(r, 64)
        note("spread"); return f"spread ({to}) {size} {count}"
    to, ht = addr(r, 2)
    if k < 0.90:
        v, hv = word(r, r.randint(1, 4)); note("store")
        assert ht <= 15 and hv <= 14
        return f"store {r.choice(WIDTHS)} ({to}) ({v})"
    a, ha = word(r, r.randint(1, 3)); b, hb = word(r, r.randint(1, 3)); note("store_long")
    assert ht <= 15 and ha <= 14 and hb <= 13
    return f"store_long ({to}) ({a}) ({b})"

def elf(words, data):
    pre = [0xd2a0081b,                                  # movz x27, #0x40, lsl #16
           0xd280c01c, 0xf2a00a1c,                      # movz x28, #0x600; movk x28, #0x50, lsl #16
           0xd280801d, 0xf2a00a1d]                      # movz x29, #0x400; movk x29, #0x50, lsl #16
    if FRAMED: pre[0] = 0xd2a0083b                      # movz x27, #0x41, lsl #16: not the image
    post = [0xd2800020, 0xd2a00a01, 0xd2810002, 0xd2800808, 0xd4000001,   # write(1, 0x500000, 0x800)
            0xd2800000, 0xd2800ba8, 0xd4000001]                           # exit(0)
    code = b"".join(struct.pack("<I", w) for w in pre + words + post)
    off = 64 + 2 * 56
    eh = b"\x7fELF" + bytes([2, 1, 1, 0]) + bytes(8) + struct.pack("<HHIQQQIHHHHHH", 2, 183, 1, TEXT, 64, 0, 0, 64, 56, 2, 0, 0, 0)
    ph = struct.pack("<IIQQQQQQ", 1, 5, 0, 0x400000, 0x400000, off + len(code), off + len(code), 0x10000)
    ph += struct.pack("<IIQQQQQQ", 1, 6, 0x10000, DATA, DATA, AREA, AREA, 0x10000)
    body = eh + ph + code
    assert len(body) <= 0x10000
    return body + bytes(0x10000 - len(body)) + data

def nf(work, name):
    p = subprocess.run(["antt", "nf", "--whole", "--step-limit", "400000000000", os.path.join(work, "antt/src/T.antt"), name],
                       capture_output=True, text=True, cwd=os.path.join(work, "antt"))
    if p.returncode != 0:
        raise SystemExit(p.stdout[-3000:] + p.stderr[-3000:])
    return "\n".join(l for l in p.stdout.splitlines() if "note:" not in l)

def main():
    global FAULTS
    from gen_tests import parse_lists
    a = sys.argv[1:]
    work = a[0]
    FAULTS = "--faults" in a
    prefix = a[a.index("--prefix") + 1] if "--prefix" in a else "p"
    seed = int(a[a.index("--seed") + 1]) if "--seed" in a else 1
    count = int(a[a.index("--count") + 1]) if "--count" in a else 300
    r = random.Random(seed)
    data = bytes(r.choice([0, 1, 255, r.getrandbits(8)]) if (i // 64) % 2 else r.getrandbits(8) for i in range(AREA))
    if FAULTS: data = bytes(AREA)
    if FRAMED: data = data[:P - 8 - DATA] + struct.pack("<Q", IMAGE) + data[P - DATA:]   # the frame's image slot
    pre = "[ 0xd2a0081b, 0xd280c01c, 0xf2a00a1c, 0xd280801d, 0xf2a00a1d ]"
    init = struct.unpack(f"<{AREA // 4}I", data)
    cmds = [command(r, 3) if FAULTS else probed(r, command(r, 3)) for _ in range(count)]
    os.makedirs(os.path.join(work, "antt/src"), exist_ok=True)
    os.makedirs(os.path.join(work, "elf"), exist_ok=True)
    proj = json.load(open(os.path.join(MODEL, "antt-project.json")))
    mounts = dict(proj["mounts"]); mounts["A64"] = MODEL
    json.dump({"name": "G", "mounts": mounts, "native-extensions": proj["native-extensions"]},
              open(os.path.join(work, "antt/antt-project.json"), "w"))
    open(os.path.join(work, "antt/src/Lib.antt"), "w").write("pub mod T\n")
    with open(os.path.join(work, "antt/src/T.antt"), "w") as f:
        f.write("from A64.Harness use cells_of, image, length, outcome\n"
                + ("from A64.Proc.Framed use framed_code\n" if FRAMED else "") + "from A64.Up.Code use command_code\n"
                "from Prim.Native.Nat use ℕ, ◌%◌, ◌*◌, ◌+◌\n"
                "from Rattle.assembler.specs.Instructions use Bits16, Bits32, Bits64, Bits8\n"
                "from RattleMini.Item use\n    Item, Places, descriptor_item, function_item, local_item, routine_item, static_item, table_item\n"
                "from RattleMini.Words use\n    Command, above, add, address_of, and, below, binary, branch, choose, compare_bytes, copy, count_ones,\n"
                "    divide, fill_bytes, high, is_below, is_equal, is_less, leading_zeros, load, long_quotient, long_remainder,\n"
                "    low, move_bytes, multiply, multiply_high,\n"
                "    number, or, remainder, shift_left, shift_right, shift_right_signed, sign_extend_from, skip, spread, store,\n"
                "    store_long, subtract, then,\n"
                "    thread_pointer, trailing_zeros, unary, xor, zero_extend\n"
                "from RattleMiniProof.Machine.Meaning use Frame, after\n"
                "from std.List use List, [], ◌++◌, ◌∷◌\nfrom std.Option use none, some\n\n")
        f.write(f"places : Places\nplaces (function_item c) = none\nplaces (descriptor_item c) = none\n"
                f"places (table_item c) = none\nplaces (static_item n) = some ({DATA - IMAGE} + n % {AREA - 16})\n"
                f"places (local_item n) = none\nplaces (routine_item c) = none\n\n")
        f.write(f"frame : Frame\nframe = record {{ pointer = {P}; image = {IMAGE}; thread = {THREAD}; places = places }}\n\n")
        f.write(f"init : ℕ → ℕ\ninit = image {DATA} [ {', '.join(map(str, init))} ]\n\n")
        for i, c in enumerate(cmds):
            f.write(f"c{i} : Command\nc{i} = {c}\n\n")
        f.write("pub code : List (List ℕ)\ncode =\n    [ " + "\n    , ".join(f"{'framed_code' if FRAMED else 'command_code'} places c{i}" for i in range(count)) + "\n    ]\n\n")
        if FAULTS:
            f.write("pub mems : List (List ℕ)\nmems =\n    [ " + "\n    , ".join(
                f"outcome {TEXT} ({pre} ++ command_code places c{i}) ({TEXT} + 4 * length ({pre} ++ command_code places c{i})) {DATA} {AREA // 8}"
                for i in range(count)) + "\n    ]\n")
        else:
            f.write("pub mems : List (List ℕ)\nmems =\n    [ " + "\n    , ".join(
                f"cells_of (after frame c{i} init) {DATA} {AREA // 8}" for i in range(count)) + "\n    ]\n")
    code = parse_lists(nf(work, "code"))
    mems = parse_lists(nf(work, "mems"))
    assert len(code) == count and len(mems) == count, (len(code), len(mems))
    changed = nfault = skipped = 0
    with open(os.path.join(work, "elf/manifest.tsv"), "a") as mf:
        for i, (ws, m) in enumerate(zip(code, mems)):
            assert 0 not in ws
            if FAULTS:
                if len(m) == 1:              # the model's run ended in a fault at address m[0]
                    nfault += 1
                    open(os.path.join(work, f"elf/{prefix}{i}"), "wb").write(elf(ws, data))
                    mf.write(f"{prefix}{i}\tSEGV\n")
                    continue
                assert len(m) != 2, "a misaligned stack pointer: the compiled code never uses SP as a base"
                if len(m) != 8 + AREA // 8:  # the model did not reach the end in its 400 steps
                    skipped += 1
                    continue
                m = m[8:]
            assert len(m) == AREA // 8
            want = b"".join(struct.pack("<Q", v) for v in m)
            changed += want != data
            open(os.path.join(work, f"elf/{prefix}{i}"), "wb").write(elf(ws, data))
            mf.write(f"{prefix}{i}\t{want.hex()}\n")
    if FAULTS:
        print(f"commands: {count}  the model's run of the compiled code ends in a fault: {nfault}; reaches the end: "
              f"{count - nfault - skipped} (memory changed in {changed}); left out, over 400 steps: {skipped}")
    else:
        print(f"commands: {count}  instruction words emitted by AnTT: {sum(map(len, code))}  "
              f"commands whose meaning (upstream `after`) changes memory: {changed}")
    print("constructor uses: " + ", ".join(f"{k} {v}" for k, v in sorted(used.items())))

if __name__ == "__main__":
    main()
