#!/usr/bin/python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# check-file.py FILE...: compares the header page and the trailer of an unsigned executable of the
# macOS target with what macho.py writes for the same sizes. The names of the imports are read from the file.
import os, re, struct, sys
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import macho
for path in sys.argv[1:]:
    data = open(path, 'rb').read()
    segments, at, entry = {}, 32, None
    for _ in range(struct.unpack_from('<I', data, 16)[0]):
        kind, size = struct.unpack_from('<II', data, at)
        if kind == 0x19:
            segments[data[at + 8:at + 24].rstrip(b'\0')] = struct.unpack_from('<QQQQ', data, at + 24)
        if kind == 0x80000028: entry = struct.unpack_from('<Q', data, at + 8)[0]
        at += size
    d, l = segments[b'__DATA'], segments[b'__LINKEDIT']
    variables, zeros, end, bind = d[2], l[2], l[0] - macho.BASE, l[3]
    text = struct.unpack_from('<I', data, 32 + 72 + 72 + 48)[0]
    names = [m.decode() for m in re.findall(rb'\x40(_[A-Za-z0-9_]+)\0\x90', data[zeros:])]
    tail = macho.trailer(names, end - macho.PAGE - variables)
    good = data[:macho.PAGE] == macho.header(text, variables, zeros, end, entry, len(tail)) and data[zeros:] == tail
    print(path, 'same' if good and bind == len(tail) else 'DIFFERENT', f'({len(names)} imports)')
    if not good: sys.exit(1)
