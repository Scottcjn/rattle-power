// Copyright 2026 Elyan Labs
// SPDX-License-Identifier: GPL-3.0-or-later
/* Validation of the trampoline itself, before any corpus is trusted.
 *
 *  1. A no-op must leave every captured register unchanged, from random
 *     initial states, with every possible base register.
 *  2. A few instructions with results worked out by hand must give exactly
 *     those results and change nothing else.
 *  3. The fault path: an illegal word and a trap must be reported as
 *     SIGILL / SIGTRAP at the instruction under test, with the register
 *     state at the fault equal to the initial state, even though r1, r2
 *     and r13 hold random values at that moment.
 *  4. The wall-clock limit: a branch-to-self must be reported as a timeout.
 *
 * Items 3 and 4 use three words that are NOT in the instruction table and
 * never appear in a corpus: 0x00000000 (illegal), an unconditional trap,
 * and a branch to itself.
 */
#include "../../common/hx.h"
#include "insn.h"
#include <signal.h>
#include <string.h>

enum { S_CR = 32, S_XER = 33, S_LR = 34, S_CTR = 35, NSLOT = 36 };
static const char *slot_name(int i)
{
    static char b[8];
    static const char *const sp[] = { "cr", "xer", "lr", "ctr" };
    if (i >= 32) return sp[i - 32];
    snprintf(b, sizeof b, "r%d", i);
    return b;
}

static int failures;
static uint32_t next_id = 0;

static void rand_state(struct hx_rng *g, struct hx_state *s)
{
    memset(s, 0, sizeof *s);
    for (int i = 0; i < 32; i++) s->r[i] = hx_rng_u64(g);
    s->r[S_CR] = hx_rng_u64(g) & 0xffffffffULL;
    s->r[S_XER] = hx_rng_u64(g) & 0xe00cff7fULL;
    s->r[S_LR] = hx_rng_u64(g);
    s->r[S_CTR] = hx_rng_u64(g);
}

static void run(struct hx_test *t, struct hx_result *r, FILE *trace)
{
    t->id = next_id++;
    t->cls = "selftest";
    hx_iso_run(t, r);
    if (trace) hx_trace_test(trace, t, r);
}

/* Compare out against expected; report every differing slot. */
static int same_state(FILE *log, const char *what, const struct hx_state *exp, const struct hx_state *got)
{
    int bad = 0;
    for (int i = 0; i < NSLOT; i++)
        if (exp->r[i] != got->r[i]) {
            fprintf(log, "  FAIL %s: %s expected 0x%016llx got 0x%016llx\n", what, slot_name(i),
                    (unsigned long long)exp->r[i], (unsigned long long)got->r[i]);
            bad = 1;
        }
    return bad;
}

static void set_insn(struct hx_test *t, const char *mnem, long a, long b, long c, long d)
{
    const struct ppc_insn *def = ppc_find(mnem);
    long ops[5] = { a, b, c, d, 0 };
    ppc_encode(def, ops, &t->insn);
    ppc_render(def, ops, t->text, sizeof t->text, t->ops_json, sizeof t->ops_json);
    t->mnem = def->mnem;
}

static void known(struct hx_rng *g, FILE *log, FILE *trace, const char *what, struct hx_test *t,
                  void (*expect)(struct hx_state *s))
{
    struct hx_result r;
    run(t, &r, trace);
    struct hx_state exp = r.in;
    expect(&exp);
    (void)g;
    if (r.outcome != HX_OK) {
        fprintf(log, "  FAIL %s: outcome %d\n", what, (int)r.outcome);
        failures++;
    } else if (same_state(log, what, &exp, &r.out)) {
        failures++;
    } else {
        fprintf(log, "  ok   %-28s word 0x%08x  (%s)\n", t->text, t->insn, what);
    }
}

static void exp_add(struct hx_state *s)   { s->r[3] = 0x3333; }
static void exp_addc(struct hx_state *s)  { s->r[3] = 0; s->r[S_XER] = 0x20040000ULL; }
static void exp_cmp(struct hx_state *s)   { s->r[S_CR] = 0x00000008ULL; }
static void exp_mflr(struct hx_state *s)  { s->r[3] = 0x123456789abcdef0ULL; }
static void exp_mtctr(struct hx_state *s) { s->r[S_CTR] = 0x0fedcba987654321ULL; }
static void exp_li(struct hx_state *s)    { s->r[3] = 0xfffffffffffffffbULL; }
static void exp_subf(struct hx_state *s)  { s->r[3] = 0xffffffffffffffffULL; }
static void exp_addo(struct hx_state *s)  { s->r[3] = 0x8000000000000000ULL; s->r[S_XER] = 0xc0000000ULL; s->r[S_CR] = 0x90000000ULL; }

