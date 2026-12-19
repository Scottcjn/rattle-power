// Copyright 2026 Elyan Labs
// SPDX-License-Identifier: GPL-3.0-or-later
/* ppc64le test generator: for every row of the instruction table, boundary
 * inputs, register-aliasing cases, the RA=0 special cases, and seeded
 * random inputs.  Only table rows are ever emitted, so the corpus cannot
 * contain a privileged instruction, a system call, a branch or a storage
 * access.
 */
#include "../../common/hx.h"
#include "insn.h"
#include <string.h>

enum { S_CR = 32, S_XER = 33, S_LR = 34, S_CTR = 35 };
#define XER_SO   0x80000000ULL
#define XER_OV   0x40000000ULL
#define XER_CA   0x20000000ULL
#define XER_OV32 0x00080000ULL
#define XER_CA32 0x00040000ULL
/* XER bits that hold a value in problem state: SO OV CA, OV32 CA32, the
 * byte at ISA bits 48:55 and the 7-bit count at 57:63 (ISA 3.0C 3.2.2). */
#define XER_FLAGS   (XER_SO | XER_OV | XER_CA | XER_OV32 | XER_CA32)
#define XER_DEFINED (XER_FLAGS | 0xff7fULL)

#define MIN64 0x8000000000000000ULL
#define N(a) (sizeof(a) / sizeof((a)[0]))

/* Boundary values: 0, 1, -1, signed extremes, single bits, 0x..ffff
 * patterns, 32-bit edges, alternating bits. */
static const uint64_t BV[] = {
    0, 1, 2, 0xffffffffffffffffULL, 0xfffffffffffffffeULL,
    0x7fffffffffffffffULL, MIN64, 0x8000000000000001ULL,
    0x000000007fffffffULL, 0x0000000080000000ULL, 0x00000000ffffffffULL, 0x0000000100000000ULL,
    0xffffffff80000000ULL, 0xffffffff7fffffffULL, 0xffffffff00000000ULL,
    0x000000000000ffffULL, 0x0000000000008000ULL, 0x00000000ffff0000ULL,
    0x0000ffff0000ffffULL, 0xffff0000ffff0000ULL, 0xffff000000000000ULL,
    0x5555555555555555ULL, 0xaaaaaaaaaaaaaaaaULL,
    0x4000000000000000ULL, 0x0000000000010000ULL, 0x0000000000000080ULL,
    0x8000000080000000ULL, 0x7fffffff7fffffffULL,
};
/* The subset used where two operands are crossed. */
static const uint64_t BV16[] = {
    0, 1, 0xffffffffffffffffULL, 2, 0x7fffffffffffffffULL, MIN64,
    0x000000007fffffffULL, 0x0000000080000000ULL, 0x00000000ffffffffULL, 0x0000000100000000ULL,
    0xffffffff80000000ULL, 0x000000000000ffffULL, 0xffff0000ffff0000ULL,
    0x5555555555555555ULL, 0xaaaaaaaaaaaaaaaaULL, 0x8000000000000001ULL,
};
/* Shift counts as register values: 0/1/31/32/63/64 and beyond, plus values
 * whose high bits must be ignored. */
static const uint64_t SC[] = {
    0, 1, 2, 31, 32, 33, 63, 64, 65, 127, 128, 129,
    0xffffffffffffffffULL, 0xdeadbeef00000040ULL, 0xffffffffffffff3fULL,
};
static const long SIMM[] = { 0, 1, -1, 2, 0x7fff, -0x8000, 0x5555, -0x5556, 0xff, -256 };
static const long UIMM[] = { 0, 1, 0xffff, 0x8000, 0x7fff, 0x5555, 0xaaaa, 0x00ff, 0xff00 };
static const long SHV[] = { 0, 1, 31, 32, 63 };
static const long SHV8[] = { 0, 1, 2, 31, 32, 33, 62, 63 };
static const int SPECIAL_REGS[] = { 0, 1, 2, 13 };

struct g { struct hx_rng *rng; hx_emit_fn emit; void *ctx; };

static uint64_t rnd(struct g *g) { return hx_rng_u64(g->rng); }
static uint64_t below(struct g *g, uint64_t n) { return hx_rng_below(g->rng, n); }

