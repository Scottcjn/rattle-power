// Copyright 2026 Elyan Labs
// SPDX-License-Identifier: GPL-3.0-or-later
/* aarch64 test generator: for every row of the instruction table, boundary
 * inputs, register-aliasing cases, register 31 in every register position
 * (stack pointer or zero register, depending on the field), the encodings
 * behind the common assembler aliases, and seeded random inputs.  Only
 * table rows are ever emitted and every word passes a64_valid(), so the
 * corpus cannot contain a load or store, a branch, a system call, a system
 * register access other than the flags, or an unallocated encoding.
 */
#include "../../common/hx.h"
#include "insn.h"
#include <string.h>

enum { S_SP = 31, S_NZCV = 32 };
#define MIN64 0x8000000000000000ULL
#define N(a) (sizeof(a) / sizeof((a)[0]))

/* Boundary values: 0, 1, -1, signed extremes of both sizes, single bits,
 * 32-bit edges with clean and with dirty upper halves, alternating bits. */
static const uint64_t BV[] = {
    0, 1, 2, 0xffffffffffffffffULL, 0xfffffffffffffffeULL,
    0x7fffffffffffffffULL, MIN64, 0x8000000000000001ULL,
    0x000000007fffffffULL, 0x0000000080000000ULL, 0x00000000ffffffffULL, 0x0000000100000000ULL,
    0xffffffff80000000ULL, 0xffffffff7fffffffULL, 0xffffffff00000000ULL,
    0x000000000000ffffULL, 0x0000000000008000ULL, 0x00000000ffff0000ULL,
    0x0000ffff0000ffffULL, 0xffff0000ffff0000ULL, 0xffff000000000000ULL,
    0x5555555555555555ULL, 0xaaaaaaaaaaaaaaaaULL,
    0x4000000000000000ULL, 0x0000000000010000ULL, 0x0000000000000080ULL,
    0x8000000080000000ULL, 0x7fffffff7fffffffULL, 0x00000000000000ffULL, 0x0000000080000001ULL,
    0x123456780000007fULL, 0xdeadbeef00000000ULL,
};
/* The subset used where two operands are crossed. */
static const uint64_t BV16[] = {
    0, 1, 0xffffffffffffffffULL, 2, 0x7fffffffffffffffULL, MIN64,
    0x000000007fffffffULL, 0x0000000080000000ULL, 0x00000000ffffffffULL, 0x0000000100000000ULL,
    0xffffffff80000000ULL, 0x000000000000ffffULL, 0xffff0000ffff0000ULL,
    0x5555555555555555ULL, 0xaaaaaaaaaaaaaaaaULL, 0x8000000000000001ULL,
};
/* Shift counts as register values: around both register sizes, plus values
 * whose high bits must be ignored. */
static const uint64_t SC[] = {
    0, 1, 2, 31, 32, 33, 63, 64, 65, 127, 128, 129,
    0xffffffffffffffffULL, 0xdeadbeef00000040ULL, 0xffffffffffffff3fULL, 0xffffffffffffffe0ULL,
};
static const long IMM12[] = { 0, 1, 0xfff, 0x800, 0x7ff, 0x555, 0xaaa };
static const long IMM16[] = { 0, 1, 0xffff, 0x8000, 0x7fff, 0x5555, 0xaaaa, 0x00ff, 0xff00 };
static const long ADRIMM[] = { 0, 1, -1, 2, 3, 4, -4, 8, 0x1000, -0x1000, 0xfff, 0xfffff, -0x100000, 0xffffe, -0xfffff,
                               0x55555, -0x55556, 0x80000, -0x80000, 0x7ffff };
static const int SPECIAL_REGS[] = { 16, 17, 18, 29, 30 };

struct g { struct hx_rng *rng; hx_emit_fn emit; void *ctx; };

static uint64_t rnd(struct g *g) { return hx_rng_u64(g->rng); }
static uint64_t below(struct g *g, uint64_t n) { return hx_rng_below(g->rng, n); }

/* A random operand value, biased towards interesting neighbourhoods. */
static uint64_t rnd_val(struct g *g)
{
    switch (below(g, 20)) {
    case 0: case 1: case 2: return BV[below(g, N(BV))];
    case 3: case 4: return (uint64_t)(int64_t)(int32_t)rnd(g);              /* sign-extended word */
    case 5: return (rnd(g) << 32) | BV[below(g, N(BV))] >> 32;              /* boundary in the low word, dirt above */
    case 6: case 7: return below(g, 256);                                   /* small */
    case 8: return BV[below(g, N(BV))] + below(g, 5) - 2;                   /* near a boundary */
    case 9: return rnd(g) & 0xffffffffULL;                                  /* zero-extended word */
    case 10: return 1ULL << below(g, 64);                                   /* single bit */
    case 11: return ~(1ULL << below(g, 64));
    default: return rnd(g);
    }
}

