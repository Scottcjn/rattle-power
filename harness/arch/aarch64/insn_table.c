// Copyright 2026 Elyan Labs
// SPDX-License-Identifier: GPL-3.0-or-later
/* aarch64 instruction table for the first milestone: user-mode A64 integer
 * instructions without memory access or branches.
 *
 * Everything the encoder knows about an instruction is in this table: row
 * name, form (field list) and the constant bits.  The 64-bit (X) and 32-bit
 * (W) forms are separate rows.  The table is cross-checked both ways
 * against GNU binutils by tools/xcheck_aarch64.py.
 */
#include "insn.h"
#include <stdio.h>
#include <string.h>

#define RD  0
#define RN  5
#define RA  10
#define RM  16

const struct a64_form F_ADDSUB_IMM = { "addsub-imm", {
    { "rd", K_RD_SP, RD, 5 }, { "rn", K_RN_SP, RN, 5 }, { "imm12", K_IMM12, 10, 12 }, { "sh", K_SH, 22, 1 } } };
const struct a64_form F_ADDSUB_IMM_S = { "addsub-imm-flags", {
    { "rd", K_RD, RD, 5 }, { "rn", K_RN_SP, RN, 5 }, { "imm12", K_IMM12, 10, 12 }, { "sh", K_SH, 22, 1 } } };
const struct a64_form F_ADDSUB_SH = { "addsub-shifted", {
    { "rd", K_RD, RD, 5 }, { "rn", K_RN, RN, 5 }, { "rm", K_RM, RM, 5 }, { "shift", K_SHIFT, 22, 2 }, { "imm6", K_IMM6, 10, 6 } } };
const struct a64_form F_ADDSUB_EXT = { "addsub-extended", {
    { "rd", K_RD_SP, RD, 5 }, { "rn", K_RN_SP, RN, 5 }, { "rm", K_RM, RM, 5 }, { "option", K_OPTION, 13, 3 }, { "imm3", K_IMM3, 10, 3 } } };
const struct a64_form F_ADDSUB_EXT_S = { "addsub-extended-flags", {
    { "rd", K_RD, RD, 5 }, { "rn", K_RN_SP, RN, 5 }, { "rm", K_RM, RM, 5 }, { "option", K_OPTION, 13, 3 }, { "imm3", K_IMM3, 10, 3 } } };
const struct a64_form F_RRR = { "rd-rn-rm", {
    { "rd", K_RD, RD, 5 }, { "rn", K_RN, RN, 5 }, { "rm", K_RM, RM, 5 } } };
const struct a64_form F_RRRR = { "rd-rn-rm-ra", {
    { "rd", K_RD, RD, 5 }, { "rn", K_RN, RN, 5 }, { "rm", K_RM, RM, 5 }, { "ra", K_RA, RA, 5 } } };
const struct a64_form F_LOG_SH = { "logical-shifted", {
    { "rd", K_RD, RD, 5 }, { "rn", K_RN, RN, 5 }, { "rm", K_RM, RM, 5 }, { "shift", K_SHIFT, 22, 2 }, { "imm6", K_IMM6, 10, 6 } } };
const struct a64_form F_LOG_IMM = { "logical-imm", {
    { "rd", K_RD_SP, RD, 5 }, { "rn", K_RN, RN, 5 }, { "n", K_N, 22, 1 }, { "immr", K_IMMR, 16, 6 }, { "imms", K_IMMS, 10, 6 } } };
const struct a64_form F_LOG_IMM_S = { "logical-imm-flags", {
    { "rd", K_RD, RD, 5 }, { "rn", K_RN, RN, 5 }, { "n", K_N, 22, 1 }, { "immr", K_IMMR, 16, 6 }, { "imms", K_IMMS, 10, 6 } } };
const struct a64_form F_MOVW = { "move-wide", {
    { "rd", K_RD, RD, 5 }, { "imm16", K_IMM16, 5, 16 }, { "hw", K_HW, 21, 2 } } };
const struct a64_form F_MOVK = { "move-wide-keep", {
    { "rd", K_RDIO, RD, 5 }, { "imm16", K_IMM16, 5, 16 }, { "hw", K_HW, 21, 2 } } };
const struct a64_form F_BITFIELD = { "bitfield", {
    { "rd", K_RD, RD, 5 }, { "rn", K_RN, RN, 5 }, { "immr", K_IMMR, 16, 6 }, { "imms", K_IMMS, 10, 6 } } };