/* A random operand value, biased towards interesting neighbourhoods. */
static uint64_t rnd_val(struct g *g)
{
    switch (below(g, 20)) {
    case 0: case 1: case 2: return BV[below(g, N(BV))];
    case 3: case 4: case 5: return (uint64_t)(int64_t)(int32_t)rnd(g);     /* sign-extended word */
    case 6: case 7: return below(g, 256);                                   /* small */
    case 8: return BV[below(g, N(BV))] + below(g, 5) - 2;                   /* near a boundary */
    case 9: return rnd(g) & 0xffffffffULL;                                  /* zero-extended word */
    case 10: return 1ULL << below(g, 64);                                   /* single bit */
    case 11: return ~(1ULL << below(g, 64));
    default: return rnd(g);
    }
}

struct tspec {
    const struct ppc_insn *d;
    const char *cls;
    long ops[5];
    uint64_t val[5];
    unsigned vmask;         /* bit i: val[i] is the input value of register operand i */
    int ca;                 /* -1: random, else forced XER[CA] */
    int slot;               /* special slot to force, or -1 */
    uint64_t slot_val;
    int cr_bit, cr_bit_val; /* force one CR bit (ISA numbering 0..31), or cr_bit = -1 */
};

static void spec_init(struct tspec *s, const struct ppc_insn *d, const char *cls)
{
    memset(s, 0, sizeof *s);
    s->d = d; s->cls = cls; s->ca = -1; s->slot = -1; s->cr_bit = -1;
}

static int is_reg(int kind)
{
    return kind == K_REG_OUT || kind == K_REG_IN || kind == K_REG_IN0 || kind == K_REG_INOUT;
}
static int is_reg_input(int kind)
{
    return kind == K_REG_IN || kind == K_REG_IN0 || kind == K_REG_INOUT;
}

/* Distinct random registers for every register operand.  A field where
 * register number 0 means "zero" never gets 0 here; those cases are
 * generated on purpose elsewhere. */
static void pick_regs(struct g *g, struct tspec *s)
{
    unsigned used = 0;
    int n = ppc_nfields(s->d->form);
    for (int i = 0; i < n; i++) {
        int k = s->d->form->f[i].kind;
        if (!is_reg(k)) continue;
        int r;
        do r = (int)below(g, 32); while ((used >> r & 1) || (k == K_REG_IN0 && r == 0));
        used |= 1u << r;
        s->ops[i] = r;
    }
}

static void emit_spec(struct g *g, const struct tspec *s)
{
    struct hx_test t;
    memset(&t, 0, sizeof t);
    const struct ppc_insn *d = s->d;
    int n = ppc_nfields(d->form);

    for (int i = 0; i < 32; i++) t.in.r[i] = rnd(g);
    t.in.r[S_CR] = rnd(g) & 0xffffffffULL;
    t.in.r[S_XER] = rnd(g) & XER_FLAGS;
    if (below(g, 4) == 0) t.in.r[S_XER] |= rnd(g) & 0xff7fULL;
    t.in.r[S_LR] = rnd(g);
    t.in.r[S_CTR] = rnd(g);

    unsigned used = 0;
    for (int i = 0; i < n; i++) {
        int k = d->form->f[i].kind;
        if (!is_reg(k)) continue;
        used |= 1u << s->ops[i];
        if (is_reg_input(k) && (s->vmask >> i & 1))
            t.in.r[s->ops[i]] = s->val[i];
    }
    if (s->ca >= 0)
        t.in.r[S_XER] = (t.in.r[S_XER] & ~XER_CA) | (s->ca ? XER_CA : 0);
    if (s->slot >= 0) t.in.r[s->slot] = s->slot_val;
    if (s->cr_bit >= 0) {
        uint64_t m = 1ULL << (31 - s->cr_bit);
        t.in.r[S_CR] = (t.in.r[S_CR] & ~m) | (s->cr_bit_val ? m : 0);
    }

    if (ppc_encode(d, s->ops, &t.insn)) return;     /* cannot happen for generated operands */
    ppc_render(d, s->ops, t.text, sizeof t.text, t.ops_json, sizeof t.ops_json);
    t.mnem = d->mnem;
    t.cls = s->cls;
    do t.base = 1 + (int)below(g, 31); while (used >> t.base & 1);

    /* Results the ISA leaves undefined (3.3.9.1, Divide Doubleword and
     * Divide Doubleword Unsigned): tag them so nobody compares them. */
    if (d->gen & (G_DIV_S | G_DIV_U)) {
        uint64_t a = t.in.r[s->ops[1]], b = t.in.r[s->ops[2]];
        int bad = b == 0 || ((d->gen & G_DIV_S) && a == MIN64 && b == ~0ULL);
        if (bad) {
            t.undef_gpr = 1ULL << s->ops[0];
            if (d->fixed & 1) t.undef_special[0] = 0xe0000000ULL;   /* CR0 LT GT EQ */
            t.undef_why = b == 0 ? "ISA-undefined, do not compare: divide by zero (3.3.9.1)"
                                 : "ISA-undefined, do not compare: most negative number divided by -1 (3.3.9.1)";
        }
    }
    g->emit(&t, g->ctx);
}