int hx_arch_selftest(struct hx_rng *g, FILE *log, FILE *trace)
{
    struct hx_test t;
    struct hx_result r;

    fprintf(log, "[1] no-op (ori r0,r0,0) leaves all 36 captured registers unchanged\n");
    int nop_runs = 0, nop_bad = 0;
    for (int round = 0; round < 8; round++)
        for (int base = 1; base <= 31; base++) {
            memset(&t, 0, sizeof t);
            rand_state(g, &t.in);
            if (round == 0) t.in.r[S_XER] = 0xe00cff7fULL;      /* every XER bit that holds a value */
            if (round == 1) t.in.r[S_XER] = 0;
            if (round == 2) t.in.r[S_CR] = 0xffffffffULL;
            set_insn(&t, "ori", 0, 0, 0, 0);
            t.base = base;
            run(&t, &r, trace);
            nop_runs++;
            if (r.outcome != HX_OK) { fprintf(log, "  FAIL nop base r%d: outcome %d\n", base, (int)r.outcome); nop_bad++; }
            else if (same_state(log, "nop", &r.in, &r.out)) nop_bad++;
        }
    fprintf(log, "  %d runs (8 random states x base r1..r31), %d bad\n", nop_runs, nop_bad);
    failures += nop_bad;

    fprintf(log, "[2] hand-checked results (all other registers must be unchanged)\n");
#define FRESH(basereg) do { memset(&t, 0, sizeof t); rand_state(g, &t.in); t.base = (basereg); } while (0)
    FRESH(31); set_insn(&t, "add", 3, 4, 5, 0); t.in.r[4] = 0x1111; t.in.r[5] = 0x2222;
    known(g, log, trace, "0x1111+0x2222=0x3333", &t, exp_add);
    FRESH(30); set_insn(&t, "addc", 3, 4, 5, 0); t.in.r[4] = ~0ULL; t.in.r[5] = 1; t.in.r[S_XER] = 0;
    known(g, log, trace, "-1+1=0, CA=CA32=1", &t, exp_addc);
    FRESH(29); set_insn(&t, "cmp", 7, 1, 4, 5); t.in.r[4] = 1; t.in.r[5] = 2; t.in.r[S_CR] = 0; t.in.r[S_XER] = 0;
    known(g, log, trace, "1<2 signed: CR7=LT", &t, exp_cmp);
    FRESH(28); set_insn(&t, "mflr", 3, 0, 0, 0); t.in.r[S_LR] = 0x123456789abcdef0ULL;
    known(g, log, trace, "r3=LR", &t, exp_mflr);
    FRESH(27); set_insn(&t, "mtctr", 3, 0, 0, 0); t.in.r[3] = 0x0fedcba987654321ULL;
    known(g, log, trace, "CTR=r3", &t, exp_mtctr);
    FRESH(26); set_insn(&t, "addi", 3, 0, -5, 0); t.in.r[0] = 0x7777777777777777ULL;
    known(g, log, trace, "RA=0 means zero: r3=-5", &t, exp_li);
    FRESH(25); set_insn(&t, "subf", 3, 4, 5, 0); t.in.r[4] = 1; t.in.r[5] = 0;
    known(g, log, trace, "0-1=-1", &t, exp_subf);
    FRESH(24); set_insn(&t, "addo.", 3, 4, 5, 0); t.in.r[4] = 0x7fffffffffffffffULL; t.in.r[5] = 1;
    t.in.r[S_XER] = 0; t.in.r[S_CR] = 0;
    known(g, log, trace, "max+1 overflows: SO OV, CR0=LT|SO", &t, exp_addo);

    fprintf(log, "[3] fault path with random r1/r2/r13\n");
    static const struct { uint32_t word; const char *text; int sig; } faults[] = {
        { 0x00000000u, ".long 0x00000000", SIGILL },
        { 0x7fe00008u, "tw 31,r0,r0", SIGTRAP },
    };
    for (unsigned i = 0; i < 2; i++)
        for (int rep = 0; rep < 4; rep++) {
            FRESH(5 + rep * 7);
            t.insn = faults[i].word; t.mnem = "(selftest)";
            snprintf(t.text, sizeof t.text, "%s", faults[i].text);
            run(&t, &r, trace);
            int ok = r.outcome == HX_FAULT && (int)r.fault.signo == faults[i].sig &&
                     r.fault.pc == r.test_pc && r.fault.have_regs;
            if (ok && same_state(log, "state at fault", &r.in, &r.fault.regs)) ok = 0;
            if (!ok) {
                failures++;
                fprintf(log, "  FAIL %s: outcome %d signo %d pc-test_pc %lld\n", faults[i].text, (int)r.outcome,
                        (int)r.fault.signo, (long long)(r.fault.pc - r.test_pc));
            } else {
                fprintf(log, "  ok   %-18s -> %s si_code %d at the test instruction, state at fault = initial state (base r%d)\n",
                        faults[i].text, hx_signal_name((int)r.fault.signo), (int)(int64_t)r.fault.sig_code, t.base);
            }
        }

    fprintf(log, "[4] wall-clock limit\n");
    FRESH(31);
    t.insn = 0x48000000u; t.mnem = "(selftest)"; t.timeout_s = 1;
    snprintf(t.text, sizeof t.text, "b .");
    run(&t, &r, trace);
    if (r.outcome != HX_TIMEOUT) { failures++; fprintf(log, "  FAIL b .: outcome %d\n", (int)r.outcome); }
    else fprintf(log, "  ok   b .                -> timeout (killed by %s)\n", hx_signal_name(r.kill_signal));

    fprintf(log, "[5] observation only: XER after writing all ones, then a no-op\n");
    FRESH(31);
    set_insn(&t, "ori", 0, 0, 0, 0);
    t.in.r[S_XER] = ~0ULL;
    run(&t, &r, trace);
    if (r.outcome == HX_OK)
        fprintf(log, "  XER written 0xffffffffffffffff reads back 0x%016llx\n", (unsigned long long)r.out.r[S_XER]);
    else { failures++; fprintf(log, "  FAIL outcome %d\n", (int)r.outcome); }
    return failures;
}