const struct a64_form F_BFM = { "bitfield-insert", {
    { "rd", K_RDIO, RD, 5 }, { "rn", K_RN, RN, 5 }, { "immr", K_IMMR, 16, 6 }, { "imms", K_IMMS, 10, 6 } } };
const struct a64_form F_EXTR = { "extract", {
    { "rd", K_RD, RD, 5 }, { "rn", K_RN, RN, 5 }, { "rm", K_RM, RM, 5 }, { "imms", K_IMMS, 10, 6 } } };
const struct a64_form F_RR = { "rd-rn", {
    { "rd", K_RD, RD, 5 }, { "rn", K_RN, RN, 5 } } };
const struct a64_form F_CSEL = { "cond-select", {
    { "rd", K_RD, RD, 5 }, { "rn", K_RN, RN, 5 }, { "rm", K_RM, RM, 5 }, { "cond", K_COND, 12, 4 } } };
const struct a64_form F_CCMP_REG = { "cond-compare-reg", {
    { "rn", K_RN, RN, 5 }, { "rm", K_RM, RM, 5 }, { "nzcv", K_NZCV, 0, 4 }, { "cond", K_COND, 12, 4 } } };
const struct a64_form F_CCMP_IMM = { "cond-compare-imm", {
    { "rn", K_RN, RN, 5 }, { "imm5", K_IMM5, 16, 5 }, { "nzcv", K_NZCV, 0, 4 }, { "cond", K_COND, 12, 4 } } };
const struct a64_form F_ADR = { "pc-relative", {
    { "rd", K_RD, RD, 5 }, { "imm", K_ADR, 0, 21 } } };
const struct a64_form F_MRS = { "from-flags", { { "rt", K_RD, 0, 5 } } };
const struct a64_form F_MSR = { "to-flags", { { "rt", K_RN, 0, 5 } } };

#define SF      0x80000000u
#define OP30    0x40000000u         /* bit 30 */
#define S29     0x20000000u         /* bit 29 */
#define OPC(n)  ((uint32_t)(n) << 29)
#define NBIT    (1u << 22)          /* N of the bitfield / extract group    */
#define NEG21   (1u << 21)          /* "invert Rm" bit of the logical group */

#define ROW(m, raw, form, fixed, gen, src)  { m, raw, &form, fixed, gen, src }
/* X row and W row of one instruction */
#define XW(m, form, fixed, gen, src) \
    ROW(m "_x", m, form, (fixed) | SF, gen, src), \
    ROW(m "_w", m, form, fixed, (gen) | G_W, src)
#define XWN(name, raw, form, fixed, gen, src) \
    ROW(name "_x", raw, form, (fixed) | SF, gen, src), \
    ROW(name "_w", raw, form, fixed, (gen) | G_W, src)