/* --- shared pieces ------------------------------------------------------- */

static void rand_imms(struct g *g, struct tspec *s)
{
    const struct ppc_form *f = s->d->form;
    int n = ppc_nfields(f);
    for (int i = 0; i < n; i++) {
        switch (f->f[i].kind) {
        case K_SI16: s->ops[i] = (long)(int16_t)rnd(g); break;
        case K_UI16: s->ops[i] = (long)(rnd(g) & 0xffff); break;
        case K_SH6: case K_MB6: s->ops[i] = (long)below(g, 64); break;
        case K_CRF: s->ops[i] = (long)below(g, 8); break;
        case K_L: s->ops[i] = (long)below(g, 2); break;
        case K_BC: s->ops[i] = (long)below(g, 32); break;
        case K_FXM: s->ops[i] = (s->d->gen & G_ONEHOT) ? 1L << below(g, 8) : (long)below(g, 256); break;
        default: break;
        }
    }
}

static void rand_vals(struct g *g, struct tspec *s)
{
    const struct ppc_form *f = s->d->form;
    int n = ppc_nfields(f);
    for (int i = 0; i < n; i++)
        if (is_reg_input(f->f[i].kind)) { s->val[i] = rnd_val(g); s->vmask |= 1u << i; }
}

/* Fully random test: registers, immediates, values. */
static void random_tests(struct g *g, const struct ppc_insn *d, int count)
{
    for (int c = 0; c < count; c++) {
        struct tspec s;
        spec_init(&s, d, "random");
        pick_regs(g, &s);
        rand_imms(g, &s);
        rand_vals(g, &s);
        emit_spec(g, &s);
    }
}

/* Register aliasing: every way of making register operands share a
 * register (output = input, input = input, all the same), `reps` times
 * each with random values. */
static void alias_tests(struct g *g, const struct ppc_insn *d, int reps)
{
    const struct ppc_form *f = d->form;
    int n = ppc_nfields(f), regs[5], nr = 0;
    for (int i = 0; i < n; i++) if (is_reg(f->f[i].kind)) regs[nr++] = i;
    int combos = 1;
    for (int i = 1; i < nr; i++) combos *= i + 1;
    for (int code = 0; code < combos; code++) {
        /* operand i joins the group led by operand lead[i] <= i */
        int lead[5] = { 0 }, c = code, valid = 1, distinct = 1;
        for (int i = 1; i < nr; i++) { lead[i] = c % (i + 1); c /= i + 1; }
        for (int i = 1; i < nr; i++) {
            if (lead[lead[i]] != lead[i]) valid = 0;
            if (lead[i] != i) distinct = 0;
        }
        if (!valid || distinct) continue;
        for (int rep = 0; rep < reps; rep++) {
            struct tspec s;
            spec_init(&s, d, "alias");
            pick_regs(g, &s);
            rand_imms(g, &s);
            rand_vals(g, &s);
            int ok = 1;
            for (int i = 0; i < nr; i++) {
                s.ops[regs[i]] = s.ops[regs[lead[i]]];
                if (f->f[regs[i]].kind == K_REG_IN0 && s.ops[regs[i]] == 0) ok = 0;
            }
            if (ok) emit_spec(g, &s);
        }
    }
}

/* r0, r1 (stack), r2 (TOC) and r13 (thread pointer) in every register
 * operand position.  Positions where register 0 means zero are skipped for
 * r0 here; the "ra0" class covers them. */