struct tspec {
    const struct a64_insn *d;
    const char *cls;
    long ops[A64_MAXF];
    uint64_t val[A64_MAXF];
    unsigned vmask;         /* bit i: val[i] is the input value of register operand i */
    int flags;              /* -1: random, else the NZCV nibble (N=8, Z=4, C=2, V=1) */
};

static void spec_init(struct tspec *s, const struct a64_insn *d, const char *cls)
{
    memset(s, 0, sizeof *s);
    s->d = d; s->cls = cls; s->flags = -1;
}

static int is_reg(int k)
{
    return k == K_RD || k == K_RD_SP || k == K_RDIO || k == K_RN || k == K_RN_SP || k == K_RM || k == K_RA;
}
static int is_reg_input(int k)
{
    return k == K_RDIO || k == K_RN || k == K_RN_SP || k == K_RM || k == K_RA;
}
static int is_sp_kind(int k) { return k == K_RD_SP || k == K_RN_SP; }
static int has_kind(const struct a64_form *f, int kind)
{
    for (int i = 0; i < A64_MAXF; i++) if (f->f[i].kind == kind) return 1;
    return 0;
}
static int find_kind(const struct a64_form *f, int kind)
{
    for (int i = 0; i < A64_MAXF; i++) if (f->f[i].kind == kind) return i;
    return -1;
}

/* Distinct random registers X0..X30 for every register operand.  Register
 * 31 is never picked here; the tests that use it say so in their class. */
static void pick_regs(struct g *g, struct tspec *s)
{
    unsigned used = 0;
    int n = a64_nfields(s->d->form);
    for (int i = 0; i < n; i++) {
        if (!is_reg(s->d->form->f[i].kind)) continue;
        int r;
        do r = (int)below(g, 31); while (used >> r & 1);
        used |= 1u << r;
        s->ops[i] = r;
    }
}

/* A random allocated bitmask immediate for a 64- or 32-bit row, in its
 * canonical encoding (rotate field below the element size). */
static void rand_bitmask(struct g *g, int is64, long *n, long *immr, long *imms)
{
    int len = 1 + (int)below(g, is64 ? 6 : 5);          /* element size 2^len */
    int esize = 1 << len;
    int ones = 1 + (int)below(g, (uint64_t)esize - 1);  /* 1..esize-1 */
    *n = len == 6;
    *imms = (len == 6 ? 0 : (0x3f & ~(2 * esize - 1))) | (ones - 1);
    *immr = (long)below(g, (uint64_t)esize);
}

static void rand_imms(struct g *g, struct tspec *s)
{
    const struct a64_insn *d = s->d;
    const struct a64_form *f = d->form;
    int n = a64_nfields(f), w = (d->gen & G_W) != 0;
    int bitmask = has_kind(f, K_N);
    for (int i = 0; i < n; i++) {
        switch (f->f[i].kind) {
        case K_IMM12:  s->ops[i] = below(g, 3) ? (long)(rnd(g) & 0xfff) : IMM12[below(g, N(IMM12))]; break;
        case K_SH:     s->ops[i] = (long)below(g, 2); break;
        case K_SHIFT:  s->ops[i] = (long)below(g, (d->gen & G_ROR_OK) ? 4 : 3); break;
        case K_IMM6:   s->ops[i] = (long)below(g, w ? 32 : 64); break;
        case K_OPTION: s->ops[i] = (long)below(g, 8); break;
        case K_IMM3:   s->ops[i] = (long)below(g, 5); break;
        case K_N:      rand_bitmask(g, !w, &s->ops[i], &s->ops[i + 1], &s->ops[i + 2]); break;
        case K_IMMR: case K_IMMS:
            if (!bitmask) s->ops[i] = (long)below(g, w ? 32 : 64);
            break;
        case K_HW:     s->ops[i] = (long)below(g, w ? 2 : 4); break;
        case K_IMM16:  s->ops[i] = below(g, 3) ? (long)(rnd(g) & 0xffff) : IMM16[below(g, N(IMM16))]; break;
        case K_COND:   s->ops[i] = (long)below(g, 16); break;
        case K_NZCV:   s->ops[i] = (long)below(g, 16); break;
        case K_IMM5:   s->ops[i] = (long)below(g, 32); break;
        case K_ADR:    s->ops[i] = below(g, 4) ? (long)(rnd(g) & 0x1fffff) - 0x100000 : ADRIMM[below(g, N(ADRIMM))]; break;
        default: break;
        }
    }
}

