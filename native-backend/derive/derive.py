#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""Makes this backend's copies of the upstream modules that it cannot mount as they stand.

derive.py UPSTREAM_BACKEND_SRC UPSTREAM_BOOTSTRAP OUT_SRC OUT_SCRIPTS

Each copy is upstream's text with the replacements listed here and a notice of the change under
upstream's own notice. A replacement must match exactly as many times as it says, so a change
upstream stops this script and nothing is written from a file that it no longer fits.
"""
import sys, os

src, boot, out, scripts = sys.argv[1:5]
COMMIT = "3237c1496bb7566637d2bacf51c67d8c984d4e56"

def notice(path, what, comment):
    return (f"{comment}\n{comment} Modified by Elyan Labs, 2026-12-18: derived by derive/derive.py from\n"
            f"{comment} rattle/bootstrap/{path} of Rattle (commit {COMMIT}).\n"
            + "".join(f"{comment} {line}\n" for line in what))

def derive(path, target, what, edits, comment="--", base=None):
    text = open(os.path.join(base or src, path), encoding="utf-8").read()
    for old, new, count in edits:
        found = text.count(old)
        if found != count:
            sys.exit(f"{path}: {old!r} occurs {found} times, not {count}")
        text = text.replace(old, new)
    head = "SPDX-License-Identifier: Apache-2.0\n"
    at = text.index(head) + len(head)
    shown = ("backend/src/" + path) if base is None else path
    text = text[:at] + notice(shown, what, comment) + text[at:]
    os.makedirs(os.path.dirname(os.path.join(target, "x")), exist_ok=True)
    full = os.path.join(target, path if base is None else os.path.basename(path))
    os.makedirs(os.path.dirname(full), exist_ok=True)
    open(full, "w", encoding="utf-8").write(text)

derive("Control.antt", out,
    ["Changes: the instructions come from RattleNative (Risc, Calls, Machine, Atomics, Floats) and not",
     "from upstream's x86-64 modules. Nothing else."],
    [("from RattleMini.Code use\n    Code, given, invalid, is_valid, jump, jump_back, jump_size, nothing, size_of, ◌++◌\n",
      "from RattleMini.Code use Code, given, invalid, is_valid, nothing, size_of, ◌++◌\n", 1),
     ("from RattleMini.Commands use command_code, jump_over\n",
      "from RattleNative.Machine use jump, jump_back, jump_size\nfrom RattleNative.Risc use command_code, jump_if_zero, jump_over\n", 1),
     ("from RattleMini.Statements.Atomics use exchange_code, fence_code, fetch_code, load_code, update_code\n",
      "from RattleNative.Atomics use exchange_code, fence_code, fetch_code, load_code, update_code\n", 1),
     ("from RattleMini.Statements.Calls use", "from RattleNative.Calls use", 1),
     ("from RattleMini.Statements.Floats use float_code\n", "from RattleNative.Floats use float_code\n", 1),
     ("from RattleMini.X64 use jump_if_zero\n", "", 1)])

derive("Program.antt", out,
    ["Changes: imports from RattleNative; the runtime is made from the places and the sizes of the",
     "sections (for the list of pointers and the thread locals), and not from upstream's x86-64",
     "listings."],
    [("from RattleMini.Control use", "from RattleNative.Control use", 1),
     ("from RattleMini.Data use", "from RattleNative.Data use", 1),
     ("use RattleMini.Linker\n", "use RattleNative.Linker\n", 1),
     ("from RattleMini.Linker.Directory use Hints, places\n",
      "from Rattle.link.types use ThreadLocals\nfrom RattleNative.Linker.Directory use Hints, Sizes, places, start_of\n", 1),
     ("from RattleMini.Runtime use", "from RattleNative.Runtime use", 1),
     ("    abbrev pub runtime : Option (List Definition)\n    runtime =\n",
      "    abbrev pub runtime : (sizes : Sizes) → Option (List Definition)\n    runtime sizes =\n", 1),
     ("λ offset. runtime_definitions (λ _. true) (Symbol.Function offset) usual_config.stack_size",
      "λ offset. runtime_definitions known sizes.pointers (start_of sizes ThreadLocals) sizes.locals offset usual_config.stack_size", 1),
     ("    abbrev pub runtime_or_nothing : Unit {0} → List Definition\n    runtime_or_nothing _ = elim runtime [",
      "    abbrev pub runtime_or_nothing : (sizes : Sizes) → Unit {0} → List Definition\n    runtime_or_nothing sizes _ = elim (runtime sizes) [", 1),
     ("    unfoldable pub is_complete : Bool\n    is_complete =\n",
      "    unfoldable pub is_complete : (sizes : Sizes) → Bool\n    is_complete sizes =\n", 1),
     ("(is_some runtime &&", "(is_some (runtime sizes) &&", 1),
     ("(runtime_or_nothing (places hints))", "(runtime_or_nothing (places hints) hints.sizes)", 1),
     ("elim (is_complete (places hints)) [", "elim (is_complete (places hints) hints.sizes) [", 1)])

derive("Linker.antt", out,
    ["Changes: imports from RattleNative; the room past the image counts 64 KiB pages."],
    [("from RattleMini.Linker.Directory use", "from RattleNative.Linker.Directory use", 1),
     ("from RattleMini.Linker.Header use", "from RattleNative.Linker.Header use", 1),
     ("from RattleMini.Linker.Quick use", "from RattleNative.Linker.Quick use", 1),
     ("from RattleMini.Linker.Slots use", "from RattleNative.Linker.Slots use", 1),
     ("+ 8 * 4096)", "+ 8 * 65536)", 1)])

derive("Linker/Directory.antt", out,
    ["Changes: every 4096, the page that sections are aligned to, is 65536."],
    [("4096", "65536", 7)])

derive("Linker/Header.antt", out,
    ["Changes: imports from RattleNative; the machine and the flags come from",
     "RattleNative.Machine; the three loaded segments are aligned to 65536 and the headers fill",
     "65536 bytes; numbers are in the target's byte order (Order)."],
    [("from RattleMini.Linker.Directory use", "from RattleNative.Linker.Directory use", 1),
     ("from RattleLemmas.Widths use w16, w32, w64\n",
      "from RattleLemmas.Widths use w16, w32, w64\nfrom RattleNative.Machine use elf_flags, elf_machine\n", 1),
     ("[ 3, 62 ]  -- position-independent, for x86-64", "[ 3, elf_machine ]  -- position-independent", 1),
     ("      ++ to_le_bytes w32 0\n", "      ++ to_le_bytes w32 elf_flags\n", 1),
     ("(text - 0) (text - 0) 4096,", "(text - 0) (text - 0) 65536,", 1),
     ("(variables - text) (variables - text) 4096,", "(variables - text) (variables - text) 65536,", 1),
     ("(zeros - variables) (end - variables) 4096,", "(zeros - variables) (end - variables) 65536,", 1),
     ("replicate (4096 - 1280 - 26) 0", "replicate (65536 - 1280 - 26) 0", 1),
     ("from RattleLemmas.Digits use to_le_bytes\n", "from RattleNative.Order use elf_order, to_bytes\n", 1),
     ("to_le_bytes", "to_bytes", 11),
     ("69, 76, 70, 2, 1, 1,", "69, 76, 70, 2, elf_order, 1,", 1)])

derive("Linker/Slots.antt", out,
    ["Changes: imports from RattleNative; numbers are in the target's byte order (Order)."],
    [("from RattleMini.Linker.Directory use", "from RattleNative.Linker.Directory use", 1),
     ("from RattleLemmas.Digits use to_le_bytes\n", "from RattleNative.Order use to_bytes\n", 1),
     ("to_le_bytes", "to_bytes", 1)])

derive("Data.antt", out,
    ["Changes: whole numbers are in the target's byte order (Order). Nothing else."],
    [("from RattleMini.Layouts use", "from RattleNative.Order use ordered\nfrom RattleMini.Layouts use", 1),
     ("abbrev pub digits : (count n : ℕ) → List ℕ\n"
      "digits zero _ = []\ndigits (suc count) n = (n % 256) ∷ digits count (n / 256)\n",
      "abbrev pub lowest_first : (count n : ℕ) → List ℕ\n"
      "lowest_first zero _ = []\nlowest_first (suc count) n = (n % 256) ∷ lowest_first count (n / 256)\n\n"
      "abbrev pub digits : (count n : ℕ) → List ℕ\ndigits count n = ordered (lowest_first count n)\n", 1)])

derive("Linker/Quick.antt", out,
    ["Changes: imports from RattleNative. Nothing else."],
    [("from RattleMini.Linker.Directory use", "from RattleNative.Linker.Directory use", 1),
     ("from RattleMini.Linker.Slots use", "from RattleNative.Linker.Slots use", 1)])

derive("Survey.antt", out,
    ["Changes: imports from RattleNative; the runtime is surveyed with this backend's arguments."],
    [("from RattleMini.Control use", "from RattleNative.Control use", 1),
     ("from RattleMini.Data use", "from RattleNative.Data use", 1),
     ("from RattleMini.Linker.Directory use", "from RattleNative.Linker.Directory use", 1),
     ("from RattleMini.Linker.Slots use", "from RattleNative.Linker.Slots use", 1),
     ("from RattleMini.Program use", "from RattleNative.Program use", 1),
     ("from RattleMini.Runtime use", "from RattleNative.Runtime use", 1),
     ("from RattleMini.Statements.Calls use stub", "from RattleNative.Calls use stub", 1),
     ("elim (runtime_definitions (λ _. true) (Symbol.Function 0) usual_config.stack_size) [",
      "elim (runtime_definitions anywhere 0 0 0 0 usual_config.stack_size) [", 1)])

imports = open(os.path.join(boot, "imports"), encoding="utf-8").read()
for old, new in [("from RattleMini.Linker use", "from RattleNative.Linker use"),
                 ("from RattleMini.Linker.Directory use", "from RattleNative.Linker.Directory use"),
                 ("from RattleMini.Program use", "from RattleNative.Program use"),
                 ("from RattleMini.Survey use", "from RattleNative.Survey use")]:
    if imports.count(old) != 1:
        sys.exit(f"imports: {old!r} does not occur once")
    imports = imports.replace(old, new)
os.makedirs(scripts, exist_ok=True)
open(os.path.join(scripts, "imports"), "w", encoding="utf-8").write(
    f"-- Derived by Elyan Labs, 2026-12-18, by derive/derive.py from rattle/bootstrap/imports of Rattle\n"
    f"-- (commit {COMMIT}; upstream's file has no notice of its own, and the repository is\n"
    f"-- Apache-2.0). Changes: the linker, the program and the survey come from RattleNative.\n" + imports)

text = open(os.path.join(boot, "assemble.sh"), encoding="utf-8").read()
first = text.index("# The theorem's other premise.")
last = text.index("# The executable. The backend's theorem is about these pieces")
text = text[:first] + "# The executable. No theorem is about these pieces.\n" + text[text.index("\n", last) + 1:]
for old, new, count in [
        ('source "$here/modules.sh"', 'source "$UPSTREAM_BOOTSTRAP/modules.sh"', 1),
        ("return (int(size / 4096) + 1) * 4096", "return (int(size / 65536) + 1) * 65536", 1),
        ("rodata = 4096 + pages(pointers)", "rodata = 65536 + pages(pointers)", 1),
        ('pages(size["zeros"]) + 4096', 'pages(size["zeros"]) + 65536', 1)]:
    if text.count(old) != count:
        sys.exit(f"assemble.sh: {old!r} occurs {text.count(old)} times, not {count}")
    text = text.replace(old, new)
head = "SPDX-License-Identifier: Apache-2.0\n"
at = text.index(head) + len(head)
text = text[:at] + notice("assemble.sh", [
    "Changes: modules.sh is upstream's own, found through UPSTREAM_BOOTSTRAP; pages are 65536",
    "bytes; the two checks of upstream's theorem (Target.antt and Compiled.antt) are removed,",
    "because that theorem is about x86-64 and nothing is proved about this output."], "#") + text[at:]
open(os.path.join(scripts, "assemble-native.sh"), "w", encoding="utf-8").write(text)
os.chmod(os.path.join(scripts, "assemble-native.sh"), 0o755)
