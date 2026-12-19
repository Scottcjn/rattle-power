// Copyright 2026 Elyan Labs
// SPDX-License-Identifier: GPL-3.0-or-later
/* aarch64 (Linux) back end: state layout, code generation around the
 * instruction under test, instruction-cache flush, CPU identification,
 * fault capture.
 *
 * State slots: 0..30 = X0..X30, 31 = SP, 32 = NZCV (the four flags in bits
 * 31:28, the form in which the flags are read and written as a register).
 *
 * Register use.  The generated code needs one register to hold the address
 * of the block while the instruction under test runs: the "base" register,
 * chosen per test among X0..X30, never a register the instruction names.
 * Its value before and after is the block address and is recorded like
 * every other register.  SP is never the base.  All other registers,
 * including SP, X18 (platform register in the procedure-call standard; an
 * ordinary register for Linux user programs), X29 (frame pointer) and X30
 * (link register), carry test values:
 *   - the test instructions never touch memory, so SP needs neither a
 *     valid stack nor 16-byte alignment (alignment is only checked when SP
 *     is the base of a memory access, which the generated code never does);
 *   - a fault is delivered on the alternate signal stack, and on Linux the
 *     thread pointer lives in a system register, not in a general one, so
 *     the handler needs nothing from the interrupted register state;
 *   - no handler is installed for asynchronous signals (the alarm kills).
 */
#define _GNU_SOURCE
#include "../../common/hx.h"
#include "insn.h"
#include <stdio.h>
#include <string.h>
#include <signal.h>
#include <sys/auxv.h>
#include <ucontext.h>

const char *const hx_arch_name = "aarch64";
const char *const hx_arch_isa = "A64 (Armv8-A base integer instructions), AArch64 user mode, little-endian";
const int hx_arch_ngpr = 32;
const int hx_arch_nspecial = 1;
const char *const hx_arch_special_names[] = { "nzcv" };
enum { S_SP = 31, S_NZCV = 32 };

_Static_assert(offsetof(struct hx_block, host_sp) == 0, "layout");
_Static_assert(offsetof(struct hx_block, host_lr) == 8, "layout");
_Static_assert(offsetof(struct hx_block, done) == 16, "layout");
_Static_assert(offsetof(struct hx_block, in) == 32, "layout");
_Static_assert(offsetof(struct hx_block, out) == 32 + 8 * HX_STATE_SLOTS, "layout");
#define OFF_IN(slot)  (32 + 8 * (slot))
#define OFF_OUT(slot) (32 + 8 * HX_STATE_SLOTS + 8 * (slot))

/* --- the handful of instructions the surrounding code is made of -------- */
static uint32_t i_ldr(int rt, int rn, int off)  { return 0xf9400000u | (uint32_t)(off / 8) << 10 | (uint32_t)rn << 5 | (uint32_t)rt; }
static uint32_t i_str(int rt, int rn, int off)  { return 0xf9000000u | (uint32_t)(off / 8) << 10 | (uint32_t)rn << 5 | (uint32_t)rt; }
static uint32_t i_mov(int rd, int rm)           { return 0xaa0003e0u | (uint32_t)rm << 16 | (uint32_t)rd; }   /* neither may be 31 */
static uint32_t i_mov_to_sp(int rn)             { return 0x9100001fu | (uint32_t)rn << 5; }
static uint32_t i_mov_from_sp(int rd)           { return 0x910003e0u | (uint32_t)rd; }
static uint32_t i_msr_nzcv(int rt)              { return 0xd51b4200u | (uint32_t)rt; }
static uint32_t i_mrs_nzcv(int rt)              { return 0xd53b4200u | (uint32_t)rt; }
static uint32_t i_movz(int rd, unsigned v)      { return 0xd2800000u | (uint32_t)v << 5 | (uint32_t)rd; }
static uint32_t i_ret(void)                     { return 0xd65f03c0u; }