static void rand_vals(struct g *g, struct tspec *s)
{
    const struct a64_form *f = s->d->form;
    int n = a64_nfields(f);
    for (int i = 0; i < n; i++)
        if (is_reg_input(f->f[i].kind)) { s->val[i] = rnd_val(g); s->vmask |= 1u << i; }
}

static void emit_spec(struct g *g, const struct tspec *s)
{
    struct hx_test t;
    memset(&t, 0, sizeof t);
    const struct a64_insn *d = s->d;
    const struct a64_form *f = d->form;
    int n = a64_nfields(f);

    for (int i = 0; i <= 30; i++) t.in.r[i] = rnd(g);
    t.in.r[S_SP] = below(g, 4) ? rnd(g) : rnd_val(g);
    t.in.r[S_NZCV] = (rnd(g) & 0xfULL) << 28;

    unsigned used = 0;
    for (int i = 0; i < n; i++) {
        int k = f->f[i].kind;
        if (!is_reg(k)) continue;
        long r = s->ops[i];
        if (r != 31) used |= 1u << r;
        if (is_reg_input(k) && (s->vmask >> i & 1)) {
            if (r != 31) t.in.r[r] = s->val[i];
            else if (is_sp_kind(k)) t.in.r[S_SP] = s->val[i];
            /* else: the zero register; SP keeps an unrelated value that must be ignored */
        }
    }
    if (s->flags >= 0) t.in.r[S_NZCV] = (uint64_t)s->flags << 28;

    if (a64_encode(d, s->ops, &t.insn)) return;     /* not an allocated encoding: never emitted */
    a64_render(d, s->ops, t.text, sizeof t.text, t.ops_json, sizeof t.ops_json);
    t.mnem = d->mnem;
    t.cls = s->cls;
    do t.base = (int)below(g, 31); while (used >> t.base & 1);
    if (f == &F_ADR && s->ops[0] != 31) t.pcrel_gpr = 1ULL << s->ops[0];
    g->emit(&t, g->ctx);
}

/* --- shared pieces ------------------------------------------------------- */

static void fresh(struct g *g, struct tspec *s, const struct a64_insn *d, const char *cls)
{
    spec_init(s, d, cls);
    pick_regs(g, s);
    rand_imms(g, s);
    rand_vals(g, s);
}

static void random_tests(struct g *g, const struct a64_insn *d, int count)
{
    for (int c = 0; c < count; c++) {
        struct tspec s;
        fresh(g, &s, d, "random");
        emit_spec(g, &s);
    }
}

/* Register aliasing: every way of making register operands share a
 * register (output = input, input = input, all the same). */
static void alias_tests(struct g *g, const struct a64_insn *d, int reps)
{
    const struct a64_form *f = d->form;
    int n = a64_nfields(f), regs[A64_MAXF], nr = 0;
    for (int i = 0; i < n; i++) if (is_reg(f->f[i].kind)) regs[nr++] = i;
    int combos = 1;
    for (int i = 1; i < nr; i++) combos *= i + 1;
    for (int code = 0; code < combos; code++) {
        /* operand i joins the group led by operand lead[i] <= i */
        int lead[A64_MAXF] = { 0 }, c = code, valid = 1, distinct = 1;
        for (int i = 1; i < nr; i++) { lead[i] = c % (i + 1); c /= i + 1; }
        for (int i = 1; i < nr; i++) {
            if (lead[lead[i]] != lead[i]) valid = 0;
            if (lead[i] != i) distinct = 0;
        }
        if (!valid || distinct) continue;
        for (int rep = 0; rep < reps; rep++) {
            struct tspec s;
            fresh(g, &s, d, "alias");
            for (int i = 0; i < nr; i++) s.ops[regs[i]] = s.ops[regs[lead[i]]];
            emit_spec(g, &s);
        }
    }
}

/* Register 31 in each register position, alone and in all positions at
 * once.  The class says what 31 means in the position under test. */
static void reg31_tests(struct g *g, const struct a64_insn *d, int reps)
{
    const struct a64_form *f = d->form;
    int n = a64_nfields(f), nreg = 0;
    for (int p = 0; p < n; p++) {
        if (!is_reg(f->f[p].kind)) continue;
        nreg++;
        for (int rep = 0; rep < reps; rep++) {
            struct tspec s;
            fresh(g, &s, d, is_sp_kind(f->f[p].kind) ? "reg31-sp" : "reg31-zr");
            s.ops[p] = 31;
            if (rep < (int)N(BV16) && is_sp_kind(f->f[p].kind)) s.val[p] = BV16[rep];
            emit_spec(g, &s);
        }
    }
    if (nreg > 1)
        for (int rep = 0; rep < reps; rep++) {
            struct tspec s;
            fresh(g, &s, d, "reg31-all");
            for (int p = 0; p < n; p++) if (is_reg(f->f[p].kind)) s.ops[p] = 31;
            emit_spec(g, &s);
        }
}