const struct a64_insn a64_insns[] = {
    /* add / subtract, immediate */
    XWN("add_imm",  "add",  F_ADDSUB_IMM,   0x11000000u, 0, "addsub-imm"),
    XWN("adds_imm", "adds", F_ADDSUB_IMM_S, 0x11000000u | S29, G_SETFLAGS, "addsub-imm"),
    XWN("sub_imm",  "sub",  F_ADDSUB_IMM,   0x11000000u | OP30, 0, "addsub-imm"),
    XWN("subs_imm", "subs", F_ADDSUB_IMM_S, 0x11000000u | OP30 | S29, G_SETFLAGS, "addsub-imm"),
    /* add / subtract, shifted register */
    XWN("add_sh",  "add",  F_ADDSUB_SH, 0x0b000000u, 0, "addsub-shifted"),
    XWN("adds_sh", "adds", F_ADDSUB_SH, 0x0b000000u | S29, G_SETFLAGS, "addsub-shifted"),
    XWN("sub_sh",  "sub",  F_ADDSUB_SH, 0x0b000000u | OP30, 0, "addsub-shifted"),
    XWN("subs_sh", "subs", F_ADDSUB_SH, 0x0b000000u | OP30 | S29, G_SETFLAGS, "addsub-shifted"),
    /* add / subtract, extended register */
    XWN("add_ext",  "add",  F_ADDSUB_EXT,   0x0b200000u, 0, "addsub-extended"),
    XWN("adds_ext", "adds", F_ADDSUB_EXT_S, 0x0b200000u | S29, G_SETFLAGS, "addsub-extended"),
    XWN("sub_ext",  "sub",  F_ADDSUB_EXT,   0x0b200000u | OP30, 0, "addsub-extended"),
    XWN("subs_ext", "subs", F_ADDSUB_EXT_S, 0x0b200000u | OP30 | S29, G_SETFLAGS, "addsub-extended"),
    /* add / subtract with carry */
    XW("adc",  F_RRR, 0x1a000000u, G_CARRY_IN, "addsub-carry"),
    XW("adcs", F_RRR, 0x1a000000u | S29, G_CARRY_IN | G_SETFLAGS, "addsub-carry"),
    XW("sbc",  F_RRR, 0x1a000000u | OP30, G_CARRY_IN, "addsub-carry"),
    XW("sbcs", F_RRR, 0x1a000000u | OP30 | S29, G_CARRY_IN | G_SETFLAGS, "addsub-carry"),
    /* multiply */
    XW("madd", F_RRRR, 0x1b000000u, 0, "multiply"),
    XW("msub", F_RRRR, 0x1b008000u, 0, "multiply"),
    ROW("smulh", "smulh", F_RRR, 0x9b407c00u, 0, "multiply-high"),
    ROW("umulh", "umulh", F_RRR, 0x9bc07c00u, 0, "multiply-high"),
    /* divide */
    XW("udiv", F_RRR, 0x1ac00800u, G_DIV_U, "divide"),
    XW("sdiv", F_RRR, 0x1ac00c00u, G_DIV_S, "divide"),
    /* shift by register */
    XW("lslv", F_RRR, 0x1ac02000u, G_SHCOUNT, "shift-variable"),
    XW("lsrv", F_RRR, 0x1ac02400u, G_SHCOUNT, "shift-variable"),
    XW("asrv", F_RRR, 0x1ac02800u, G_SHCOUNT, "shift-variable"),
    XW("rorv", F_RRR, 0x1ac02c00u, G_SHCOUNT, "shift-variable"),
    /* logical, shifted register */
    XWN("and_sh",  "and",  F_LOG_SH, 0x0a000000u | OPC(0), G_ROR_OK, "logical-shifted"),
    XWN("bic_sh",  "bic",  F_LOG_SH, 0x0a000000u | OPC(0) | NEG21, G_ROR_OK, "logical-shifted"),
    XWN("orr_sh",  "orr",  F_LOG_SH, 0x0a000000u | OPC(1), G_ROR_OK, "logical-shifted"),
    XWN("orn_sh",  "orn",  F_LOG_SH, 0x0a000000u | OPC(1) | NEG21, G_ROR_OK, "logical-shifted"),
    XWN("eor_sh",  "eor",  F_LOG_SH, 0x0a000000u | OPC(2), G_ROR_OK, "logical-shifted"),
    XWN("eon_sh",  "eon",  F_LOG_SH, 0x0a000000u | OPC(2) | NEG21, G_ROR_OK, "logical-shifted"),
    XWN("ands_sh", "ands", F_LOG_SH, 0x0a000000u | OPC(3), G_ROR_OK | G_SETFLAGS, "logical-shifted"),
    XWN("bics_sh", "bics", F_LOG_SH, 0x0a000000u | OPC(3) | NEG21, G_ROR_OK | G_SETFLAGS, "logical-shifted"),
    /* logical, bitmask immediate */
    XWN("and_imm",  "and",  F_LOG_IMM,   0x12000000u | OPC(0), 0, "logical-imm"),
    XWN("orr_imm",  "orr",  F_LOG_IMM,   0x12000000u | OPC(1), 0, "logical-imm"),
    XWN("eor_imm",  "eor",  F_LOG_IMM,   0x12000000u | OPC(2), 0, "logical-imm"),
    XWN("ands_imm", "ands", F_LOG_IMM_S, 0x12000000u | OPC(3), G_SETFLAGS, "logical-imm"),
    /* move wide */
    XW("movn", F_MOVW, 0x12800000u | OPC(0), 0, "move-wide"),
    XW("movz", F_MOVW, 0x12800000u | OPC(2), 0, "move-wide"),
    XW("movk", F_MOVK, 0x12800000u | OPC(3), 0, "move-wide"),
    /* bitfield move; N equals the size bit */
    ROW("sbfm_x", "sbfm", F_BITFIELD, 0x13000000u | OPC(0) | SF | NBIT, 0, "bitfield"),
    ROW("sbfm_w", "sbfm", F_BITFIELD, 0x13000000u | OPC(0), G_W, "bitfield"),
    ROW("bfm_x",  "bfm",  F_BFM,      0x13000000u | OPC(1) | SF | NBIT, 0, "bitfield"),
    ROW("bfm_w",  "bfm",  F_BFM,      0x13000000u | OPC(1), G_W, "bitfield"),
    ROW("ubfm_x", "ubfm", F_BITFIELD, 0x13000000u | OPC(2) | SF | NBIT, 0, "bitfield"),
    ROW("ubfm_w", "ubfm", F_BITFIELD, 0x13000000u | OPC(2), G_W, "bitfield"),
    ROW("extr_x", "extr", F_EXTR, 0x13800000u | SF | NBIT, 0, "extract"),
    ROW("extr_w", "extr", F_EXTR, 0x13800000u, G_W, "extract"),
    /* one-source bit operations */
    XW("rbit",  F_RR, 0x5ac00000u, 0, "bit-ops"),
    XW("rev16", F_RR, 0x5ac00400u, 0, "bit-ops"),
    ROW("rev_w",   "rev",   F_RR, 0x5ac00800u, G_W, "bit-ops"),
    ROW("rev32_x", "rev32", F_RR, 0x5ac00800u | SF, 0, "bit-ops"),
    ROW("rev_x",   "rev",   F_RR, 0x5ac00c00u | SF, 0, "bit-ops"),
    XW("clz",   F_RR, 0x5ac01000u, 0, "bit-ops"),
    XW("cls",   F_RR, 0x5ac01400u, 0, "bit-ops"),
    /* conditional select */
    XW("csel",  F_CSEL, 0x1a800000u, G_COND, "cond-select"),
    XW("csinc", F_CSEL, 0x1a800400u, G_COND, "cond-select"),
    XW("csinv", F_CSEL, 0x1a800000u | OP30, G_COND, "cond-select"),
    XW("csneg", F_CSEL, 0x1a800400u | OP30, G_COND, "cond-select"),
    /* conditional compare */
    XWN("ccmn_reg", "ccmn", F_CCMP_REG, 0x3a400000u, G_COND | G_SETFLAGS, "cond-compare"),
    XWN("ccmp_reg", "ccmp", F_CCMP_REG, 0x3a400000u | OP30, G_COND | G_SETFLAGS, "cond-compare"),
    XWN("ccmn_imm", "ccmn", F_CCMP_IMM, 0x3a400800u, G_COND | G_SETFLAGS, "cond-compare"),
    XWN("ccmp_imm", "ccmp", F_CCMP_IMM, 0x3a400800u | OP30, G_COND | G_SETFLAGS, "cond-compare"),
    /* PC-relative address */
    ROW("adr", "adr", F_ADR, 0x10000000u, 0, "pc-relative"),
    /* the flags as a system register */
    ROW("mrs_nzcv", "mrs", F_MRS, 0xd53b4200u, 0, "flags-register"),
    ROW("msr_nzcv", "msr", F_MSR, 0xd51b4200u, G_SETFLAGS, "flags-register"),
};
const size_t a64_ninsns = sizeof a64_insns / sizeof a64_insns[0];

