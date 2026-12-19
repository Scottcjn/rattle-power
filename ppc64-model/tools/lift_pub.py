#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""usage: lift_pub.py RATTLE_DIR PLAN.json SCOPE_REGEX
Writes `pub` before every declaration that the plan names, in the files of the plan whose
path matches the regex, and before the fields of a record that it makes public. A plan is
what prune_analysis.py --plan prints: the declarations that leave the blocks that take `x86`.
Prints how many words it wrote."""
import json, os, re, sys

MODS = r'((?:(?:abbrev|unfoldable|opaque|instance|private)\s+)*)'

def main(root, plan, scope):
    wrote = 0
    for rel, by_block in sorted(json.load(open(plan)).items()):
        if not re.search(scope, rel):
            continue
        names = {n for ns in by_block.values() for n in ns if not n.startswith("mod:") and n != "mutual"}
        path = os.path.join(root, rel)
        lines = open(path).read().split("\n")
        q = 0
        while q < len(lines):
            m = re.match(r'^(\s+)' + MODS + r'((?:record|data)\s+)?([^\s:(){}=.,]+)(?=[\s:])(.*)$', lines[q])
            if m and m.group(4) in names and "pub " not in lines[q][:m.start(4)] \
                    and (re.match(r'^[^=]*:', m.group(5)) or m.group(3) or m.group(5).strip() == ""
                         and q + 1 < len(lines) and re.match(r'^\s+[^=]*(:|→)', lines[q + 1])) \
                    and not re.match(r'^\s*=', m.group(5)):
                ind = m.group(1)
                lines[q] = ind + m.group(2) + "pub " + (m.group(3) or "") + m.group(4) + m.group(5)
                wrote += 1
                if m.group(3) and m.group(3).startswith("record"):
                    k = q + 1
                    while k < len(lines) and not lines[k].rstrip().endswith("where") and "where" not in lines[q]:
                        k += 1
                    k = k + 1 if "where" not in lines[q] else q + 1
                    while k < len(lines) and (not lines[k].strip() or lines[k].startswith(ind + " ")):
                        f = re.match(r'^' + ind + r'  ([^\s:(){}=.,-][^\s:(){}=.,]*) :', lines[k])
                        if f and f.group(1) != "pub":
                            lines[k] = ind + "  pub " + lines[k][len(ind) + 2:]
                            wrote += 1
                        k += 1
            q += 1
        open(path, "w").write("\n".join(lines))
    print("pub written: %d" % wrote)

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3])