/* X16, X17 (linker scratch), X18 (platform register), X29 (frame pointer)
 * and X30 (link register) in every register position. */
static void special_reg_tests(struct g *g, const struct a64_insn *d, int reps)
{
    const struct a64_form *f = d->form;
    int n = a64_nfields(f);
    for (int p = 0; p < n; p++) {
        if (!is_reg(f->f[p].kind)) continue;
        for (unsigned k = 0; k < N(SPECIAL_REGS); k++)
            for (int rep = 0; rep < reps; rep++) {
                struct tspec s;
                int clash;
                do {
                    fresh(g, &s, d, "special-reg");
                    clash = 0;
                    for (int i = 0; i < n; i++)
                        if (i != p && is_reg(f->f[i].kind) && s.ops[i] == SPECIAL_REGS[k]) clash = 1;
                } while (clash);
                s.ops[p] = SPECIAL_REGS[k];
                emit_spec(g, &s);
            }
    }
}

/* Every condition code against every value of the four flags. */
static void cond_tests(struct g *g, const struct a64_insn *d)
{
    int pc = find_kind(d->form, K_COND);
    for (int cond = 0; cond < 16; cond++)
        for (int fl = 0; fl < 16; fl++) {
            struct tspec s;
            fresh(g, &s, d, "cond");
            s.ops[pc] = cond;
            s.flags = fl;
            emit_spec(g, &s);
        }
}

/* The encodings behind the usual assembler aliases (negate, compare, test,
 * move, multiply, conditional set / increment, rotate ...): the same table
 * rows with one operand fixed. */
static void alias_form_tests(struct g *g, const struct a64_insn *d)
{
    const struct a64_form *f = d->form;
    const char *r = d->raw;
    int rd31 = 0, rn31 = 0, ra31 = 0, same_nm = 0, zr_nm = 0, imm0 = 0;
    if (f == &F_ADDSUB_SH && !strncmp(r, "sub", 3)) rn31 = 1;                     /* neg, negs */
    if ((f == &F_ADDSUB_SH || f == &F_ADDSUB_IMM_S || f == &F_ADDSUB_EXT_S) && (d->gen & G_SETFLAGS)) rd31 = 1;  /* cmp, cmn */
    if (f == &F_RRR && !strncmp(r, "sbc", 3)) rn31 = 1;                           /* ngc, ngcs */
    if (f == &F_LOG_SH && (!strcmp(r, "orr") || !strcmp(r, "orn"))) rn31 = 1;     /* mov, mvn */
    if ((f == &F_LOG_SH || f == &F_LOG_IMM_S) && !strcmp(r, "ands")) rd31 = 1;    /* tst */
    if (f == &F_LOG_IMM && !strcmp(r, "orr")) rn31 = 1;                           /* mov #bitmask */
    if (f == &F_RRRR) ra31 = 1;                                                   /* mul, mneg */
    if (f == &F_CSEL && strcmp(r, "csel")) { same_nm = 1; zr_nm = 1; }            /* cinc/cinv/cneg, cset/csetm */
    if (f == &F_EXTR) same_nm = 1;                                                /* ror #imm */
    if (f == &F_ADDSUB_IMM && !strcmp(r, "add")) imm0 = 1;                        /* mov to / from SP */
    for (int variant = 0; variant < 6; variant++) {
        int on = variant == 0 ? rd31 : variant == 1 ? rn31 : variant == 2 ? ra31 :
                 variant == 3 ? same_nm : variant == 4 ? zr_nm : imm0;
        if (!on) continue;
        for (size_t i = 0; i < N(BV) + 8; i++) {
            struct tspec s;
            fresh(g, &s, d, "alias-form");
            for (int p = 0; p < A64_MAXF; p++)
                if (is_reg_input(f->f[p].kind) && i < N(BV)) s.val[p] = (p & 1) ? BV[i] : BV[(i * 7 + 3) % N(BV)];
            switch (variant) {
            case 0: s.ops[0] = 31; break;
            case 1: s.ops[1] = 31; break;
            case 2: s.ops[3] = 31; break;
            case 3: s.ops[2] = s.ops[1]; break;
            case 4: s.ops[1] = s.ops[2] = 31; break;
            case 5: s.ops[2] = 0; s.ops[3] = 0;
                    if (i % 3 == 0) s.ops[0] = 31; else if (i % 3 == 1) s.ops[1] = 31;
                    break;
            }
            emit_spec(g, &s);
        }
    }
}

