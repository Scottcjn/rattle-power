// Copyright 2026 Elyan Labs
// SPDX-License-Identifier: GPL-3.0-or-later
/* Validation of the trampoline itself, before any corpus is trusted.
 *
 *  1. A no-op must leave every captured register unchanged, from random
 *     initial states, with every possible base register (X0..X30).
 *  2. A few instructions with results worked out by hand must give exactly
 *     those results and change nothing else.
 *  3. The fault path: an undefined word and a breakpoint must be reported
 *     as SIGILL / SIGTRAP at the instruction under test, with the register
 *     state at the fault equal to the initial state, even though SP, X18,
 *     X29 and X30 hold random values at that moment.
 *  4. The wall-clock limit: a branch-to-self must be reported as a timeout.
 *
 * Items 1, 3 and 4 use four words that are NOT in the instruction table
 * and never appear in a corpus: the no-operation hint, 0x00000000
 * (permanently undefined), a breakpoint, and a branch to itself.
 */
#include "../../common/hx.h"
#include "insn.h"
#include <signal.h>
#include <string.h>

enum { S_SP = 31, S_NZCV = 32, NSLOT = 33 };
#define FLAG_N 0x80000000ULL
#define FLAG_Z 0x40000000ULL
#define FLAG_C 0x20000000ULL
#define FLAG_V 0x10000000ULL

static const char *slot_name(int i)
{
    static char b[8];
    if (i == S_SP) return "sp";
    if (i == S_NZCV) return "nzcv";
    snprintf(b, sizeof b, "x%d", i);
    return b;
}

static int failures;
static uint32_t next_id = 0;

static void rand_state(struct hx_rng *g, struct hx_state *s)
{
    memset(s, 0, sizeof *s);
    for (int i = 0; i < 32; i++) s->r[i] = hx_rng_u64(g);      /* X0..X30 and SP */
    s->r[S_NZCV] = hx_rng_u64(g) & 0xf0000000ULL;
}

static void run(struct hx_test *t, struct hx_result *r, FILE *trace)
{
    t->id = next_id++;
    t->cls = "selftest";
    hx_iso_run(t, r);
    if (trace) hx_trace_test(trace, t, r);
}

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

static void set_insn(struct hx_test *t, const char *mnem, long a, long b, long c, long d, long e)
{
    const struct a64_insn *def = a64_find(mnem);
    long ops[A64_MAXF] = { a, b, c, d, e, 0 };
    if (!def || a64_encode(def, ops, &t->insn)) { t->insn = 0; t->mnem = "(bad selftest row)"; return; }
    a64_render(def, ops, t->text, sizeof t->text, t->ops_json, sizeof t->ops_json);
    t->mnem = def->mnem;
}

static uint64_t g_test_pc;      /* for the PC-relative expectation */

static void known(FILE *log, FILE *trace, const char *what, struct hx_test *t,
                  void (*expect)(struct hx_state *s))
{
    struct hx_result r;
    run(t, &r, trace);
    struct hx_state exp = r.in;
    g_test_pc = r.test_pc;
    expect(&exp);
    if (r.outcome != HX_OK) {
        fprintf(log, "  FAIL %s: outcome %d\n", what, (int)r.outcome);
        failures++;
    } else if (same_state(log, what, &exp, &r.out)) {
        failures++;
    } else {
        fprintf(log, "  ok   %-28s word 0x%08x  (%s)\n", t->text, t->insn, what);
    }
}

static void exp_add(struct hx_state *s)    { s->r[3] = 0x3333; }
static void exp_adds(struct hx_state *s)   { s->r[3] = 0x8000000000000000ULL; s->r[S_NZCV] = FLAG_N | FLAG_V; }
static void exp_subsw(struct hx_state *s)  { s->r[3] = 0x00000000ffffffffULL; s->r[S_NZCV] = FLAG_N; }
static void exp_addsp(struct hx_state *s)  { s->r[S_SP] = 0x1010; }
static void exp_orrzr(struct hx_state *s)  { s->r[3] = 0x0123456789abcdefULL; }
static void exp_udiv0(struct hx_state *s)  { s->r[3] = 0; }
static void exp_mrs(struct hx_state *s)    { s->r[3] = FLAG_Z | FLAG_C; }
static void exp_msr(struct hx_state *s)    { s->r[S_NZCV] = FLAG_N | FLAG_V; }
static void exp_adr(struct hx_state *s)    { s->r[3] = g_test_pc + 8; }
static void exp_movkw(struct hx_state *s)  { s->r[3] = 0x00000000beef5678ULL; }
static void exp_nothing(struct hx_state *s) { (void)s; }

