#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""A whole function run for real: a call (BL), `prologue`, the code of a random command of upstream's word
language as the body, `epilogue`, the return; as the theorem `runs_function` of src/Proc/Function.antt has it.

usage: gen_function.py WORKDIR [--seed S] [--count N] [--only NAME,NAME]
The caller sets SP = P + 32 inside the data area (so the function's frame pointer is P, its save area the 24
bytes from P, and its locals the bytes below P), changes X27, calls, and after the return stores SP, X29 and X27
at the thread pointer. The commands are gen_up.py's with HOLE set: nothing is stored in the save area (the
hypothesis `outside` of the theorem); every command ends with three loads from the save area, stored elsewhere.
Expected memory: upstream's `after` of the command over the memory with the three registers saved (`saved` of
src/Frame/Runs.antt), as the theorem's `Returned.mem` says, computed by `antt nf` with the unchanged src; then
the three words the caller stores. Every instruction word comes from `antt nf`, but for the frame of gen_up.elf.
Variants: g00 is src as it is and must pass everything. f01..f04 change one piece of text in a copy of
src/Frame/Code.antt, m01..m19 one piece in src/Up/Code.antt (up_mutants.py), and must fail (negative control).
"""
import json, os, random, shutil, struct, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_up, gen_frame, up_mutants
from gen_tests import parse_lists
HERE = os.path.dirname(os.path.abspath(__file__)); MODEL = os.path.dirname(HERE)
TEXT, IMAGE, DATA, P, THREAD, AREA = gen_up.TEXT, gen_up.IMAGE, gen_up.DATA, gen_up.P, gen_up.THREAD, gen_up.AREA
QUADS = (TEXT - IMAGE) // 4 + 5 + 4          # the prologue is the tenth word of the text
RET = TEXT + 4 * (5 + 3)                     # the word after the BL
X27 = IMAGE - 16                             # the caller's X27
VARIANTS = ([("g00", None, None, None, "no change")]
            + [(n, "src/Frame/Code.antt", o, w, t) for n, o, w, t in gen_frame.VARIANTS[1:]]
            + [(n, "src/Up/Code.antt", o, w, t) for n, o, w, t in up_mutants.MUTANTS[1:]])
HEAD = ("from A64.Compile use enc_bin\nfrom A64.Frame.Code use epilogue, prologue\nfrom A64.Frame.Runs use saved\n"
        "from A64.Harness use cells_of, image, length\nfrom A64.Up.Calls use enc_bl\n"
        "from A64.Up.Code use command_code, enc_addi, enc_b, enc_store, enc_subi\n"
        "from Prim.Native.Nat use suc, ℕ, ◌%◌, ◌*◌, ◌+◌\n"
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

def source(cmds, sizes, init):
    out = [HEAD]
    out.append(f"places : Places\nplaces (function_item c) = none\nplaces (descriptor_item c) = none\n"
               f"places (table_item c) = none\nplaces (static_item n) = some ({DATA - IMAGE} + n % {AREA - 16})\n"
               f"places (local_item n) = none\nplaces (routine_item c) = none\n\n")
    out.append(f"frame : Frame\nframe = record {{ pointer = {P}; image = {IMAGE}; thread = {THREAD}; places = places }}\n\n")
    out.append(f"init : ℕ → ℕ\ninit = saved {P + 32} {P} {RET} {X27} (image {DATA} [ {', '.join(map(str, init))} ])\n\n")
    for i, (c, n) in enumerate(zip(cmds, sizes)):
        out.append(f"c{i} : Command\nc{i} = {c}\n\n")
        out.append(f"f{i} : List ℕ\nf{i} = prologue {n} {QUADS} ++ (command_code places c{i} ++ epilogue)\n\n")
    out.append("pub code : List (List ℕ)\ncode =\n    [ " + "\n    , ".join(
        f"[ enc_subi 27 27 16, enc_addi 31 29 32, enc_bl 2, enc_b (suc (length f{i})) ] ++ (f{i} ++ "
        f"[ enc_addi 10 31 0, enc_store Bits64 10 28 0, enc_store Bits64 29 28 1, enc_store Bits64 27 28 2 ])"
        for i in range(len(cmds))) + "\n    ]\n\n")
    out.append("pub mems : List (List ℕ)\nmems =\n    [ " + "\n    , ".join(
        f"cells_of (after frame c{i} init) {DATA} {AREA // 8}" for i in range(len(cmds))) + "\n    ]\n")
    return "".join(out)

def main():
    a = sys.argv[1:]; work = a[0]
    seed = int(a[a.index("--seed") + 1]) if "--seed" in a else 1
    count = int(a[a.index("--count") + 1]) if "--count" in a else 100
    chosen = [v for v in VARIANTS if "--only" not in a or v[0] in a[a.index("--only") + 1].split(",")]
    gen_up.HOLE = True
    r = random.Random(seed)
    data = bytes(r.choice([0, 1, 255, r.getrandbits(8)]) if (i // 64) % 2 else r.getrandbits(8) for i in range(AREA))
    init = struct.unpack(f"<{AREA // 4}I", data)
    seen = "then (store Bits64 ({}) (load Bits64 (above 8))) (then (store Bits64 ({}) (load Bits64 (above 16))) (store Bits64 ({}) (load Bits64 (above 0))))"
    cmds = [f"then ({gen_up.probed(r, gen_up.command(r, 3))}) ({seen.format(gen_up.item(1856), gen_up.item(1864), gen_up.item(1872))})"
            for _ in range(count)]
    sizes = [r.choice([1024, 1024, 1040, 2048, 4080, 16 * r.randint(64, 255)]) for _ in range(count)]
    os.makedirs(os.path.join(work, "elf"), exist_ok=True)
    proj = json.load(open(os.path.join(MODEL, "antt-project.json")))
    mems = None
    for name, path, old, new, what in chosen:
        m = os.path.join(work, "models", name); shutil.rmtree(m, ignore_errors=True); os.makedirs(m)
        shutil.copytree(os.path.join(MODEL, "src"), os.path.join(m, "src"))
        shutil.copy(os.path.join(MODEL, "antt-project.json"), m)
        if old is not None:
            p = os.path.join(m, path); s = open(p).read()
            assert s.count(old) == 1, name
            open(p, "w").write(s.replace(old, new))
        w = os.path.join(work, "antt-" + name); os.makedirs(os.path.join(w, "antt/src"), exist_ok=True)
        mounts = dict(proj["mounts"]); mounts["A64"] = m
        json.dump({"name": "G", "mounts": mounts, "native-extensions": proj["native-extensions"]},
                  open(os.path.join(w, "antt/antt-project.json"), "w"))
        open(os.path.join(w, "antt/src/Lib.antt"), "w").write("pub mod T\n")
        open(os.path.join(w, "antt/src/T.antt"), "w").write(source(cmds, sizes, init))
        code = parse_lists(gen_up.nf(w, "code"))
        if mems is None:
            assert old is None, "the first variant must be the unchanged one: it gives the expected memory"
            mems = parse_lists(gen_up.nf(w, "mems"))
        assert len(code) == count and len(mems) == count
        changed = 0
        with open(os.path.join(work, "elf/manifest.tsv"), "a") as mf:
            for i, (ws, cells) in enumerate(zip(code, mems)):
                assert len(cells) == AREA // 8
                want = bytearray(b"".join(struct.pack("<Q", v) for v in cells))
                changed += bytes(want) != data
                want[THREAD - DATA:THREAD - DATA + 24] = struct.pack("<QQQ", P + 32, P, X27)
                open(os.path.join(work, f"elf/{name}_{i}"), "wb").write(gen_up.elf(ws, data))
                mf.write(f"{name}_{i}\t{bytes(want).hex()}\n")
        print(f"{name}  {what}: {count} programs, {sum(map(len, code))} instruction words from AnTT, "
              f"the command changes memory in {changed}", flush=True)
    with open(os.path.join(work, "elf/mutants.tsv"), "w") as f:
        for name, path, old, new, what in chosen: f.write(f"{name}\t{what}\n")
    print("constructor uses: " + ", ".join(f"{k} {v}" for k, v in sorted(gen_up.used.items())))

if __name__ == "__main__":
    main()