static void common_tail(struct g *g, const struct a64_insn *d, int nrandom)
{
    alias_tests(g, d, 4);
    reg31_tests(g, d, 6);
    special_reg_tests(g, d, 1);
    alias_form_tests(g, d);
    if (d->gen & G_COND) cond_tests(g, d);
    random_tests(g, d, nrandom);
}

/* --- per-form boundary plans --------------------------------------------- */

/* Rows with two register inputs at operand positions 1 and 2. */
static void plan_two_inputs(struct g *g, const struct a64_insn *d)
{
    const struct a64_form *f = d->form;
    int w = (d->gen & G_W) != 0;
    const uint64_t *bset = (d->gen & G_SHCOUNT) ? SC : BV16;
    size_t nb = (d->gen & G_SHCOUNT) ? N(SC) : N(BV16);
    int pshift = find_kind(f, K_SHIFT), pamt = find_kind(f, K_IMM6);
    int popt = find_kind(f, K_OPTION), pimm3 = find_kind(f, K_IMM3);
    for (size_t i = 0; i < N(BV16); i++)
        for (size_t j = 0; j < nb; j++)
            for (int c = 0; c < ((d->gen & G_CARRY_IN) ? 2 : 1); c++) {
                struct tspec s;
                fresh(g, &s, d, "boundary");
                s.val[1] = BV16[i]; s.val[2] = bset[j];
                if (d->gen & G_CARRY_IN) s.flags = (int)(below(g, 16) & ~2u) | (c ? 2 : 0);
                /* half of the crossed pairs use the operands unshifted / unextended */
                if (pshift >= 0 && (i + j) % 2 == 0) { s.ops[pshift] = 0; s.ops[pamt] = 0; }
                if (popt >= 0 && (i + j) % 2 == 0) { s.ops[popt] = w ? 2 : 3; s.ops[pimm3] = 0; }
                emit_spec(g, &s);
            }
    /* shifted-register rows: every shift kind with the amounts at the edges */
    if (pshift >= 0) {
        static const long amt64[] = { 0, 1, 31, 32, 33, 62, 63 }, amt32[] = { 0, 1, 15, 16, 30, 31 };
        const long *amt = w ? amt32 : amt64;
        size_t na = w ? N(amt32) : N(amt64);
        for (long kind = 0; kind < ((d->gen & G_ROR_OK) ? 4 : 3); kind++)
            for (size_t a = 0; a < na; a++)
                for (size_t i = 0; i < N(BV16); i += 2) {
                    struct tspec s;
                    fresh(g, &s, d, "boundary");
                    s.val[2] = BV16[i];
                    s.ops[pshift] = kind; s.ops[pamt] = amt[a];
                    emit_spec(g, &s);
                }
    }
    /* extended-register rows: every extend kind and left shift */
    if (popt >= 0)
        for (long opt = 0; opt < 8; opt++)
            for (long sh = 0; sh < 5; sh++)
                for (size_t i = 0; i < N(BV16); i += 3) {
                    struct tspec s;
                    fresh(g, &s, d, "boundary");
                    s.val[2] = BV16[i];
                    s.ops[popt] = opt; s.ops[pimm3] = sh;
                    emit_spec(g, &s);
                }
    /* extract: every interesting split position */
    if (f == &F_EXTR)
        for (long lsb = 0; lsb < (w ? 32 : 64); lsb++)
            for (int rep = 0; rep < 3; rep++) {
                struct tspec s;
                fresh(g, &s, d, "boundary");
                s.ops[3] = lsb;
                if (rep == 0) { s.val[1] = ~0ULL; s.val[2] = 0; }
                if (rep == 1) { s.val[1] = 0; s.val[2] = ~0ULL; }
                emit_spec(g, &s);
            }
    /* Divide edges.  Both are DEFINED on this architecture: a zero divisor
     * gives 0, and the most negative number divided by -1 gives the most
     * negative number.  Tested in both register sizes; for the W rows the
     * upper halves of the inputs hold dirt that must be ignored. */
    if (d->gen & (G_DIV_S | G_DIV_U)) {
        uint64_t min = w ? 0x80000000ULL : MIN64, m1 = w ? 0xffffffffULL : ~0ULL;
        uint64_t max = w ? 0x7fffffffULL : 0x7fffffffffffffffULL;
        const uint64_t near[][2] = {
            { min, 1 }, { min + 1, m1 }, { min, m1 - 1 }, { m1, m1 }, { min, min },
            { max, m1 }, { min, 2 }, { 1, m1 }, { m1, 1 }, { 0, m1 }, { m1, min }, { max, min },
            { 7, 2 }, { m1 - 6, 2 }, { 7, m1 - 1 }, { m1 - 6, m1 - 1 },      /* rounding toward zero: +-7 / +-2 */
        };
        for (size_t i = 0; i < N(BV); i++)
            for (int dirty = 0; dirty < 2; dirty++) {
                struct tspec s;
                fresh(g, &s, d, "div-edge");
                s.val[1] = BV[i]; s.val[2] = (w && dirty) ? rnd(g) << 32 : 0;
                emit_spec(g, &s);
            }
        for (int rep = 0; rep < 16; rep++) {
            struct tspec s;
            fresh(g, &s, d, "div-edge");
            s.val[1] = min; s.val[2] = m1;
            if (w && rep >= 4) { s.val[1] |= rnd(g) << 32; s.val[2] |= rnd(g) << 32; }
            if (rep % 4 == 1) s.ops[0] = s.ops[1];      /* quotient over the dividend */
            if (rep % 4 == 2) s.ops[0] = s.ops[2];      /* quotient over the divisor  */
            emit_spec(g, &s);
        }
        for (size_t i = 0; i < N(near); i++)
            for (int dirty = 0; dirty < (w ? 2 : 1); dirty++) {
                struct tspec s;
                fresh(g, &s, d, "div-edge");
                s.val[1] = near[i][0]; s.val[2] = near[i][1];
                if (dirty) { s.val[1] |= rnd(g) << 32; s.val[2] |= rnd(g) << 32; }
                emit_spec(g, &s);
            }
        for (int rep = 0; rep < 6; rep++) {             /* x / x with one register: 1, or 0/0 = 0 */
            struct tspec s;
            fresh(g, &s, d, "div-edge");
            s.ops[2] = s.ops[1];
            s.val[1] = s.val[2] = rep == 0 ? 0 : rnd_val(g);
            emit_spec(g, &s);
        }
        if (w)                                          /* 64-bit extremes in a 32-bit divide */
            for (int rep = 0; rep < 8; rep++) {
                struct tspec s;
                fresh(g, &s, d, "div-edge");
                s.val[1] = rep & 1 ? MIN64 : 0xffffffff80000000ULL;
                s.val[2] = rep & 2 ? ~0ULL : 0x00000001ffffffffULL;
                emit_spec(g, &s);
            }
    }
    common_tail(g, d, 220);
}