int hx_arch_selftest(struct hx_rng *g, FILE *log, FILE *trace)
{
    struct hx_test t;
    struct hx_result r;

    fprintf(log, "[1] no-op (nop) leaves all 33 captured registers unchanged\n");
    int nop_runs = 0, nop_bad = 0;
    for (int round = 0; round < 8; round++)
        for (int base = 0; base <= 30; base++) {
            memset(&t, 0, sizeof t);
            rand_state(g, &t.in);
            if (round == 0) t.in.r[S_NZCV] = 0xf0000000ULL;
            if (round == 1) t.in.r[S_NZCV] = 0;
            if (round == 2) t.in.r[S_SP] = 0xffffffffffffffffULL;   /* unaligned, non-canonical */
            if (round == 3) t.in.r[S_SP] = 0;
            if (round == 4) t.in.r[S_SP] = 0x0000000000001001ULL;   /* odd */
            t.insn = 0xd503201fu; t.mnem = "(selftest)";
            snprintf(t.text, sizeof t.text, "nop");
            t.base = base;
            run(&t, &r, trace);
            nop_runs++;
            if (r.outcome != HX_OK) { fprintf(log, "  FAIL nop base x%d: outcome %d\n", base, (int)r.outcome); nop_bad++; }
            else if (same_state(log, "nop", &r.in, &r.out)) nop_bad++;
        }
    fprintf(log, "  %d runs (8 states x base x0..x30; flags all set / all clear; SP all ones, zero, odd, random), %d bad\n", nop_runs, nop_bad);
    failures += nop_bad;

    fprintf(log, "[2] hand-checked results (all other registers must be unchanged)\n");
#define FRESH(basereg) do { memset(&t, 0, sizeof t); rand_state(g, &t.in); t.base = (basereg); } while (0)
    FRESH(30); set_insn(&t, "add_sh_x", 3, 4, 5, 0, 0); t.in.r[4] = 0x1111; t.in.r[5] = 0x2222;
    known(log, trace, "0x1111+0x2222=0x3333, flags untouched", &t, exp_add);
    FRESH(29); set_insn(&t, "adds_sh_x", 3, 4, 5, 0, 0); t.in.r[4] = 0x7fffffffffffffffULL; t.in.r[5] = 1;
    known(log, trace, "max+1: N and V", &t, exp_adds);
    FRESH(18); set_insn(&t, "subs_sh_w", 3, 4, 5, 0, 0); t.in.r[4] = 0xaaaaaaaa00000000ULL; t.in.r[5] = 0x5555555500000001ULL;
    known(log, trace, "W: 0-1 = 0xffffffff, borrow so C=0, N=1, upper half cleared", &t, exp_subsw);
    FRESH(0); set_insn(&t, "add_imm_x", 31, 31, 16, 0, 0); t.in.r[S_SP] = 0x1000;
    known(log, trace, "register 31 = SP: SP+16", &t, exp_addsp);
    FRESH(1); set_insn(&t, "orr_sh_x", 3, 31, 4, 0, 0); t.in.r[4] = 0x0123456789abcdefULL; t.in.r[S_SP] = ~0ULL;
    known(log, trace, "register 31 = zero: 0|x4, SP ignored", &t, exp_orrzr);
    FRESH(2); set_insn(&t, "orr_sh_x", 31, 4, 5, 0, 0);
    known(log, trace, "write to the zero register changes nothing", &t, exp_nothing);
    FRESH(17); set_insn(&t, "udiv_x", 3, 4, 5, 0, 0); t.in.r[4] = 0x1234; t.in.r[5] = 0;
    known(log, trace, "divide by zero gives 0, no trap", &t, exp_udiv0);
    FRESH(16); set_insn(&t, "mrs_nzcv", 3, 0, 0, 0, 0); t.in.r[S_NZCV] = FLAG_Z | FLAG_C;
    known(log, trace, "x3 = flags (Z and C)", &t, exp_mrs);
    FRESH(15); set_insn(&t, "msr_nzcv", 3, 0, 0, 0, 0); t.in.r[3] = 0xffffffff9fffffffULL;
    known(log, trace, "flags = x3 bits 31:28 (N and V), other bits ignored", &t, exp_msr);
    FRESH(14); set_insn(&t, "adr", 3, 8, 0, 0, 0); t.pcrel_gpr = 1u << 3;
    known(log, trace, "x3 = address of the instruction + 8", &t, exp_adr);
    FRESH(13); set_insn(&t, "movk_w", 3, 0xbeef, 1, 0, 0); t.in.r[3] = 0xffffffff12345678ULL;
    known(log, trace, "W: keep low 16 bits, insert, clear upper half", &t, exp_movkw);

    fprintf(log, "[3] fault path with random SP, x18, x29, x30\n");
    static const struct { uint32_t word; const char *text; int sig; } faults[] = {
        { 0x00000000u, ".inst 0x00000000", SIGILL },
        { 0xd4200000u, "brk #0x0", SIGTRAP },
    };
    for (unsigned i = 0; i < 2; i++)
        for (int rep = 0; rep < 5; rep++) {
            static const int bases[] = { 5, 12, 19, 30, 0 };
            FRESH(bases[rep]);
            if (rep == 3) t.in.r[S_SP] |= 0xf;          /* unaligned SP at the fault */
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
                fprintf(log, "  ok   %-18s -> %s si_code %d at the test instruction, state at fault = initial state (base x%d)\n",
                        faults[i].text, hx_signal_name((int)r.fault.signo), (int)(int64_t)r.fault.sig_code, t.base);
            }
        }

    fprintf(log, "[4] wall-clock limit\n");
    FRESH(30);
    t.insn = 0x14000000u; t.mnem = "(selftest)"; t.timeout_s = 1;
    snprintf(t.text, sizeof t.text, "b .");
    run(&t, &r, trace);
    if (r.outcome != HX_TIMEOUT) { failures++; fprintf(log, "  FAIL b .: outcome %d\n", (int)r.outcome); }
    else fprintf(log, "  ok   b .                -> timeout (killed by %s)\n", hx_signal_name(r.kill_signal));

    fprintf(log, "[5] observation only: flags register after writing all ones\n");
    FRESH(30);
    set_insn(&t, "msr_nzcv", 3, 0, 0, 0, 0);
    t.in.r[3] = ~0ULL;
    run(&t, &r, trace);
    if (r.outcome == HX_OK)
        fprintf(log, "  NZCV written 0xffffffffffffffff reads back 0x%016llx\n", (unsigned long long)r.out.r[S_NZCV]);
    else { failures++; fprintf(log, "  FAIL outcome %d\n", (int)r.outcome); }
    return failures;
}
