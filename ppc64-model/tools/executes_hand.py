# Copyright 2026 Elyan Labs
# Portions follow Rattle (commit 3237c149), Copyright 2026 Anthropic PBC, Apache-2.0.
# SPDX-License-Identifier: GPL-3.0-or-later AND Apache-2.0
#
# The table for thread_executes.py: (phase, file under the scratch rattle directory, the one
# exact string to replace, its replacement).
A = "compiler/backend/x86/assembler/theory/lemmas/Chip.antt"
R = "compiler/backend/runtime/theory/"
B = "bootstrap/proof/src/"
F = "from Rattle.assembler.specs.Follows use "

EDITS = [
    # ---- the assembler theory: the x86 chip's evidence, apart from `Follows`
    ("pre", A, F + "Allows, Follows, HasCode, Shows, Suits", F + "Allows, Executes, Follows, HasCode, Shows, Suits"),
    ("pre", A, "    executes = runs extended;\n  }\n",
     "  }\n\n  pub x86_executes : HasExtensions host → Executes (x86_chip host)\n"
     "  x86_executes extended = record { executes = runs extended }\n"),
    # ---- the runtime theory: its records of what a built program has carry the evidence
    ("pre", R + "specs/Built.antt", F + "AllPass, Chip, Follows, HasCode", F + "AllPass, Chip, Executes, Follows, HasCode"),
    ("pre", R + "specs/Built.antt", "    pub follows : Follows chip\n    pub is_linux : IsLinux chip (abi_for chip interface)",
     "    pub follows : Follows chip\n    pub executes : Executes chip\n    pub is_linux : IsLinux chip (abi_for chip interface)"),
    ("pre", R + "lemmas/Prepare.antt", F + "AllPass, Chip, Follows, HasCode, core_of", F + "AllPass, Chip, Executes, Follows, HasCode, core_of"),
    ("pre", R + "lemmas/Prepare.antt", "    pub follows : Follows chip\n    pub is_linux : IsLinux chip abi host.kernel",
     "    pub follows : Follows chip\n    pub executes : Executes chip\n    pub is_linux : IsLinux chip abi host.kernel"),
    ("pre", R + "lemmas/Prepare.antt", "before_run can.follows host.image", "before_run can.follows can.executes host.image"),
    ("pre", R + "lemmas/Bridge.antt", F + "AllPass, Allows, Chip, Follows, Shows, core_of", F + "AllPass, Allows, Chip, Executes, Follows, Shows, core_of"),
    ("pre", R + "lemmas/Bridge.antt", "  mod _ (image : Image) (has_bytes : (address n : ℕ) → image.bytes address ≡ some n → n < 256)\n      (readable writable may_read",
     "  mod _ (x86 : Executes chip) (image : Image)\n      (has_bytes : (address n : ℕ) → image.bytes address ≡ some n → n < 256)\n      (readable writable may_read"),
    ("pre", R + "lemmas/Bridge.antt", "follows.executes image at (plain may_read may_write)", "x86.executes image at (plain may_read may_write)"),
    ("pre", R + "lemmas/Asking.antt", "before_run built.follows image", "before_run built.follows built.executes image"),
    ("pre", R + "lemmas/Asking.antt", "built.follows.executes", "built.executes.executes"),
    ("pre*", R + "lemmas/Locking.antt", "built.follows.executes", "built.executes.executes"),
    ("pre", R + "lemmas/Startup.antt", "mod _ {linked : Linked} {chip : Chip} (follows : Follows chip) (linking : Linking)",
     "mod _ {linked : Linked} {chip : Chip} (follows : Follows chip) (x86 : Executes chip)\n    (linking : Linking)"),
    ("pre", R + "lemmas/Startup.antt", "before_run follows host.image", "before_run follows x86 host.image"),
    ("pre", R + "lemmas/Startup.antt", F + "AllPass, Chip, Follows, HasCode", F + "AllPass, Chip, Executes, Follows, HasCode"),
    # the runtime's main theorem: the evidence comes from the x86 chip of the assembler theory
    ("pre", R + "lemmas/Theorem/Core.antt", F + "Follows, core_of", F + "Executes, Follows, core_of"),
    ("pre", R + "lemmas/Theorem/Core.antt", "use x86_chip, x86_follows", "use x86_chip, x86_executes, x86_follows"),
    ("pre", R + "lemmas/Theorem/Core.antt", "    (follows : Follows (x86_chip host)) (runtime : IsServed given mapped.objects) (size : ℕ)",
     "    (follows : Follows (x86_chip host)) (executes : Executes (x86_chip host))\n    (runtime : IsServed given mapped.objects) (size : ℕ)"),
    ("pre", R + "lemmas/Theorem/Core.antt", "          follows = follows;\n          is_linux = model_is_linux host (abi_at",
     "          follows = follows;\n          executes = executes;\n          is_linux = model_is_linux host (abi_at"),
    ("pre", R + "lemmas/Theorem/Core.antt", "        follows = follows;\n        is_linux = model_is_linux host first_abi",
     "        follows = follows;\n        executes = executes;\n        is_linux = model_is_linux host first_abi"),
    ("pre", R + "lemmas/Theorem/Core.antt", "before_run follows loading.image", "before_run follows executes loading.image"),
    ("pre", R + "lemmas/Theorem/Core.antt", "compiled.can_start space is_space region follows built.has_code", "compiled.can_start space is_space region follows executes built.has_code"),
    ("pre", R + "lemmas/Theorem/Core.antt", "        → Follows (x86_chip (chip_of is_host))\n", "        → Follows (x86_chip (chip_of is_host))\n        → Executes (x86_chip (chip_of is_host))\n"),
    ("pre", R + "lemmas/Theorem/Core.antt", "          enables_avx = is_host.enables_avx;\n        }) in\n",
     "          enables_avx = is_host.enables_avx;\n        }) in\n"
     "        let executes = x86_executes (chip_of is_host) (record {\n"
     "          has_features = λ core. grind_qf only (is_host.has_features core);\n"
     "          enables_avx = is_host.enables_avx;\n        }) in\n"),
    ("pre", R + "lemmas/Theorem/Core.antt", "compiled_is_linked given follows runtime size", "compiled_is_linked given follows executes runtime size"),
    ("pre", R + "lemmas/Theorem/Core.antt", "(is_backed host launch size is_host follows mapped", "(is_backed host launch size is_host follows executes mapped"),
    # what a backend must give the runtime: started items, now also from the evidence
    ("pre", R + "lemmas/Theorem/Backend.antt", F + "Follows, HasCode", F + "Executes, Follows, HasCode"),
    ("pre", R + "lemmas/Theorem/Backend.antt", "        (follows : Follows (x86_chip host))\n", "        (follows : Follows (x86_chip host)) (executes : Executes (x86_chip host))\n"),
    ("pre", R + "lemmas/Theorem.antt", "λ space is_space region follows has_code abi _ can", "λ space is_space region follows executes has_code abi _ can"),
    ("pre", R + "lemmas/Theorem.antt", "starts_items follows linking", "starts_items follows executes linking"),
    ("pre", R + "lemmas/Theorem.antt", "        → Follows (x86_chip (chip_of is_host))\n", "        → Follows (x86_chip (chip_of is_host))\n        → Executes (x86_chip (chip_of is_host))\n"),
    ("pre", R + "lemmas/Theorem.antt", "λ host launch size is_host follows mapped same has_instances _.", "λ host launch size is_host follows executes mapped same has_instances _."),
    ("pre", R + "lemmas/Theorem.antt", "is_compiled host launch size is_host follows mapped", "is_compiled host launch size is_host follows executes mapped"),
    ("pre", R + "lemmas/Theorem.antt", F + "Follows\n", F + "Executes, Follows\n"),
    # ---- the bootstrap proof
    # its top theorem takes the evidence from the runtime's theorem and gives it to its hosts
    ("pre", B + "Theorem/Backed.antt", F + "Follows\n", F + "Executes, Follows\n"),
    ("pre", B + "Theorem/Backed.antt", "(chip : Processor.Host) (follows : Follows (x86_chip chip)) (mapped : Mapped)",
     "(chip : Processor.Host) (follows : Follows (x86_chip chip))\n        (x86 : Executes (x86_chip chip)) (mapped : Mapped)"),
    ("pre", B + "Theorem/Backed.antt", "can_start = λ _ _ _ _ _. starts_no_items", "can_start = λ _ _ _ _ _ _. starts_no_items"),
    ("pre", B + "Theorem/Backed.antt", "λ _ _ size is_host follows mapped same_objects same_instances offsets.",
     "λ _ _ size is_host follows executes mapped same_objects same_instances offsets."),
    ("pre", B + "Theorem/Backed.antt", "(chip_of is_host) follows mapped", "(chip_of is_host) follows executes mapped"),
    # a lemma outside any block
    ("pre", B + "Control/Running.antt", "    {linked : Linked} {runner : Runner linked} {goal : Goal runner} {w : World runner} {s : Core}\n    (distance from to : ℕ)",
     "    {linked : Linked} {runner : Runner linked} (x86 : Executes runner.chip) {goal : Goal runner}\n    {w : World runner} {s : Core} (distance from to : ℕ)"),
    ("pre", B + "Control/Running.antt", "jump_over_runs zero _ _ _ lands _ rest =", "jump_over_runs x86 zero _ _ _ lands _ rest ="),
    ("pre", B + "Control/Running.antt", "jump_over_runs (suc less) _ to code lands is_low rest =\n    step_jump (suc less)",
     "jump_over_runs x86 (suc less) _ to code lands is_low rest =\n    step_jump x86 (suc less)"),
    ("pre", B + "Control/Running.antt", "from Prim.Native.Nat use suc, zero, ℕ, ◌+◌, ◌-◌, ◌<◌, ◌^◌, ◌≤◌\n",
     "from Prim.Native.Nat use suc, zero, ℕ, ◌+◌, ◌-◌, ◌<◌, ◌^◌, ◌≤◌\nfrom Rattle.assembler.specs.Follows use Executes\n"),
]

# With the record called `Executes`, this file has another `Executes` (of
# RattleFunction.Simulation) in scope, so the record is named through the module there.
CLASH = [
    ("pre", B + "Control/Atomics/Synchronizing.antt", F + "Allows, Suits", F + "Allows, Suits\nuse Rattle.assembler.specs.Follows as Chips"),
    ("pre", B + "Control/Atomics/Synchronizing.antt",
     "mod _ {linked : Linked} {this : Activation linked} {goal : Goal (runner_of this.host)} (h : Heap)\n    {from : ℕ}",
     "mod _ {linked : Linked} {this : Activation linked} (x86 : Chips.Executes this.host.chip)\n    {goal : Goal (runner_of this.host)} (h : Heap) {from : ℕ}"),
    ("pre", B + "Control/Atomics/Synchronizing.antt", "this.host.follows.executes", "x86.executes"),
]


def edits(name):
    """the table for a record called `name`"""
    import re
    if name == "Executes":
        return EDITS + CLASH
    return [(when, rel, old, re.sub(r"\bExecutes\b", name, new)) for (when, rel, old, new) in EDITS]