/* Three register inputs (multiply-add). */
static void plan_three_inputs(struct g *g, const struct a64_insn *d)
{
    for (size_t i = 0; i < N(BV16); i++)
        for (size_t j = 0; j < N(BV16); j++) {
            struct tspec s;
            fresh(g, &s, d, "boundary");
            s.val[1] = BV16[i]; s.val[2] = BV16[j];
            s.val[3] = (i + j) % 3 == 0 ? 0 : (i + j) % 3 == 1 ? ~0ULL : BV16[(i * 5 + j) % N(BV16)];
            emit_spec(g, &s);
        }
    common_tail(g, d, 220);
}

/* One register input and nothing else (bit counting / reversal). */
static void plan_one_input(struct g *g, const struct a64_insn *d)
{
    for (size_t i = 0; i < N(BV); i++) {
        struct tspec s;
        fresh(g, &s, d, "boundary");
        s.val[1] = BV[i];
        emit_spec(g, &s);
    }
    for (int bit = 0; bit < 64; bit++)
        for (int kind = 0; kind < 4; kind++) {
            struct tspec s;
            fresh(g, &s, d, "boundary");
            uint64_t one = 1ULL << bit, low = one - 1;
            s.val[1] = kind == 0 ? one : kind == 1 ? ~one : kind == 2 ? low : ~low;
            emit_spec(g, &s);
        }
    common_tail(g, d, 200);
}

/* Add / subtract with a 12-bit immediate. */
static void plan_addsub_imm(struct g *g, const struct a64_insn *d)
{
    for (size_t i = 0; i < N(BV16); i++)
        for (size_t j = 0; j < N(IMM12); j++)
            for (long sh = 0; sh < 2; sh++) {
                struct tspec s;
                fresh(g, &s, d, "boundary");
                s.val[1] = BV16[i];
                s.ops[2] = IMM12[j]; s.ops[3] = sh;
                emit_spec(g, &s);
            }
    common_tail(g, d, 220);
}

/* Logical with a bitmask immediate: the decoding of the immediate is the
 * interesting part.  "bitmask-edge": for every element size, runs of one
 * bit, of all but one bit and in between, rotations 0, 1 and size-1, and
 * the same again with the ignored high bits of the rotate field set. */
