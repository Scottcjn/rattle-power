#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""A static aarch64 ELF that ends with exit_group(status), the status computed by code from the proved compiler.

usage: gen_demo.py WORKDIR
The program is one command c and one word w of upstream's word language (RattleMini.Words). `antt nf` gives
  the instruction words: command_code places c, then word_code places w 0    (src/Up/Code.antt)
  the status expected:   value frame (after frame c memory) w              (upstream's Machine/Meaning.antt)
and `antt check` checks, for this c and w, the theorems' side conditions `Compiles c`, `Covered w`, the height
bound, and that every word is a small-machine instruction (`command_emits`, `word_emits`).
Written by hand and not proved: the ELF header and program headers, five words that set X27, X28, X29, and three
words at the end (mov x0, x1; movz x8, #94; svc #0). The table of bytes goes to WORKDIR/demo-table.txt.
"""
import json, os, struct, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
MODEL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMAGE, DATA, P, THREAD, AREA = 0x400000, 0x500000, 0x500400, 0x500600, 0x800
C = ("then (fill_bytes (above 0) (number 90) (number 16)) "
     "(then (copy 8 (below 16) (above 8)) "
     "(store Bits64 (below 8) (binary add (unary count_ones (load Bits64 (below 16))) "
     "(choose (compare_bytes (above 0) (above 8) (number 8)) (number 1000) (number 10)))))")
W = "load Bits8 (below 8)"
PRE = [0xd2a0081b, 0xd280c01c, 0xf2a00a1c, 0xd280801d, 0xf2a00a1d]
POST = [0xaa0103e0, 0xd2800bc8, 0xd4000001]

def nf(work, name):
    p = subprocess.run(["antt", "nf", "--whole", "--step-limit", "400000000000", os.path.join(work, "antt/src/T.antt"), name],
                       capture_output=True, text=True, cwd=os.path.join(work, "antt"))
    if p.returncode != 0:
        raise SystemExit(p.stdout[-3000:] + p.stderr[-3000:])
    return "\n".join(l for l in p.stdout.splitlines() if "note:" not in l)

def main():
    from gen_tests import parse_lists
    work = sys.argv[1]
    os.makedirs(os.path.join(work, "antt/src"), exist_ok=True)
    os.makedirs(os.path.join(work, "elf"), exist_ok=True)
    proj = json.load(open(os.path.join(MODEL, "antt-project.json")))
    mounts = dict(proj["mounts"]); mounts["A64"] = MODEL
    json.dump({"name": "G", "mounts": mounts, "native-extensions": proj["native-extensions"]},
              open(os.path.join(work, "antt/antt-project.json"), "w"))
    open(os.path.join(work, "antt/src/Lib.antt"), "w").write("pub mod T\n")
    open(os.path.join(work, "antt/src/T.antt"), "w").write(f"""from A64.Harness use image
from A64.Theorem use len
from A64.Up.Code use Compiles, Covered, command_code, height, word_code
from A64.Up.Emits use Emitted, command_emits, word_emits
from Prim.Native.Nat use ℕ, ◌%◌, ◌+◌, ◌<◌, ◌≤◌
from Rattle.assembler.specs.Instructions use Bits64, Bits8
from RattleMini.Item use
    Item, Places, descriptor_item, function_item, local_item, routine_item, static_item, table_item
from RattleMini.Words use
    Command, Word, above, add, below, binary, choose, compare_bytes, copy, count_ones, fill_bytes, load, number,
    store, then, unary
from RattleMiniProof.Machine.Meaning use Frame, after, value
from std.List use List, [], ◌++◌, ◌∷◌
from std.Option use none, some

pub places : Places
places (function_item c) = none
places (descriptor_item c) = none
places (table_item c) = none
places (static_item n) = none
places (local_item n) = none
places (routine_item c) = none

frame : Frame
frame = record {{ pointer = {P}; image = {IMAGE}; thread = {THREAD}; places = places }}

pub c : Command
c = {C}

pub w : Word
w = {W}

-- the data area starts as zeros
init : ℕ → ℕ
init = image {DATA} []

pub code : List (List ℕ)
code = [ command_code places c, word_code places w 0 ]

pub status : ℕ
status = value frame (after frame c init) w

-- the side conditions of `command_runs` and `word_runs` that do not depend on the machine's state
pub compiles : Compiles c
unfolding c Compiles Covered height
compiles =
    ( (tt, tt, tt, omega, omega, omega)
    , ((tt, tt, omega, omega), (tt, (tt, ((tt, tt, tt), tt, tt)), omega, omega))
    )

pub covered : Covered w
unfolding w Covered
covered = tt

pub fits : 0 + height w ≤ 15
unfolding w height
fits = omega

-- every word of the code is the word of a small-machine instruction with its fields in range
pub command_emitted : len (command_code places c) < 262144 → Emitted (command_code places c)
command_emitted = command_emits places c compiles

pub word_emitted : len (word_code places w 0) < 262144 → Emitted (word_code places w 0)
word_emitted = word_emits places w 0 covered fits
""")
    chk = subprocess.run(["antt", "check", "src"], capture_output=True, text=True, cwd=os.path.join(work, "antt"))
    tail = [l for l in chk.stdout.splitlines() if "library checked" in l or "T.antt:" in l and "warning" not in l]
    print("antt check of the demo's side conditions: exit", chk.returncode, "|", " | ".join(t[:260] for t in tail))
    if chk.returncode != 0:
        raise SystemExit(chk.stdout[-4000:])
    parts = parse_lists(nf(work, "code"))
    assert len(parts) == 2
    code = parts[0] + parts[1]
    lens = [len(parts[0]), len(parts[1])]
    status = int(nf(work, "status").strip().split()[-1])
    assert len(code) == sum(lens) and 0 not in code and 0 <= status < 256
    words = PRE + code + POST
    text = b"".join(struct.pack("<I", x) for x in words)
    off = 64 + 2 * 56
    eh = b"\x7fELF" + bytes([2, 1, 1, 0]) + bytes(8) + struct.pack("<HHIQQQIHHHHHH", 2, 183, 1, IMAGE + off, 64, 0, 0, 64, 56, 2, 0, 0, 0)
    ph = struct.pack("<IIQQQQQQ", 1, 5, 0, IMAGE, IMAGE, off + len(text), off + len(text), 0x10000)
    ph += struct.pack("<IIQQQQQQ", 1, 6, 0x10000, DATA, DATA, AREA, AREA, 0x10000)
    body = eh + ph + text
    blob = body + bytes(0x10000 - len(body)) + bytes(AREA)
    open(os.path.join(work, "elf/demo"), "wb").write(blob)
    open(os.path.join(work, "elf/manifest.tsv"), "w").write(f"demo\t{status}\n")
    a = off; rows = []
    def row(n, what, kind):
        nonlocal a
        rows.append(f"{a:#07x}..{a + n - 1:#07x}  {n:6d}  {kind:9s} {what}"); a += n
    rows.append(f"{0:#07x}..{off - 1:#07x}  {off:6d}  {'unproved':9s} ELF header (64) and two program headers (112), written by hand")
    row(4 * len(PRE), "set X27 = image, X28 = thread pointer, X29 = frame pointer (5 words, by hand)", "unproved")
    row(4 * lens[0], f"command_code places c: {lens[0]} words from src/Up/Code.antt by `antt nf`; theorem command_runs", "PROVED")
    row(4 * lens[1], f"word_code places w 0: {lens[1]} words; theorem word_runs (X1 = upstream's value of w)", "PROVED")
    row(4 * len(POST), "mov x0, x1; movz x8, #94; svc #0 (exit_group), by hand", "unproved")
    row(0x10000 - a, "padding (zeros), never executed", "padding")
    row(AREA, "data area (zeros): the frame and its memory", "data")
    proved = 4 * (lens[0] + lens[1])
    t = [f"file: elf/demo, {len(blob)} bytes; executed text: {4 * len(words)} bytes, of which {proved} ({100 * proved // (4 * len(words))}%) "
         f"come from the proved compiler and {4 * (len(PRE) + len(POST))} are the hand-written wrapper",
         f"c = {C}", f"w = {W}", f"status that upstream's meaning gives (antt nf of `value frame (after frame c init) w`): {status}",
         "offset in file      bytes  kind      what"] + rows
    open(os.path.join(work, "demo-table.txt"), "w").write("\n".join(t) + "\n")
    print("\n".join(t))

if __name__ == "__main__":
    main()
