#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
"""Compares the backend's tables of system calls with Linux's headers and with what upstream's libraries call.

calls.py UPSTREAM P64_HEADER A64_TABLE MIPS64_HEADER

UPSTREAM       a checkout of Rattle (the folder with `library` and `logic`)
P64_HEADER     asm/unistd_64.h for powerpc64le (Debian's package linux-libc-dev-ppc64el-cross)
A64_TABLE      scripts/syscall.tbl of Linux 6.11 or later, which arm64's header is made from
MIPS64_HEADER  a file of n64's __NR_ numbers: unistd_n64.h, or mips64/general.rs of the crate linux-raw-sys

It stops with status 1 if a number in src/Numbers.antt isn't the header's. Then it lists the calls
that upstream's table lets a program make and that a Linux target here, or the macOS one, has no routine for; first
those that `std` makes itself.
"""
import os, re, sys

here = os.path.dirname(os.path.realpath(__file__))
read = lambda path: open(path, encoding="utf-8").read()
upstream, p64, a64, mips = sys.argv[1:]
numbers = {
    "p64": {n: int(v) for n, v in re.findall(r"#define __NR_(\w+)\s+(\d+)", read(p64))},
    "a64": {f[2]: int(f[0]) for f in (line.split() for line in read(a64).splitlines())
            if len(f) > 2 and f[0].isdigit() and f[1] in ("common", "64", "renameat", "rlimit", "memfd_secret")},
    "mips64": {n: 5000 + int(v) % 5000 for n, v in re.findall(r"__NR_(\w+)(?:: u32 = |\s+\(?(?:__NR_Linux \+ )?)(\d+)", read(mips))},
}
# The generic table has names for what 64-bit programs know by other ones.
for new, old in (("fstatat64", "newfstatat"), ("fadvise64_64", "fadvise64")):
    if new in numbers["a64"]: numbers["a64"].setdefault(old, numbers["a64"][new])

ours = read(f"{here}/../../src/Numbers.antt")
rows = {n: dict(zip(("p64", "a64", "mips64"), map(int, v)))
        for n, *v in re.findall(r'row "(\w+)" (\d+) (\d+) (\d+)', ours)}
olds = dict(re.findall(r'was "(\w+)" "(\w+)"', ours))
wrong = [(n, t, v, numbers[t].get(n)) for n, row in rows.items() for t, v in row.items() if numbers[t].get(n) != v]
for it in wrong: print("WRONG", *it)
print(f"{len(rows)} rows, each with 3 numbers: {'all as in the headers' if not wrong else f'{len(wrong)} wrong'}")

macos = read(f"{here}/../../targets/m64/Numbers.antt")
on_macos = set(re.findall(r'(?:row|changed) "(\w+)" "', macos))
on_macos |= set(re.findall(r'"(\w+)"', re.search(r"^specials = \[(.*?)\]", macos, re.S | re.M)[1]))
on_macos |= {old for old, new in olds.items() if new in on_macos}

calls = read(f"{upstream}/logic/linux/calls/src/Calls.antt")
allowed = dict(re.findall(r'\("(\w+)", Sysno\.(\w+), ', re.search(r"^vetted = \[(.*?)^\]", calls, re.S | re.M)[1]))

used = set()
for folder, _, files in os.walk(f"{upstream}/library", followlinks=True):
    for file in files:
        if file.endswith(".rt") and not (folder.endswith("std/src/os") and file == "linux.rt"):
            # `core` has intrinsics of its own that share a name with a call: `select`, for one.
            modules = "linux|raw|intrinsics" if "/library/std/" in folder else "linux"
            used |= {n for n in re.findall(rf"\b(?:{modules})::(\w+)\(", read(f"{folder}/{file}")) if n in allowed}

linux = set(rows) | set(olds)
def show(title, names):
    print(f"\n{title}: {len(names)}")
    line = "  "
    for name in names:
        if len(line) + len(name) > 105: print(line); line = "  "
        line += name + " "
    if names: print(line)
print(f"\n{len(allowed)} names that a program may call; std makes {len(used)} of them itself")
print(f"with a routine: {len(linux & set(allowed))} on the Linux targets, {len(on_macos & set(allowed))} on macOS")
show("std calls these, and no Linux target has a routine", sorted(used - linux))
show("std calls these, and only macOS has no routine", sorted((used & linux) - on_macos))
show("std doesn't, and no Linux target has a routine", sorted(set(allowed) - used - linux))
show("std doesn't, and only macOS has no routine", sorted((set(allowed) & linux) - used - on_macos))
sys.exit(1 if wrong else 0)
