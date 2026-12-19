// Copyright 2026 Elyan Labs
// SPDX-License-Identifier: GPL-3.0-or-later
/* Seeded generator: a 64-bit counter passed through a mixing function
 * (the splitmix64 construction).  Deterministic for a given seed on every
 * platform, which is all the corpus needs. */
#include "hx.h"

void hx_rng_seed(struct hx_rng *g, uint64_t seed) { g->s = seed; }

uint64_t hx_rng_u64(struct hx_rng *g)
{
    uint64_t z = (g->s += 0x9e3779b97f4a7c15ULL);
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
    return z ^ (z >> 31);
}

uint64_t hx_rng_below(struct hx_rng *g, uint64_t n)
{
    /* Rejection sampling: no modulo bias. */
    uint64_t lim = UINT64_MAX - (UINT64_MAX % n);
    uint64_t v;
    do v = hx_rng_u64(g); while (v >= lim);
    return v % n;
}
