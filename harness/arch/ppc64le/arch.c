// Copyright 2026 Elyan Labs
// SPDX-License-Identifier: GPL-3.0-or-later
/* ppc64le back end: state layout, code generation around the instruction
 * under test, instruction-cache flush, CPU check, fault capture.
 *
 * State slots: 0..31 = GPR0..GPR31, 32 = CR (low 32 bits), 33 = XER,
 * 34 = LR, 35 = CTR.
 *
 * Register use.  The generated code needs exactly one register to hold the
 * address of the block while the instruction under test runs: the "base"
 * register, chosen per test among the registers the instruction does not
 * name (never r0, because r0 as a base in a load/store means "no base").
 * Its value before and after the instruction is the block address and is
 * recorded like every other register.  All other 31 GPRs, including r1
 * (stack), r2 (TOC) and r13 (thread pointer), carry test values:
 *   - the test instructions never touch memory, so r1 needs no valid stack;
 *   - a fault is delivered on the alternate signal stack, and the signal
 *     stub rebuilds r2 and r13 before C code runs;
 *   - no handler is installed for asynchronous signals (the alarm kills).
 */
#define _GNU_SOURCE
#include "../../common/hx.h"
#include "insn.h"
#include <stdio.h>
#include <string.h>
#include <sys/auxv.h>
#include <ucontext.h>
#include <asm/ptrace.h>

const char *const hx_arch_name = "ppc64le";
const char *const hx_arch_isa = "Power ISA 3.0 (POWER9), 64-bit mode, little-endian";
const int hx_arch_ngpr = 32;
const int hx_arch_nspecial = 4;
const char *const hx_arch_special_names[] = { "cr", "xer", "lr", "ctr" };
enum { S_CR = 32, S_XER = 33, S_LR = 34, S_CTR = 35 };

_Static_assert(offsetof(struct hx_block, host_sp) == 0, "layout");
_Static_assert(offsetof(struct hx_block, host_lr) == 8, "layout");
_Static_assert(offsetof(struct hx_block, done) == 16, "layout");
_Static_assert(offsetof(struct hx_block, in) == 32, "layout");
_Static_assert(offsetof(struct hx_block, out) == 32 + 8 * HX_STATE_SLOTS, "layout");
#define OFF_IN(slot)  (32 + 8 * (slot))
#define OFF_OUT(slot) (32 + 8 * HX_STATE_SLOTS + 8 * (slot))

extern uint64_t hx_saved_tp;

/* --- the handful of instructions the surrounding code is made of -------- */
static uint32_t i_ld(int rt, int ra, int d)   { return 58u << 26 | (uint32_t)rt << 21 | (uint32_t)ra << 16 | ((uint32_t)d & 0xfffc); }
static uint32_t i_std(int rs, int ra, int d)  { return 62u << 26 | (uint32_t)rs << 21 | (uint32_t)ra << 16 | ((uint32_t)d & 0xfffc); }
static uint32_t i_li(int rt, int v)           { return 14u << 26 | (uint32_t)rt << 21 | ((uint32_t)v & 0xffff); }
static uint32_t i_mr(int ra, int rs)          { return 31u << 26 | (uint32_t)rs << 21 | (uint32_t)ra << 16 | (uint32_t)rs << 11 | 444u << 1; }
static uint32_t i_mfspr(int rt, int spr)      { return 31u << 26 | (uint32_t)rt << 21 | (uint32_t)(spr & 31) << 16 | (uint32_t)(spr >> 5) << 11 | 339u << 1; }
static uint32_t i_mtspr(int spr, int rs)      { return 31u << 26 | (uint32_t)rs << 21 | (uint32_t)(spr & 31) << 16 | (uint32_t)(spr >> 5) << 11 | 467u << 1; }
static uint32_t i_mfcr(int rt)                { return 31u << 26 | (uint32_t)rt << 21 | 19u << 1; }
static uint32_t i_mtcr(int rs)                { return 31u << 26 | (uint32_t)rs << 21 | 0xffu << 12 | 144u << 1; }
static uint32_t i_blr(void)                   { return 19u << 26 | 20u << 21 | 16u << 1; }
enum { SPR_XER = 1, SPR_LR = 8, SPR_CTR = 9 };