static void special_reg_tests(struct g *g, const struct ppc_insn *d, int reps)
{
    const struct ppc_form *f = d->form;
    int n = ppc_nfields(f);
    for (int p = 0; p < n; p++) {
        if (!is_reg(f->f[p].kind)) continue;
        for (unsigned k = 0; k < N(SPECIAL_REGS); k++) {
            int sr = SPECIAL_REGS[k];
            if (sr == 0 && f->f[p].kind == K_REG_IN0) continue;
            for (int rep = 0; rep < reps; rep++) {
                struct tspec s;
                spec_init(&s, d, "special-reg");
                int clash;
                do {
                    pick_regs(g, &s);
                    clash = 0;
                    for (int i = 0; i < n; i++)
                        if (i != p && is_reg(f->f[i].kind) && s.ops[i] == sr) clash = 1;
                } while (clash);
                s.ops[p] = sr;
                rand_imms(g, &s);
                rand_vals(g, &s);
                emit_spec(g, &s);
            }
        }
    }
}

/* Register number 0 in a field where it means the value zero. */
static void ra0_tests(struct g *g, const struct ppc_insn *d, int count)
{
    const struct ppc_form *f = d->form;
    int n = ppc_nfields(f), p = -1;
    for (int i = 0; i < n; i++) if (f->f[i].kind == K_REG_IN0) p = i;
    if (p < 0) return;
    for (int c = 0; c < count; c++) {
        struct tspec s;
        spec_init(&s, d, "ra0");
        int clash;
        do {
            pick_regs(g, &s);
            clash = 0;
            /* the output may be r0 only in a few cases; inputs never */
            for (int i = 0; i < n; i++)
                if (i != p && is_reg_input(f->f[i].kind) && s.ops[i] == 0) clash = 1;
        } while (clash);
        s.ops[p] = 0;
        rand_imms(g, &s);
        rand_vals(g, &s);
        /* r0 holds a non-zero value that must be ignored */
        s.vmask &= ~(1u << p);
        for (int i = 0; i < n; i++)
            if (f->f[i].kind == K_SI16 && c < (int)N(SIMM)) s.ops[i] = SIMM[c];
        if (f->f[0].kind == K_REG_OUT && c % 8 == 7) s.ops[0] = 0;   /* output r0, source "0" */
        emit_spec(g, &s);
    }
}

static void common_tail(struct g *g, const struct ppc_insn *d, int nrandom)
{
    alias_tests(g, d, 6);
    special_reg_tests(g, d, 2);
    ra0_tests(g, d, 40);
    random_tests(g, d, nrandom);
}

/* --- per-form boundary plans --------------------------------------------- */

