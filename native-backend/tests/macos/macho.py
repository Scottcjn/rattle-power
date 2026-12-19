#!/usr/bin/python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# macho.py: an independent writer of the Mach-O header and trailer that targets/m64 describes, for
# trying the loader's rules out and for comparing with what the backend writes.
import struct, sys
BASE = 1 << 32
PAGE = 65536
def seg(name, vm, vmsize, off, size, prot, sections=b'', count=0):
    return struct.pack('<II16sQQQQIIII', 0x19, 72 + len(sections), name, vm, vmsize, off, size, prot, prot, count, 0) + sections
def padded(b, n): return b + bytes(-len(b) % n)
def trailer(names, seg_offset):
    o = bytearray([0x11, 0x51, 0x72])      # libSystem; a pointer; segment 2 and then the offset
    n = seg_offset
    while True:
        o.append(n & 127 | (128 if n > 127 else 0)); n >>= 7
        if not n: break
    for s in names: o += b'\x40' + s.encode() + b'\0' + b'\x90'
    o.append(0)
    return padded(bytes(o), 8)
def header(text, variables, zeros, end, entry, bind):
    code = struct.pack('<16s16sQQIIIIIIII', b'__text', b'__TEXT', BASE + text, variables - text, text, 4, 0, 0, 0x80000400, 0, 0, 0)
    cmds = [
        seg(b'__PAGEZERO', 0, BASE, 0, 0, 0),
        seg(b'__TEXT', BASE, variables, 0, variables, 5, code, 1),
        seg(b'__DATA', BASE + variables, end - variables, variables, zeros - variables, 3),
        seg(b'__LINKEDIT', BASE + end, 65536, zeros, bind, 1),
        struct.pack('<12I', 0x80000022, 48, 0, 0, zeros, bind, 0, 0, 0, 0, 0, 0),
        struct.pack('<6I', 2, 24, zeros + bind, 0, zeros + bind, 0),
        struct.pack('<20I', 0xb, 80, *[0] * 18),
        struct.pack('<3I20s', 0xe, 32, 12, b'/usr/lib/dyld'),
        struct.pack('<6I', 0x1b, 24, text, variables, zeros, entry),
        struct.pack('<6I', 0x32, 24, 1, 0x000e0400, 0x000f0500, 0),
        struct.pack('<IIQQ', 0x80000028, 24, entry, 0),
        struct.pack('<6I32s', 0xc, 56, 24, 2, 0x10000, 0x10000, b'/usr/lib/libSystem.B.dylib'),
    ]
    body = b''.join(cmds)
    return (struct.pack('<8I', 0xfeedfacf, 0x100000c, 0, 2, len(cmds), len(body), 0x200085, 0) + body).ljust(PAGE, b'\0')
if __name__ == '__main__':
    # Pages: header, text, variables, then zeros in memory and the table of imports. The text is argv[1].
    code = open(sys.argv[1], 'rb').read()
    t, v, z = PAGE, 2 * PAGE, 3 * PAGE
    imports, end = 4 * PAGE, 5 * PAGE
    tail = trailer(['_write', '__exit'], imports - v)
    open(sys.argv[2], 'wb').write(header(t, v, z, end, t, len(tail)) + code.ljust(PAGE, b'\0') + bytes(PAGE) + tail)