static void plan_log_imm(struct g *g, const struct a64_insn *d)
{
    int is64 = !(d->gen & G_W);
    for (int len = 1; len <= (is64 ? 6 : 5); len++) {
        int esize = 1 << len;
        int ones_list[4] = { 1, 2 > esize - 1 ? 1 : 2, esize / 2, esize - 1 };
        int rot_list[4] = { 0, 1, esize / 2, esize - 1 };
        for (int a = 0; a < 4; a++)
            for (int b = 0; b < 4; b++)
                for (int dirty = 0; dirty < 2; dirty++)
                    for (int rep = 0; rep < 2; rep++) {
                        struct tspec s;
                        fresh(g, &s, d, "bitmask-edge");
                        long immr = rot_list[b];
                        if (dirty) {
                            /* bits of the rotate field at or above the element size do not change the value */
                            long ignored = 0x3f & ~(long)(esize - 1);
                            if (!ignored) continue;             /* 64-bit element: none */
                            long high = (long)rnd(g) & ignored;
                            immr |= high ? high : ignored;
                        }
                        s.ops[2] = len == 6;
                        s.ops[3] = immr;
                        s.ops[4] = (len == 6 ? 0 : (0x3f & ~(2 * esize - 1))) | (ones_list[a] - 1);
                        s.val[1] = rep ? rnd(g) : ~0ULL;
                        emit_spec(g, &s);
                    }
    }
    for (size_t i = 0; i < N(BV16); i++)
        for (int rep = 0; rep < 8; rep++) {
            struct tspec s;
            fresh(g, &s, d, "boundary");
            s.val[1] = BV16[i];
            emit_spec(g, &s);
        }
    common_tail(g, d, 300);
}

/* Move wide: every quarter with boundary immediates. */
static void plan_movw(struct g *g, const struct a64_insn *d)
{
    int w = (d->gen & G_W) != 0;
    for (long hw = 0; hw < (w ? 2 : 4); hw++)
        for (size_t j = 0; j < N(IMM16); j++)
            for (size_t i = 0; i < 6; i++) {
                struct tspec s;
                fresh(g, &s, d, "boundary");
                s.ops[1] = IMM16[j]; s.ops[2] = hw;
                s.val[0] = BV16[(i * 3 + j) % N(BV16)];        /* old value: only the "keep" rows read it */
                emit_spec(g, &s);
            }
    common_tail(g, d, 220);
}

/* Bitfield moves: value x rotate x last-bit, both orders of the two. */
static void plan_bitfield(struct g *g, const struct a64_insn *d)
{
    static const long p64[] = { 0, 1, 7, 31, 32, 33, 62, 63 }, p32[] = { 0, 1, 7, 8, 15, 16, 30, 31 };
    const long *p = (d->gen & G_W) ? p32 : p64;
    for (size_t a = 0; a < 8; a++)
        for (size_t b = 0; b < 8; b++)
            for (size_t i = 0; i < 6; i++) {
                struct tspec s;
                fresh(g, &s, d, "boundary");
                s.ops[2] = p[a]; s.ops[3] = p[b];
                s.val[1] = i == 0 ? ~0ULL : i == 1 ? 0x5555555555555555ULL : i == 2 ? 0xaaaaaaaaaaaaaaaaULL :
                           i == 3 ? MIN64 | 0x80000000ULL : rnd(g);
                s.val[0] = i % 3 == 0 ? 0 : i % 3 == 1 ? ~0ULL : rnd(g);   /* old value: only the insert rows read it */
                emit_spec(g, &s);
            }
    common_tail(g, d, 300);
}

static void plan_csel(struct g *g, const struct a64_insn *d)
{
    for (size_t i = 0; i < N(BV); i++)
        for (int holds = 0; holds < 2; holds++) {
            struct tspec s;
            fresh(g, &s, d, "boundary");
            s.val[1] = BV[(i * 5 + 1) % N(BV)]; s.val[2] = BV[i];
            s.ops[3] = holds ? 0 : 1;                           /* eq / ne */
            s.flags = 4;                                        /* Z set */
            emit_spec(g, &s);
        }
    common_tail(g, d, 200);
}

static void plan_ccmp(struct g *g, const struct a64_insn *d)
{
    int reg = d->form == &F_CCMP_REG;
    static const long imm5[] = { 0, 1, 2, 15, 16, 30, 31 };
    size_t n2 = reg ? N(BV16) : N(imm5);
    for (size_t i = 0; i < N(BV16); i++)
        for (size_t j = 0; j < n2; j++)
            for (int holds = 0; holds < 2; holds++) {
                struct tspec s;
                fresh(g, &s, d, "boundary");
                s.val[0] = BV16[i];
                if (reg) s.val[1] = BV16[j]; else s.ops[1] = imm5[j];
                s.ops[3] = holds ? 2 : 3;                       /* cs / cc */
                s.flags = (int)(below(g, 16) | 2);              /* C set */
                emit_spec(g, &s);
            }
    /* the small immediates against values just around them, both sizes */
    if (!reg)
        for (long imm = 0; imm < 32; imm++)
            for (int delta = -1; delta <= 1; delta++) {
                struct tspec s;
                fresh(g, &s, d, "boundary");
                s.ops[1] = imm; s.ops[3] = 14;                  /* always */
                s.val[0] = (uint64_t)(imm + delta);
                if (below(g, 2)) s.val[0] = (uint64_t)(-(int64_t)s.val[0]);
                emit_spec(g, &s);
            }
    common_tail(g, d, 200);
}