/* Two register inputs at operand positions 1 and 2, output at 0. */
static void plan_two_inputs(struct g *g, const struct ppc_insn *d)
{
    const uint64_t *bset = (d->gen & G_SHCOUNT) ? SC : BV16;
    size_t nb = (d->gen & G_SHCOUNT) ? N(SC) : N(BV16);
    for (size_t i = 0; i < N(BV16); i++)
        for (size_t j = 0; j < nb; j++)
            for (int ca = 0; ca < ((d->gen & G_CA_IN) ? 2 : 1); ca++) {
                struct tspec s;
                spec_init(&s, d, "boundary");
                pick_regs(g, &s);
                rand_imms(g, &s);
                s.val[1] = BV16[i]; s.val[2] = bset[j]; s.vmask = 6;
                if (d->gen & G_CA_IN) s.ca = ca;
                emit_spec(g, &s);
            }
    /* divide edges: every boundary dividend over zero, the one signed
     * overflow pair in several register arrangements, and its neighbours
     * (which are well defined) */
    if (d->gen & (G_DIV_S | G_DIV_U)) {
        static const uint64_t near[][2] = {
            { MIN64, 1 }, { MIN64 + 1, ~0ULL }, { MIN64, ~1ULL }, { ~0ULL, ~0ULL }, { MIN64, MIN64 },
            { 0x7fffffffffffffffULL, ~0ULL }, { MIN64, 2 }, { 1, ~0ULL }, { ~0ULL, 1 }, { 0, ~0ULL },
            { ~0ULL, MIN64 }, { 0x7fffffffffffffffULL, MIN64 },
        };
        for (size_t i = 0; i < N(BV); i++) {
            struct tspec s;
            spec_init(&s, d, "div-edge");
            pick_regs(g, &s);
            s.val[1] = BV[i]; s.val[2] = 0; s.vmask = 6;
            emit_spec(g, &s);
        }
        for (int rep = 0; rep < 12; rep++) {
            struct tspec s;
            spec_init(&s, d, "div-edge");
            pick_regs(g, &s);
            s.val[1] = MIN64; s.val[2] = ~0ULL; s.vmask = 6;
            if (rep % 4 == 1) s.ops[0] = s.ops[1];      /* quotient over the dividend */
            if (rep % 4 == 2) s.ops[0] = s.ops[2];      /* quotient over the divisor  */
            emit_spec(g, &s);
        }
        for (size_t i = 0; i < N(near); i++) {
            struct tspec s;
            spec_init(&s, d, "div-edge");
            pick_regs(g, &s);
            s.val[1] = near[i][0]; s.val[2] = near[i][1]; s.vmask = 6;
            emit_spec(g, &s);
        }
        for (int rep = 0; rep < 6; rep++) {             /* x / x with one register: 1, or 0/0 */
            struct tspec s;
            spec_init(&s, d, "div-edge");
            pick_regs(g, &s);
            s.ops[2] = s.ops[1];
            s.val[1] = rep == 0 ? 0 : rnd_val(g); s.vmask = 2;
            emit_spec(g, &s);
        }
    }
    /* the register-move idiom: or with both sources the same register */
    if (!strcmp(d->mnem, "or"))
        for (size_t i = 0; i < N(BV) + 32; i++) {
            struct tspec s;
            spec_init(&s, d, "mr");
            pick_regs(g, &s);
            s.ops[2] = s.ops[1];
            s.val[1] = i < N(BV) ? BV[i] : rnd(g); s.vmask = 2;
            if (i % 8 == 7) s.ops[0] = s.ops[1];        /* mr rX,rX */
            emit_spec(g, &s);
        }
    common_tail(g, d, 300);
}

/* One register input at position 1, output at 0, nothing else. */
static void plan_one_input(struct g *g, const struct ppc_insn *d)
{
    for (size_t i = 0; i < N(BV); i++)
        for (int ca = 0; ca < ((d->gen & G_CA_IN) ? 2 : 1); ca++) {
            struct tspec s;
            spec_init(&s, d, "boundary");
            pick_regs(g, &s);
            s.val[1] = BV[i]; s.vmask = 2;
            if (d->gen & G_CA_IN) s.ca = ca;
            emit_spec(g, &s);
        }
    common_tail(g, d, 300);
}

/* Register input at 1 and a 16-bit immediate at 2. */
static void plan_imm(struct g *g, const struct ppc_insn *d)
{
    int is_signed = d->form->f[2].kind == K_SI16;
    size_t ni = is_signed ? N(SIMM) : N(UIMM);
    for (size_t i = 0; i < N(BV16); i++)
        for (size_t j = 0; j < ni; j++) {
            struct tspec s;
            spec_init(&s, d, "boundary");
            pick_regs(g, &s);
            s.val[1] = BV16[i]; s.vmask = 2;
            s.ops[2] = is_signed ? SIMM[j] : UIMM[j];
            emit_spec(g, &s);
        }
    common_tail(g, d, 250);
}

/* MD-form rotates: value x shift x mask position. */
static void plan_md(struct g *g, const struct ppc_insn *d)
{
    int insert = d->form->f[0].kind == K_REG_INOUT;
    for (size_t i = 0; i < N(BV16); i++)
        for (size_t a = 0; a < N(SHV); a++)
            for (size_t b = 0; b < N(SHV); b++) {
                struct tspec s;
                spec_init(&s, d, "boundary");
                pick_regs(g, &s);
                s.val[1] = BV16[i]; s.vmask = 2;
                if (insert) {
                    unsigned sel = (unsigned)((i + a + b) % 3);
                    s.val[0] = sel == 0 ? 0 : sel == 1 ? ~0ULL : rnd(g);
                    s.vmask |= 1;
                }
                s.ops[2] = SHV[a]; s.ops[3] = SHV[b];
                emit_spec(g, &s);
            }
    common_tail(g, d, 300);
}

