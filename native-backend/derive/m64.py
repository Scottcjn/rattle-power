#!/usr/bin/python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# m64.py OUT: after derive.py, makes OUT (a project's src) the macOS project: the linker gets one
# more piece, the trailer, after the variables. Each replacement has to occur exactly once.
import sys
path = sys.argv[1] + "/Linker.antt"
text = open(path, encoding="utf-8").read()
for old, new in [
        ("from RattleNative.Linker.Header use header_page", "from RattleNative.Linker.Header use header_page, trailer_bytes"),
        ("  header : Job\n", "  header : Job\n  trailer : Job  -- macOS: what dyld reads, at the file's end\n"),
        ("∷ (jobs_in Bss ++ jobs_in ThreadLocals)", "∷ (trailer ∷ (jobs_in Bss ++ jobs_in ThreadLocals))"),
        ("    bytes_for (pointers batch) =\n", "    bytes_for trailer = some (trailer_bytes hints.sizes)\n    bytes_for (pointers batch) =\n"),
        ("-- Changes: ", "-- Changes (for macOS also the job `trailer`, by derive/m64.py): ")]:
    if text.count(old) != 1:
        sys.exit(f"Linker.antt: {old!r} occurs {text.count(old)} times, not 1")
    text = text.replace(old, new)
open(path, "w", encoding="utf-8").write(text)