const struct a64_insn *a64_find(const char *mnem)
{
    for (size_t i = 0; i < a64_ninsns; i++)
        if (!strcmp(a64_insns[i].mnem, mnem)) return &a64_insns[i];
    return NULL;
}

int a64_nfields(const struct a64_form *f)
{
    int n = 0;
    while (n < A64_MAXF && f->f[n].kind != K_END) n++;
    return n;
}

static int field_index(const struct a64_form *f, int kind)
{
    for (int i = 0; i < A64_MAXF && f->f[i].kind != K_END; i++)
        if (f->f[i].kind == kind) return i;
    return -1;
}

/* A bitmask immediate is a run of ones inside an element of 2, 4, 8, 16,
 * 32 or 64 bits, rotated right inside the element, and the element repeated
 * to fill the register.  N and the leading bits of imms give the element
 * size, the rest of imms the run length minus one, immr the rotation. */
int a64_bitmask(int n, int immr, int imms, int is64, uint64_t *value)
{
    int esize;
    if (n) {
        if (!is64) return -1;
        esize = 64;
    } else {
        esize = 32;
        while (esize >= 2 && (imms & esize)) esize >>= 1;   /* leading ones of imms shrink the element */
        if (esize < 2) return -1;                           /* imms = 11111x with N = 0 */
    }
    int ones = (imms & (esize - 1)) + 1, rot = immr & (esize - 1);
    if (ones == esize) return -1;                           /* all ones is not expressible */
    uint64_t emask = esize == 64 ? ~0ULL : (1ULL << esize) - 1;
    uint64_t elem = (1ULL << ones) - 1;
    if (rot) elem = ((elem >> rot) | (elem << (esize - rot))) & emask;
    uint64_t v = 0;
    for (int pos = 0; pos < (is64 ? 64 : 32); pos += esize) v |= elem << pos;
    *value = v;
    return 0;
}