size_t hx_arch_build(const struct hx_test *t, void *code, size_t cap,
                     const struct hx_block *blk, size_t *test_off)
{
    uint32_t w[128];
    size_t n = 0;
    int b = t->base;
    (void)blk;
    if (b < 0 || b > 30) return 0;
    int tmp = b == 0 ? 1 : 0;                   /* scratch outside the test window; never the base, never X30 */

    /* Entry: X1 = block, X30 = return address into hx_arch_enter. */
    w[n++] = i_str(30, 1, 8);                   /* blk->host_lr, before X30 can become the base */
    w[n++] = i_mov(b, 1);
    /* Flags and stack pointer first, through the scratch register. */
    w[n++] = i_ldr(tmp, b, OFF_IN(S_NZCV));
    w[n++] = i_msr_nzcv(tmp);
    w[n++] = i_ldr(tmp, b, OFF_IN(S_SP));
    w[n++] = i_mov_to_sp(tmp);
    /* Every general register except the base. */
    for (int r = 0; r <= 30; r++)
        if (r != b) w[n++] = i_ldr(r, b, OFF_IN(r));

    *test_off = n * 4;
    w[n++] = t->insn;

    /* Store every general register (the base too: it must still be the
     * block address), then SP and the flags through the scratch register.
     * None of these instructions changes the flags. */
    for (int r = 0; r <= 30; r++)
        w[n++] = i_str(r, b, OFF_OUT(r));
    w[n++] = i_mov_from_sp(tmp);
    w[n++] = i_str(tmp, b, OFF_OUT(S_SP));
    w[n++] = i_mrs_nzcv(tmp);
    w[n++] = i_str(tmp, b, OFF_OUT(S_NZCV));
    /* Back to the host: completion mark, stack pointer, return address. */
    w[n++] = i_movz(tmp, (unsigned)HX_DONE_MAGIC);
    w[n++] = i_str(tmp, b, 16);
    w[n++] = i_ldr(tmp, b, 0);
    w[n++] = i_mov_to_sp(tmp);
    w[n++] = i_ldr(30, b, 8);                   /* last use of the base: it may be X30 itself */
    w[n++] = i_ret();

    if (n * 4 > cap) return 0;
    memcpy(code, w, n * 4);                     /* host is little-endian, as is the code */
    return n * 4;
}

void hx_arch_flush_icache(void *p, size_t n)
{
    __builtin___clear_cache((char *)p, (char *)p + n);
}

int hx_arch_check_cpu(char *why, size_t n)
{
    /* The table uses only instructions every AArch64 processor has. */
    (void)why; (void)n;
    return 0;
}

static void file_line(const char *path, char *out, size_t n)
{
    out[0] = 0;
    FILE *f = fopen(path, "r");
    if (!f) return;
    if (fgets(out, (int)n, f)) out[strcspn(out, "\n")] = 0; else out[0] = 0;
    fclose(f);
}

static void json_text(FILE *f, const char *s)
{
    fputc('"', f);
    for (; *s; s++) {
        unsigned char c = (unsigned char)*s;
        if (c == '"' || c == '\\') { fputc('\\', f); fputc(c, f); }
        else if (c >= 0x20) fputc(c, f);
    }
    fputc('"', f);
}

/* Extra header members: the main ID register of every online CPU as the
 * kernel exposes it, the hardware capability words, what the firmware
 * tables say the machine is (this is where a hypervisor shows), and the
 * register rules of this back end. */
void hx_arch_header_extra(FILE *f)
{
    char buf[256], path[128];
    fputs(",\"midr_el1\":[", f);
    int first = 1;
    for (int cpu = 0; cpu < 256; cpu++) {
        snprintf(path, sizeof path, "/sys/devices/system/cpu/cpu%d/regs/identification/midr_el1", cpu);
        file_line(path, buf, sizeof buf);
        if (!buf[0]) { if (cpu) break; else continue; }
        if (!first) fputc(',', f);
        first = 0;
        json_text(f, buf);
    }
    fprintf(f, "],\"auxv\":{\"hwcap\":\"0x%lx\",\"hwcap2\":\"0x%lx\"}", getauxval(AT_HWCAP), getauxval(AT_HWCAP2));
    fputs(",\"dmi\":{\"sys_vendor\":", f);
    file_line("/sys/class/dmi/id/sys_vendor", buf, sizeof buf);
    json_text(f, buf);
    fputs(",\"product_name\":", f);
    file_line("/sys/class/dmi/id/product_name", buf, sizeof buf);
    json_text(f, buf);
    fputs("}", f);
    fputs(",\"registers\":{\"gpr\":\"slots 0..30 = X0..X30, slot 31 = SP\",\"nzcv\":\"flags N Z C V in bits 31:28\","
          "\"base\":\"one of X0..X30 per test, never named by the instruction, holds block_addr\","
          "\"sp\":\"any 64-bit value; never the base; no alignment restriction because no test accesses memory\","
          "\"excluded\":\"none on Linux\","
          "\"pcrel\":\"registers listed in a record's pcrel member hold (value - address of the instruction under test) in out\"}", f);
}

/* Signal entry.  On Linux/aarch64 C code needs nothing from the general
 * registers of the interrupted code (the stack is the alternate stack, the
 * thread pointer is in a system register), so no assembly stub is needed. */
void hx_sig_c(int signo, siginfo_t *si, void *uc);
void hx_arch_sig_stub(int signo, void *si, void *uc)
{
    hx_sig_c(signo, si, uc);
}

void hx_arch_sig_prepare(void) { }

void hx_arch_sig_capture(void *ucv, struct hx_fault *f)
{
    ucontext_t *uc = ucv;
    for (int i = 0; i <= 30; i++) f->regs.r[i] = uc->uc_mcontext.regs[i];
    f->regs.r[S_SP] = uc->uc_mcontext.sp;
    f->regs.r[S_NZCV] = uc->uc_mcontext.pstate & 0xf0000000ULL;
    f->pc = uc->uc_mcontext.pc;
    f->have_regs = 1;
}
