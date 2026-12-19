# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# usage: prune_uses.py REPORT.json FILE...
# Takes off the `use` lines of the given files the names that `antt report` lists under `unused_use`.
# Run `antt fmt` on the files afterwards, and check them again.
import json, re, sys
report = json.load(open(sys.argv[1]))
unused = {m["unused_use"][0]["file"]: m["unused_use"] for m in report["modules"] if m.get("unused_use")}
for path in sys.argv[2:]:
    import os
    full = os.path.abspath(path)
    if full not in unused:
        continue
    data = open(full, "rb").read()
    for u in sorted(unused[full], key=lambda u: -u["bytes"][0]):
        a, b = u["bytes"]
        data = data[:a] + b"\x00" + data[b:]
    text = data.decode()
    out, lines, i = [], text.split("\n"), 0
    while i < len(lines):
        line = lines[i]
        if re.match(r"from \S+ use\b", line):
            stmt = [line]
            while i + 1 < len(lines) and lines[i + 1].startswith("    "):
                i += 1
                stmt.append(lines[i])
            if any("\x00" in l for l in stmt):
                head, rest = " ".join(stmt).split(" use", 1)
                names = [n.strip() for n in rest.split(",")]
                names = [n for n in names if n and n != "\x00"]
                if names:
                    out.append(head + " use " + ", ".join(names))
            else:
                out.extend(stmt)
        elif re.match(r"use \S+", line) and "\x00" in line:
            pass    # `use Module as Name` with an unused name: the whole line goes
        else:
            out.append(line)
        i += 1
    text = "\n".join(out)
    assert "\x00" not in text, full
    open(full, "w").write(text)
    print("pruned", path, len(unused[full]))