/* MDS-form rotate: value x count register x mask position. */
static void plan_mds(struct g *g, const struct ppc_insn *d)
{
    for (size_t i = 0; i < N(BV16); i += 2)
        for (size_t j = 0; j < N(SC); j++)
            for (size_t b = 0; b < N(SHV); b++) {
                struct tspec s;
                spec_init(&s, d, "boundary");
                pick_regs(g, &s);
                s.val[1] = BV16[i]; s.val[2] = SC[j]; s.vmask = 6;
                s.ops[3] = SHV[b];
                emit_spec(g, &s);
            }
    common_tail(g, d, 300);
}

static void plan_sradi(struct g *g, const struct ppc_insn *d)
{
    for (size_t i = 0; i < N(BV); i++)
        for (size_t a = 0; a < N(SHV8); a++) {
            struct tspec s;
            spec_init(&s, d, "boundary");
            pick_regs(g, &s);
            s.val[1] = BV[i]; s.vmask = 2;
            s.ops[2] = SHV8[a];
            emit_spec(g, &s);
        }
    common_tail(g, d, 250);
}

/* Compares: operands at 2 (register) and 3 (register or immediate). */
static void plan_cmp(struct g *g, const struct ppc_insn *d)
{
    int k3 = d->form->f[3].kind;
    size_t n3 = k3 == K_REG_IN ? N(BV16) : k3 == K_SI16 ? N(SIMM) : N(UIMM);
    for (size_t i = 0; i < N(BV16); i++)
        for (size_t j = 0; j < n3; j++)
            for (int l = 0; l < 2; l++) {
                struct tspec s;
                spec_init(&s, d, "boundary");
                pick_regs(g, &s);
                s.ops[0] = (long)below(g, 8);
                s.ops[1] = l;
                s.val[2] = BV16[i]; s.vmask = 4;
                if (k3 == K_REG_IN) { s.val[3] = BV16[j]; s.vmask |= 8; }
                else s.ops[3] = k3 == K_SI16 ? SIMM[j] : UIMM[j];
                emit_spec(g, &s);
            }
    /* random, with equality (whole and low word) made likely */
    for (int c = 0; c < 300; c++) {
        struct tspec s;
        spec_init(&s, d, "random");
        pick_regs(g, &s);
        rand_imms(g, &s);
        rand_vals(g, &s);
        unsigned how = (unsigned)below(g, 6);
        if (k3 == K_REG_IN) {
            if (how == 0) s.val[3] = s.val[2];
            else if (how == 1) s.val[3] = (rnd(g) << 32) | (s.val[2] & 0xffffffffULL);
        } else if (how <= 1) {
            uint64_t imm = k3 == K_SI16 ? (uint64_t)(int64_t)s.ops[3] : (uint64_t)s.ops[3];
            s.val[2] = how == 0 ? imm : (rnd(g) << 32) | (imm & 0xffffffffULL);
        }
        emit_spec(g, &s);
    }
    alias_tests(g, d, 8);
    special_reg_tests(g, d, 2);
}

static void plan_isel(struct g *g, const struct ppc_insn *d)
{
    for (int bc = 0; bc < 32; bc++)
        for (int rep = 0; rep < 4; rep++) {
            struct tspec s;
            spec_init(&s, d, "boundary");
            pick_regs(g, &s);
            rand_vals(g, &s);
            s.ops[3] = bc;
            s.cr_bit = bc; s.cr_bit_val = rep & 1;
            emit_spec(g, &s);
        }
    for (int bc = 0; bc < 32; bc++)
        for (int rep = 0; rep < 2; rep++) {
            struct tspec s;
            spec_init(&s, d, "ra0");
            do pick_regs(g, &s); while (s.ops[2] == 0);
            rand_vals(g, &s);
            s.ops[1] = 0; s.vmask &= ~2u;
            s.ops[3] = bc;
            s.cr_bit = bc; s.cr_bit_val = rep & 1;
            emit_spec(g, &s);
        }
    alias_tests(g, d, 6);
    special_reg_tests(g, d, 2);
    random_tests(g, d, 200);
}

