#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# Portions follow Rattle (commit 3237c149), Copyright 2026 Anthropic PBC, Apache-2.0.
# SPDX-License-Identifier: GPL-3.0-or-later AND Apache-2.0
#
"""usage: neutral_patch.py SCRATCH_RATTLE_DIR
Edits a scratch copy of upstream (never the checkout or the unmodified copy): the one field of `Follows` that
only an x86 chip can supply, `executes`, moves to a record of its own, `Executes`; the x86 run lemmas of
assembler/specs/Lemmas/Running.antt take it as an argument. Each replacement must match exactly once."""
import os, sys
root = sys.argv[1]
def edit(rel, pairs):
    p = os.path.join(root, rel); s = open(p).read()
    for old, new in pairs:
        assert s.count(old) == 1, (rel, old[:60], s.count(old))
        s = s.replace(old, new)
    open(p, "w").write(s)
edit("build/mounts/assembler/src/specs/Follows.antt", [(
"""    pub has_unknown_flags : (registers : chip.Registers) → chip.HasFlags registers unknown_flags
    pub executes :""",
"""    pub has_unknown_flags : (registers : chip.Registers) → chip.HasFlags registers unknown_flags

  -- The chip runs each x86 instruction as `Core` does: the one claim that only an x86 chip can make.
  pub record Executes : Type 0 where
    pub executes :""")])
edit("build/mounts/assembler/src/specs/Lemmas/Running.antt", [
("from Rattle.assembler.specs.Follows use AllPass, Allows, core_of", "from Rattle.assembler.specs.Follows use AllPass, Allows, Executes, core_of"),
("""mod _ {at : Placement} {runner : Runner at.image} {goal : Goal runner} {w : World runner}
    {from to : ℕ} {s : Core} where
  pub run_counted""",
"""mod _ {at : Placement} {runner : Runner at.image} (x86 : Executes runner.chip) {goal : Goal runner}
    {w : World runner} {from to : ℕ} {s : Core} where
  pub run_counted"""),
("runner.follows.executes runner.setting.image", "x86.executes runner.setting.image"),
("""mod _ {at : Placement} {runner : Runner at.image} {goal : Goal runner} {w : World runner}
    {target : ℕ} where
  run_load_far""",
"""mod _ {at : Placement} {runner : Runner at.image} (x86 : Executes runner.chip) {goal : Goal runner}
    {w : World runner} {target : ℕ} where
  run_load_far"""),
("""  run_load_far {s} far rest = run far.code.first tt tt refl (
      run far.code.rest.first tt tt refl (
        run far.code.rest.rest.first tt tt refl
          (run far.code.rest.rest.rest tt tt refl (same_core (loads_target far s) rest))))""",
"""  run_load_far {s} far rest = run x86 far.code.first tt tt refl (
      run x86 far.code.rest.first tt tt refl (
        run x86 far.code.rest.rest.first tt tt refl
          (run x86 far.code.rest.rest.rest tt tt refl (same_core (loads_target far s) rest))))"""),
("run_load_far far.first (run_counted far.rest is_low tt λ _ _. rest)", "run_load_far far.first (run_counted x86 far.rest is_low tt λ _ _. rest)"),
("""        run code tt tt refl (subst⁻¹ (λ word. From goal w to (set_register r word s)) lands rest)""",
 """        run x86 code tt tt refl (subst⁻¹ (λ word. From goal w to (set_register r word s)) lands rest)"""),
("""        run_jump far.leaves (starts_low load) (
          forget_instruction
            (run_load_far load (run_jump far.comes_back.rest far.is_low (forget_instruction rest))))""",
 """        run_jump x86 far.leaves (starts_low load) (
          forget_instruction
            (run_load_far load (run_jump x86 far.comes_back.rest far.is_low (forget_instruction rest))))"""),
("        run_jump near is_low (same_core (set_register-own Rax s) (rest _))", "        run_jump x86 near is_low (same_core (set_register-own Rax s) (rest _))"),
("        run_jump far.leaves (starts_low far.goes_on.first)\n          (forget_instruction (run_jump_far", "        run_jump x86 far.leaves (starts_low far.goes_on.first)\n          (forget_instruction (run_jump_far"),
("        run_branch near is_low known", "        run_branch x86 near is_low known"),
("        run_branch far.leaves (starts_low far.goes_on.first) known", "        run_branch x86 far.leaves (starts_low far.goes_on.first) known"),
("        run_counted code (subst⁻¹ IsUserAddress lands is_low, has_room) is_allowed", "        run_counted x86 code (subst⁻¹ IsUserAddress lands is_low, has_room) is_allowed"),
("        run_counted code (subst⁻¹ IsUserAddress lands (starts_low far.goes_on.first), has_room)", "        run_counted x86 code (subst⁻¹ IsUserAddress lands (starts_low far.goes_on.first), has_room)"),
])
print("patched: Follows.antt (record Executes), Lemmas/Running.antt (run lemmas take it)")