size_t hx_arch_build(const struct hx_test *t, void *code, size_t cap,
                     const struct hx_block *blk, size_t *test_off)
{
    uint32_t w[128];
    size_t n = 0;
    int b = t->base;
    (void)blk;
    if (b < 1 || b > 31) return 0;

    /* Entry: r4 = block, LR = return address into hx_arch_enter. */
    w[n++] = i_mr(b, 4);
    w[n++] = i_mfspr(0, SPR_LR);
    w[n++] = i_std(0, b, 8);                    /* blk->host_lr */
    /* Special registers first, through r0. */
    w[n++] = i_ld(0, b, OFF_IN(S_XER));
    w[n++] = i_mtspr(SPR_XER, 0);
    w[n++] = i_ld(0, b, OFF_IN(S_LR));
    w[n++] = i_mtspr(SPR_LR, 0);
    w[n++] = i_ld(0, b, OFF_IN(S_CTR));
    w[n++] = i_mtspr(SPR_CTR, 0);
    w[n++] = i_ld(0, b, OFF_IN(S_CR));
    w[n++] = i_mtcr(0);
    /* Every GPR except the base. */
    for (int r = 0; r < 32; r++)
        if (r != b) w[n++] = i_ld(r, b, OFF_IN(r));

    *test_off = n * 4;
    w[n++] = t->insn;

    /* Store every GPR (the base too: it must still be the block address). */
    for (int r = 0; r < 32; r++)
        w[n++] = i_std(r, b, OFF_OUT(r));
    w[n++] = i_mfcr(0);
    w[n++] = i_std(0, b, OFF_OUT(S_CR));
    w[n++] = i_mfspr(0, SPR_XER);
    w[n++] = i_std(0, b, OFF_OUT(S_XER));
    w[n++] = i_mfspr(0, SPR_LR);
    w[n++] = i_std(0, b, OFF_OUT(S_LR));
    w[n++] = i_mfspr(0, SPR_CTR);
    w[n++] = i_std(0, b, OFF_OUT(S_CTR));
    /* Back to the host: link value, stack pointer, completion mark. */
    w[n++] = i_ld(0, b, 8);
    w[n++] = i_mtspr(SPR_LR, 0);
    w[n++] = i_li(0, (int)HX_DONE_MAGIC);
    w[n++] = i_std(0, b, 16);
    w[n++] = i_ld(1, b, 0);                     /* last use of the base: it may be r1 itself */
    w[n++] = i_blr();

    if (n * 4 > cap) return 0;
    memcpy(code, w, n * 4);                     /* host is little-endian, as is the code */
    return n * 4;
}

/* Make freshly written code visible to instruction fetch: for every cache
 * block, push the data-cache copy to memory, then invalidate the
 * instruction-cache copy; finally wait for all of it to take effect.
 * (Power ISA Book II describes this sequence for self-modifying code.) */
void hx_arch_flush_icache(void *p, size_t n)
{
    unsigned long dline = getauxval(AT_DCACHEBSIZE), iline = getauxval(AT_ICACHEBSIZE);
    if (dline == 0 || dline > 128) dline = 16;      /* smaller step is always safe */
    if (iline == 0 || iline > 128) iline = 16;
    uintptr_t start = (uintptr_t)p, end = start + n;
    for (uintptr_t a = start & ~(dline - 1); a < end; a += dline)
        __asm__ volatile("dcbst 0,%0" : : "r"(a) : "memory");
    __asm__ volatile("sync" : : : "memory");
    for (uintptr_t a = start & ~(iline - 1); a < end; a += iline)
        __asm__ volatile("icbi 0,%0" : : "r"(a) : "memory");
    __asm__ volatile("sync; isync" : : : "memory");
    __builtin___clear_cache((char *)start, (char *)end);   /* belt and braces */
}

#ifndef PPC_FEATURE2_ARCH_3_00
#define PPC_FEATURE2_ARCH_3_00 0x00800000
#endif

int hx_arch_check_cpu(char *why, size_t n)
{
    unsigned long h2 = getauxval(AT_HWCAP2);
    if (!(h2 & PPC_FEATURE2_ARCH_3_00)) {
        snprintf(why, n, "AT_HWCAP2=0x%lx lacks the ISA 3.00 bit; the table uses ISA 3.0 instructions", h2);
        return -1;
    }
    return 0;
}

void hx_arch_header_extra(FILE *f)
{
    const char *plat = (const char *)getauxval(AT_PLATFORM);
    const char *base = (const char *)getauxval(AT_BASE_PLATFORM);
    fprintf(f, ",\"auxv\":{\"platform\":\"%s\",\"base_platform\":\"%s\",\"hwcap\":\"0x%lx\",\"hwcap2\":\"0x%lx\","
               "\"dcache_block\":%lu,\"icache_block\":%lu}",
            plat ? plat : "", base ? base : "", getauxval(AT_HWCAP), getauxval(AT_HWCAP2),
            getauxval(AT_DCACHEBSIZE), getauxval(AT_ICACHEBSIZE));
}

void hx_arch_sig_prepare(void)
{
    register uint64_t tp __asm__("r13");      /* the ABI's thread pointer */
    hx_saved_tp = tp;
}

void hx_arch_sig_capture(void *ucv, struct hx_fault *f)
{
    ucontext_t *uc = ucv;
    const unsigned long *g = (const unsigned long *)uc->uc_mcontext.gp_regs;
    for (int i = 0; i < 32; i++) f->regs.r[i] = g[PT_R0 + i];
    f->regs.r[S_CR] = g[PT_CCR];
    f->regs.r[S_XER] = g[PT_XER];
    f->regs.r[S_LR] = g[PT_LNK];
    f->regs.r[S_CTR] = g[PT_CTR];
    f->pc = g[PT_NIP];
    f->have_regs = 1;
}