/* Moves from a special register: force that register's input value. */
static void plan_from_special(struct g *g, const struct ppc_insn *d, int slot, uint64_t mask)
{
    for (size_t i = 0; i < N(BV) + 150; i++) {
        struct tspec s;
        spec_init(&s, d, i < N(BV) ? "boundary" : "random");
        pick_regs(g, &s);
        s.slot = slot;
        s.slot_val = (i < N(BV) ? BV[i] : rnd(g)) & mask;
        emit_spec(g, &s);
    }
    special_reg_tests(g, d, 4);
}

static void plan_to_special(struct g *g, const struct ppc_insn *d)
{
    for (size_t i = 0; i < N(BV); i++) {
        struct tspec s;
        spec_init(&s, d, "boundary");
        pick_regs(g, &s);
        s.val[0] = BV[i]; s.vmask = 1;
        emit_spec(g, &s);
    }
    special_reg_tests(g, d, 4);
    for (int c = 0; c < 200; c++) {
        struct tspec s;
        spec_init(&s, d, "random");
        pick_regs(g, &s);
        s.val[0] = (c & 1) ? rnd(g) : rnd_val(g); s.vmask = 1;
        emit_spec(g, &s);
    }
}

static void plan_mtcrf(struct g *g, const struct ppc_insn *d)
{
    static const long masks[] = { 0x00, 0xff, 0x80, 0x01, 0x55, 0xaa, 0x0f, 0xf0 };
    if (d->gen & G_ONEHOT) {
        for (int bit = 0; bit < 8; bit++)
            for (size_t i = 0; i < N(BV16) + 8; i++) {
                struct tspec s;
                spec_init(&s, d, i < N(BV16) ? "boundary" : "random");
                pick_regs(g, &s);
                s.ops[0] = 1L << bit;
                s.val[1] = i < N(BV16) ? BV16[i] : rnd(g); s.vmask = 2;
                emit_spec(g, &s);
            }
    } else {
        for (size_t m = 0; m < N(masks); m++)
            for (size_t i = 0; i < N(BV16); i++) {
                struct tspec s;
                spec_init(&s, d, "boundary");
                pick_regs(g, &s);
                s.ops[0] = masks[m];
                s.val[1] = BV16[i]; s.vmask = 2;
                emit_spec(g, &s);
            }
        for (long m = 0; m < 256; m++) {            /* every mask once */
            struct tspec s;
            spec_init(&s, d, "random");
            pick_regs(g, &s);
            s.ops[0] = m;
            s.val[1] = rnd(g); s.vmask = 2;
            emit_spec(g, &s);
        }
    }
    special_reg_tests(g, d, 4);
}

void hx_arch_generate(struct hx_rng *rng, const char *only, hx_emit_fn emit, void *ctx)
{
    struct g g = { rng, emit, ctx };
    for (size_t i = 0; i < ppc_ninsns; i++) {
        const struct ppc_insn *d = &ppc_insns[i];
        const struct ppc_form *f = d->form;
        if (only && strcmp(only, d->mnem)) continue;
        if (f == &F_XO3 || f == &F_XLOG3) plan_two_inputs(&g, d);
        else if (f == &F_XO2 || f == &F_XLOG2) plan_one_input(&g, d);
        else if (f == &F_DARITH || f == &F_DARITH0 || f == &F_DLOGIC) plan_imm(&g, d);
        else if (f == &F_MD || f == &F_MDI) plan_md(&g, d);
        else if (f == &F_MDS) plan_mds(&g, d);
        else if (f == &F_XS) plan_sradi(&g, d);
        else if (f == &F_CMPX || f == &F_CMPDS || f == &F_CMPDU) plan_cmp(&g, d);
        else if (f == &F_ISEL) plan_isel(&g, d);
        else if (f == &F_MTCRF) plan_mtcrf(&g, d);
        else if (f == &F_RSONLY) plan_to_special(&g, d);
        else if (f == &F_RTONLY) {
            if (!strcmp(d->mnem, "mfxer")) plan_from_special(&g, d, S_XER, XER_DEFINED);
            else if (!strcmp(d->mnem, "mflr")) plan_from_special(&g, d, S_LR, ~0ULL);
            else if (!strcmp(d->mnem, "mfctr")) plan_from_special(&g, d, S_CTR, ~0ULL);
            else plan_from_special(&g, d, S_CR, 0xffffffffULL);
        }
    }
}