int a64_valid(const struct a64_insn *d, const long *ops)
{
    const struct a64_form *f = d->form;
    int n = a64_nfields(f), w = (d->gen & G_W) != 0;
    for (int i = 0; i < n; i++) {
        long v = ops[i];
        if (f->f[i].kind == K_ADR) {
            if (v < -(1L << 20) || v >= (1L << 20)) return 0;
            continue;
        }
        if (v < 0 || v >= (1L << f->f[i].width)) return 0;
        switch (f->f[i].kind) {
        case K_SHIFT: if (v == 3 && !(d->gen & G_ROR_OK)) return 0; break;
        case K_IMM6:  if (w && v >= 32) return 0; break;
        case K_IMM3:  if (v > 4) return 0; break;
        case K_HW:    if (w && v >= 2) return 0; break;
        case K_IMMR: case K_IMMS:
            /* bitfield and extract rows: positions must lie inside a W register */
            if (field_index(f, K_N) < 0 && w && v >= 32) return 0;
            break;
        default: break;
        }
    }
    int in = field_index(f, K_N);
    if (in >= 0) {
        uint64_t dummy;
        if (a64_bitmask((int)ops[in], (int)ops[field_index(f, K_IMMR)], (int)ops[field_index(f, K_IMMS)], !w, &dummy))
            return 0;
    }
    return 1;
}

int a64_encode(const struct a64_insn *d, const long *ops, uint32_t *word)
{
    if (!a64_valid(d, ops)) return -1;
    const struct a64_form *f = d->form;
    int n = a64_nfields(f);
    uint32_t w = d->fixed;
    for (int i = 0; i < n; i++) {
        uint32_t v = (uint32_t)ops[i];
        if (f->f[i].kind == K_ADR)
            w |= (v & 3u) << 29 | ((v >> 2) & 0x7ffffu) << 5;
        else
            w |= v << f->f[i].shift;
    }
    *word = w;
    return 0;
}

static const char *regname(int r, int is64, int sp, char *buf)
{
    if (r == 31) return sp ? (is64 ? "sp" : "wsp") : (is64 ? "xzr" : "wzr");
    sprintf(buf, "%c%d", is64 ? 'x' : 'w', r);
    return buf;
}

static const char *const cond_names[16] = { "eq", "ne", "cs", "cc", "mi", "pl", "vs", "vc",
                                            "hi", "ls", "ge", "lt", "gt", "le", "al", "nv" };
static const char *const shift_names[4] = { "lsl", "lsr", "asr", "ror" };
static const char *const extend_names[8] = { "uxtb", "uxth", "uxtw", "uxtx", "sxtb", "sxth", "sxtw", "sxtx" };