static void plan_adr(struct g *g, const struct a64_insn *d)
{
    for (size_t i = 0; i < N(ADRIMM); i++)
        for (int rep = 0; rep < 3; rep++) {
            struct tspec s;
            fresh(g, &s, d, "boundary");
            s.ops[1] = ADRIMM[i];
            emit_spec(g, &s);
        }
    for (int rep = 0; rep < 12; rep++) {
        struct tspec s;
        fresh(g, &s, d, "reg31-zr");
        s.ops[0] = 31;
        emit_spec(g, &s);
    }
    special_reg_tests(g, d, 4);
    random_tests(g, d, 400);
}

/* Read the flags: every flag value, several times, in different registers. */
static void plan_mrs(struct g *g, const struct a64_insn *d)
{
    for (int fl = 0; fl < 16; fl++)
        for (int rep = 0; rep < 8; rep++) {
            struct tspec s;
            fresh(g, &s, d, "boundary");
            s.flags = fl;
            emit_spec(g, &s);
        }
    for (int fl = 0; fl < 16; fl++) {
        struct tspec s;
        fresh(g, &s, d, "reg31-zr");
        s.ops[0] = 31; s.flags = fl;
        emit_spec(g, &s);
    }
    special_reg_tests(g, d, 4);
    random_tests(g, d, 100);
}

/* Write the flags: every flag value with clean and dirty other bits. */
static void plan_msr(struct g *g, const struct a64_insn *d)
{
    for (int fl = 0; fl < 16; fl++)
        for (int kind = 0; kind < 4; kind++) {
            struct tspec s;
            fresh(g, &s, d, "boundary");
            uint64_t v = (uint64_t)fl << 28;
            s.val[0] = kind == 0 ? v : kind == 1 ? v | 0xffffffff0fffffffULL : kind == 2 ? v | (rnd(g) & 0xffffffff0fffffffULL)
                                                                              : v | (1ULL << below(g, 28));
            emit_spec(g, &s);
        }
    for (size_t i = 0; i < N(BV); i++) {
        struct tspec s;
        fresh(g, &s, d, "boundary");
        s.val[0] = BV[i];
        emit_spec(g, &s);
    }
    for (int fl = 0; fl < 16; fl++) {           /* msr nzcv, xzr clears the flags whatever they were */
        struct tspec s;
        fresh(g, &s, d, "reg31-zr");
        s.ops[0] = 31; s.flags = fl;
        emit_spec(g, &s);
    }
    special_reg_tests(g, d, 4);
    random_tests(g, d, 200);
}

void hx_arch_generate(struct hx_rng *rng, const char *only, hx_emit_fn emit, void *ctx)
{
    struct g g = { rng, emit, ctx };
    for (size_t i = 0; i < a64_ninsns; i++) {
        const struct a64_insn *d = &a64_insns[i];
        const struct a64_form *f = d->form;
        if (only && strcmp(only, d->mnem)) continue;
        if (f == &F_ADDSUB_SH || f == &F_ADDSUB_EXT || f == &F_ADDSUB_EXT_S || f == &F_RRR ||
            f == &F_LOG_SH || f == &F_EXTR) plan_two_inputs(&g, d);
        else if (f == &F_RRRR) plan_three_inputs(&g, d);
        else if (f == &F_RR) plan_one_input(&g, d);
        else if (f == &F_ADDSUB_IMM || f == &F_ADDSUB_IMM_S) plan_addsub_imm(&g, d);
        else if (f == &F_LOG_IMM || f == &F_LOG_IMM_S) plan_log_imm(&g, d);
        else if (f == &F_MOVW || f == &F_MOVK) plan_movw(&g, d);
        else if (f == &F_BITFIELD || f == &F_BFM) plan_bitfield(&g, d);
        else if (f == &F_CSEL) plan_csel(&g, d);
        else if (f == &F_CCMP_REG || f == &F_CCMP_IMM) plan_ccmp(&g, d);
        else if (f == &F_ADR) plan_adr(&g, d);
        else if (f == &F_MRS) plan_mrs(&g, d);
        else if (f == &F_MSR) plan_msr(&g, d);
    }
}
