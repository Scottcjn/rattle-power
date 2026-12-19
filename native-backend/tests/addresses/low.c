// Copyright 2026 Elyan Labs
// SPDX-License-Identifier: GPL-3.0-or-later
/* low.c: where Linux puts things, against upstream's bound of 2^47 on every address.
   Prints the address of the first stack, of this program's code (built both as a position-
   independent and as a fixed-address executable), and of anonymous mappings asked for with no
   hint, with a hint below 2^47, and with a hint that is already taken.
   Build: gcc -O1 -o low-pie low.c; gcc -O1 -static -no-pie -o low-fixed low.c */
#define _GNU_SOURCE
#include <stdio.h>
#include <stdint.h>
#include <sys/mman.h>

static const char *side(uintptr_t a) { return a < ((uintptr_t)1 << 47) ? "below 2^47" : "NOT below 2^47"; }
static void show(const char *what, void *p) { printf("%-34s %016lx  %s\n", what, (unsigned long)p, p == MAP_FAILED ? "failed" : side((uintptr_t)p)); }

int main(int argc, char **argv) {
    int local;
    (void)argc;
    show("first stack (a local)", &local);
    show("argument strings", argv[0]);
    show("code (main)", (void *)main);
    size_t size = 1 << 20;
    show("mmap, no hint", mmap(NULL, size, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0));
    void *hint = (void *)((uintptr_t)1 << 36);
    void *first = mmap(hint, size, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    show("mmap, hint 2^36", first);
    show("mmap, the same hint again", mmap(hint, size, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0));
#ifdef MAP_FIXED_NOREPLACE
    show("mmap, fixed-no-replace, taken", mmap(hint, size, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED_NOREPLACE, -1, 0));
    show("mmap, fixed-no-replace, 2^36+2^30", mmap((char *)hint + (1 << 30), size, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED_NOREPLACE, -1, 0));
#endif
    show("mmap, 64 GiB, hint 2^40", mmap((void *)((uintptr_t)1 << 40), (size_t)64 << 30, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE, -1, 0));
    return 0;
}