void a64_render(const struct a64_insn *d, const long *ops, char *text, size_t tn, char *json, size_t jn)
{
    const struct a64_form *f = d->form;
    int n = a64_nfields(f), is64 = !(d->gen & G_W);
    char b0[8], b1[8], b2[8], b3[8];
    size_t o = 0;

    o += (size_t)snprintf(json + o, jn - o, "{");
    for (int i = 0; i < n; i++)
        o += (size_t)snprintf(json + o, o < jn ? jn - o : 0, "%s\"%s\":%ld", i ? "," : "", f->f[i].name, ops[i]);
    snprintf(json + o, o < jn ? jn - o : 0, "}");

#define R(i) regname((int)ops[i], is64, f->f[i].kind == K_RD_SP || f->f[i].kind == K_RN_SP, b##i)
    if (f == &F_ADDSUB_IMM || f == &F_ADDSUB_IMM_S) {
        snprintf(text, tn, "%s %s, %s, #0x%lx%s", d->raw, R(0), R(1), ops[2], ops[3] ? ", lsl #12" : "");
    } else if (f == &F_ADDSUB_SH || f == &F_LOG_SH) {
        if (ops[3] == 0 && ops[4] == 0)
            snprintf(text, tn, "%s %s, %s, %s", d->raw, R(0), R(1), R(2));
        else
            snprintf(text, tn, "%s %s, %s, %s, %s #%ld", d->raw, R(0), R(1), R(2), shift_names[ops[3]], ops[4]);
    } else if (f == &F_ADDSUB_EXT || f == &F_ADDSUB_EXT_S) {
        /* Rm is written as a W register unless the extend is from 64 bits.
         * When a stack pointer operand is present and the extend is the
         * identity for the operation size, binutils writes it as "lsl". */
        int opt = (int)ops[3], rm64 = is64 && (opt & 3) == 3;
        int ident = opt == (is64 ? 3 : 2);
        int has_sp = ops[1] == 31 || (ops[0] == 31 && f == &F_ADDSUB_EXT);
        const char *rm = regname((int)ops[2], rm64, 0, b2);
        if (ident && has_sp) {
            if (ops[4]) snprintf(text, tn, "%s %s, %s, %s, lsl #%ld", d->raw, R(0), R(1), rm, ops[4]);
            else snprintf(text, tn, "%s %s, %s, %s", d->raw, R(0), R(1), rm);
        } else if (ops[4]) {
            snprintf(text, tn, "%s %s, %s, %s, %s #%ld", d->raw, R(0), R(1), rm, extend_names[opt], ops[4]);
        } else {
            snprintf(text, tn, "%s %s, %s, %s, %s", d->raw, R(0), R(1), rm, extend_names[opt]);
        }
    } else if (f == &F_RRR) {
        snprintf(text, tn, "%s %s, %s, %s", d->raw, R(0), R(1), R(2));
    } else if (f == &F_RRRR) {
        snprintf(text, tn, "%s %s, %s, %s, %s", d->raw, R(0), R(1), R(2), R(3));
    } else if (f == &F_LOG_IMM || f == &F_LOG_IMM_S) {
        uint64_t v = 0;
        a64_bitmask((int)ops[2], (int)ops[3], (int)ops[4], is64, &v);
        snprintf(text, tn, "%s %s, %s, #0x%llx", d->raw, R(0), R(1), (unsigned long long)v);
    } else if (f == &F_MOVW || f == &F_MOVK) {
        if (ops[2]) snprintf(text, tn, "%s %s, #0x%lx, lsl #%ld", d->raw, R(0), ops[1], 16 * ops[2]);
        else snprintf(text, tn, "%s %s, #0x%lx", d->raw, R(0), ops[1]);
    } else if (f == &F_BITFIELD || f == &F_BFM) {
        snprintf(text, tn, "%s %s, %s, #%ld, #%ld", d->raw, R(0), R(1), ops[2], ops[3]);
    } else if (f == &F_EXTR) {
        snprintf(text, tn, "%s %s, %s, %s, #%ld", d->raw, R(0), R(1), R(2), ops[3]);
    } else if (f == &F_RR) {
        snprintf(text, tn, "%s %s, %s", d->raw, R(0), R(1));
    } else if (f == &F_CSEL) {
        snprintf(text, tn, "%s %s, %s, %s, %s", d->raw, R(0), R(1), R(2), cond_names[ops[3]]);
    } else if (f == &F_CCMP_REG) {
        snprintf(text, tn, "%s %s, %s, #0x%lx, %s", d->raw, R(0), R(1), ops[2], cond_names[ops[3]]);
    } else if (f == &F_CCMP_IMM) {
        snprintf(text, tn, "%s %s, #0x%lx, #0x%lx, %s", d->raw, R(0), ops[1], ops[2], cond_names[ops[3]]);
    } else if (f == &F_ADR) {
        snprintf(text, tn, "adr %s, .%c%ld", regname((int)ops[0], 1, 0, b0), ops[1] < 0 ? '-' : '+', ops[1] < 0 ? -ops[1] : ops[1]);
    } else if (f == &F_MRS) {
        snprintf(text, tn, "mrs %s, nzcv", regname((int)ops[0], 1, 0, b0));
    } else if (f == &F_MSR) {
        snprintf(text, tn, "msr nzcv, %s", regname((int)ops[0], 1, 0, b0));
    } else {
        snprintf(text, tn, "?");
    }
#undef R
    (void)b3;
}
