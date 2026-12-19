# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
import mmap, ctypes, os, sys
libc = ctypes.CDLL(None, use_errno=True)
libc.mmap.restype = ctypes.c_void_p
libc.mmap.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_long]
def m(hint, flags=0):
    return libc.mmap(hint, 1 << 16, 3, 0x22 | flags, -1, 0)
print("page", os.sysconf("SC_PAGE_SIZE"))
a = [m(0) for _ in range(3)]
print("unhinted", [hex(x) for x in a], "below 2^47:", [x < 2**47 for x in a])
h = m(0x700000000000)
print("hint 0x700000000000 ->", hex(h), h < 2**47)
h2 = m(0x100000000000, 0x100000)  # MAP_FIXED_NOREPLACE
print("fixed_noreplace 0x100000000000 ->", hex(h2))
for line in open("/proc/self/maps"):
    f = line.split()
    if len(f) > 5 and f[5] in ("[stack]", "[vdso]", "[vvar]", "[heap]") or line is None:
        print(f[5], f[0])
lines = open("/proc/self/maps").read().split("\n")
print("first", lines[0].split()[0], "last", [l for l in lines if l][-1].split()[0])
sp = ctypes.addressof(ctypes.c_int(0))
