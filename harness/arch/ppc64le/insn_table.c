// Copyright 2026 Elyan Labs
// SPDX-License-Identifier: GPL-3.0-or-later
/* ppc64le instruction table for the first milestone: the user-mode
 * fixed-point subset (Power ISA 3.0C Book I, chapter 3, plus the move
 * to/from LR and CTR of section 3.3.17).
 *
 * Everything the encoder knows about an instruction is in this table:
 * mnemonic, form (field list) and the constant bits.  Bit positions were
 * taken from the instruction layouts in the ISA and are cross-checked
 * against GNU binutils by tools/xcheck_binutils.py.
 */
#include "insn.h"
#include <stdio.h>
#include <string.h>

/* ISA bit numbering counts from the most significant bit (0) of the 32-bit
 * word; a field ending at ISA bit e therefore has shift 31-e. */
#define REG_T  21   /* ISA bits  6:10 */
#define REG_A  16   /* ISA bits 11:15 */
#define REG_B  11   /* ISA bits 16:20 */

const struct ppc_form F_XO3 = { "XO3", {
    { "rt", K_REG_OUT, REG_T, 5 }, { "ra", K_REG_IN, REG_A, 5 }, { "rb", K_REG_IN, REG_B, 5 } } };
const struct ppc_form F_XO2 = { "XO2", {
    { "rt", K_REG_OUT, REG_T, 5 }, { "ra", K_REG_IN, REG_A, 5 } } };
const struct ppc_form F_DARITH = { "D-arith", {
    { "rt", K_REG_OUT, REG_T, 5 }, { "ra", K_REG_IN, REG_A, 5 }, { "si", K_SI16, 0, 16 } } };
const struct ppc_form F_DARITH0 = { "D-arith-ra0", {
    { "rt", K_REG_OUT, REG_T, 5 }, { "ra", K_REG_IN0, REG_A, 5 }, { "si", K_SI16, 0, 16 } } };
const struct ppc_form F_DLOGIC = { "D-logic", {
    { "ra", K_REG_OUT, REG_A, 5 }, { "rs", K_REG_IN, REG_T, 5 }, { "ui", K_UI16, 0, 16 } } };
const struct ppc_form F_XLOG3 = { "X-logic3", {
    { "ra", K_REG_OUT, REG_A, 5 }, { "rs", K_REG_IN, REG_T, 5 }, { "rb", K_REG_IN, REG_B, 5 } } };
const struct ppc_form F_XLOG2 = { "X-logic2", {
    { "ra", K_REG_OUT, REG_A, 5 }, { "rs", K_REG_IN, REG_T, 5 } } };
const struct ppc_form F_XS = { "XS", {
    { "ra", K_REG_OUT, REG_A, 5 }, { "rs", K_REG_IN, REG_T, 5 }, { "sh", K_SH6, 0, 6 } } };
const struct ppc_form F_MD = { "MD", {
    { "ra", K_REG_OUT, REG_A, 5 }, { "rs", K_REG_IN, REG_T, 5 }, { "sh", K_SH6, 0, 6 }, { "mb", K_MB6, 0, 6 } } };
const struct ppc_form F_MDI = { "MD-insert", {
    { "ra", K_REG_INOUT, REG_A, 5 }, { "rs", K_REG_IN, REG_T, 5 }, { "sh", K_SH6, 0, 6 }, { "mb", K_MB6, 0, 6 } } };
const struct ppc_form F_MDS = { "MDS", {
    { "ra", K_REG_OUT, REG_A, 5 }, { "rs", K_REG_IN, REG_T, 5 }, { "rb", K_REG_IN, REG_B, 5 }, { "mb", K_MB6, 0, 6 } } };
const struct ppc_form F_CMPX = { "X-cmp", {
    { "bf", K_CRF, 23, 3 }, { "l", K_L, 21, 1 }, { "ra", K_REG_IN, REG_A, 5 }, { "rb", K_REG_IN, REG_B, 5 } } };
const struct ppc_form F_CMPDS = { "D-cmp-signed", {
    { "bf", K_CRF, 23, 3 }, { "l", K_L, 21, 1 }, { "ra", K_REG_IN, REG_A, 5 }, { "si", K_SI16, 0, 16 } } };
const struct ppc_form F_CMPDU = { "D-cmp-unsigned", {
    { "bf", K_CRF, 23, 3 }, { "l", K_L, 21, 1 }, { "ra", K_REG_IN, REG_A, 5 }, { "ui", K_UI16, 0, 16 } } };
const struct ppc_form F_ISEL = { "A-isel", {
    { "rt", K_REG_OUT, REG_T, 5 }, { "ra", K_REG_IN0, REG_A, 5 }, { "rb", K_REG_IN, REG_B, 5 }, { "bc", K_BC, 6, 5 } } };
const struct ppc_form F_RTONLY = { "RT", { { "rt", K_REG_OUT, REG_T, 5 } } };
const struct ppc_form F_RSONLY = { "RS", { { "rs", K_REG_IN, REG_T, 5 } } };
const struct ppc_form F_MTCRF = { "XFX-mtcrf", {
    { "fxm", K_FXM, 12, 8 }, { "rs", K_REG_IN, REG_T, 5 } } };

#define OP(n)     ((uint32_t)(n) << 26)
#define XO9(n)    ((uint32_t)(n) << 1)      /* XO-form, ISA bits 22:30 */
#define XO10(n)   ((uint32_t)(n) << 1)      /* X-form,  ISA bits 21:30 */
#define XS9(n)    ((uint32_t)(n) << 2)      /* XS-form, ISA bits 21:29 */
#define MD3(n)    ((uint32_t)(n) << 2)      /* MD-form, ISA bits 27:29 */
#define MDS4(n)   ((uint32_t)(n) << 1)      /* MDS-form, ISA bits 27:30 */
#define A5(n)     ((uint32_t)(n) << 1)      /* isel,    ISA bits 26:30 */
#define OE        (1u << 10)
#define RC        1u
/* SPR number field: the two 5-bit halves are swapped in the word. */
#define SPRF(n)   ((((uint32_t)(n) & 31) << 16) | ((((uint32_t)(n) >> 5) & 31) << 11))

#define I(m, raw, form, fixed, gen, isa)  { m, raw, &form, fixed, NULL, NULL, gen, isa }
/* the four OE/Rc variants of an XO-form instruction */
#define XO4(m, form, xo, gen, isa) \
    I(m, m, form, OP(31) | XO9(xo), gen, isa), \
    I(m ".", m ".", form, OP(31) | XO9(xo) | RC, gen, isa), \
    I(m "o", m "o", form, OP(31) | XO9(xo) | OE, gen, isa), \
    I(m "o.", m "o.", form, OP(31) | XO9(xo) | OE | RC, gen, isa)
#define RC2(m, form, fixed, gen, isa) \
    I(m, m, form, fixed, gen, isa), \
    I(m ".", m ".", form, (fixed) | RC, gen, isa)

const struct ppc_insn ppc_insns[] = {
    /* 3.3.9 fixed-point arithmetic */
    I("addi",   "addi",   F_DARITH0, OP(14), 0, "3.3.9"),
    I("addis",  "addis",  F_DARITH0, OP(15), 0, "3.3.9"),
    XO4("add",   F_XO3, 266, 0, "3.3.9"),
    XO4("subf",  F_XO3,  40, 0, "3.3.9"),
    I("addic",  "addic",  F_DARITH, OP(12), 0, "3.3.9"),
    I("addic.", "addic.", F_DARITH, OP(13), 0, "3.3.9"),
    I("subfic", "subfic", F_DARITH, OP(8), 0, "3.3.9"),
    XO4("addc",  F_XO3,  10, 0, "3.3.9"),
    XO4("subfc", F_XO3,   8, 0, "3.3.9"),
    XO4("adde",  F_XO3, 138, G_CA_IN, "3.3.9"),
    XO4("subfe", F_XO3, 136, G_CA_IN, "3.3.9"),
    XO4("addme", F_XO2, 234, G_CA_IN, "3.3.9"),
    XO4("subfme", F_XO2, 232, G_CA_IN, "3.3.9"),
    XO4("addze", F_XO2, 202, G_CA_IN, "3.3.9"),
    XO4("subfze", F_XO2, 200, G_CA_IN, "3.3.9"),
    XO4("neg",   F_XO2, 104, 0, "3.3.9"),
    I("mulli",  "mulli",  F_DARITH, OP(7), 0, "3.3.9"),
    /* 3.3.9.1 64-bit fixed-point arithmetic */
    XO4("mulld", F_XO3, 233, 0, "3.3.9.1"),
    RC2("mulhd",  F_XO3, OP(31) | XO9(73), 0, "3.3.9.1"),
    RC2("mulhdu", F_XO3, OP(31) | XO9(9), 0, "3.3.9.1"),
    XO4("divd",  F_XO3, 489, G_DIV_S, "3.3.9.1"),
    XO4("divdu", F_XO3, 457, G_DIV_U, "3.3.9.1"),
    /* 3.3.10 compare */
    I("cmpi",  "cmpi",  F_CMPDS, OP(11), 0, "3.3.10"),
    I("cmp",   "cmp",   F_CMPX,  OP(31) | XO10(0), 0, "3.3.10"),
    I("cmpli", "cmpli", F_CMPDU, OP(10), 0, "3.3.10"),
    I("cmpl",  "cmpl",  F_CMPX,  OP(31) | XO10(32), 0, "3.3.10"),
    /* 3.3.12 select */
    I("isel",  "isel",  F_ISEL,  OP(31) | A5(15), 0, "3.3.12"),
    /* 3.3.13 logical */
    I("andi.",  "andi.",  F_DLOGIC, OP(28), 0, "3.3.13"),
    I("andis.", "andis.", F_DLOGIC, OP(29), 0, "3.3.13"),
    I("ori",    "ori",    F_DLOGIC, OP(24), 0, "3.3.13"),
    I("oris",   "oris",   F_DLOGIC, OP(25), 0, "3.3.13"),
    I("xori",   "xori",   F_DLOGIC, OP(26), 0, "3.3.13"),
    I("xoris",  "xoris",  F_DLOGIC, OP(27), 0, "3.3.13"),
    RC2("and",  F_XLOG3, OP(31) | XO10(28), 0, "3.3.13"),
    RC2("or",   F_XLOG3, OP(31) | XO10(444), 0, "3.3.13"),
    RC2("xor",  F_XLOG3, OP(31) | XO10(316), 0, "3.3.13"),
    RC2("nand", F_XLOG3, OP(31) | XO10(476), 0, "3.3.13"),
    RC2("nor",  F_XLOG3, OP(31) | XO10(124), 0, "3.3.13"),
    RC2("andc", F_XLOG3, OP(31) | XO10(60), 0, "3.3.13"),
    RC2("orc",  F_XLOG3, OP(31) | XO10(412), 0, "3.3.13"),
    RC2("eqv",  F_XLOG3, OP(31) | XO10(284), 0, "3.3.13"),
    RC2("extsb", F_XLOG2, OP(31) | XO10(954), 0, "3.3.13"),
    RC2("extsh", F_XLOG2, OP(31) | XO10(922), 0, "3.3.13"),
    /* 3.3.13.1 64-bit logical */
    RC2("extsw", F_XLOG2, OP(31) | XO10(986), 0, "3.3.13.1"),
    RC2("cntlzd", F_XLOG2, OP(31) | XO10(58), 0, "3.3.13.1"),
    RC2("cnttzd", F_XLOG2, OP(31) | XO10(570), 0, "3.3.13.1"),
    I("popcntd", "popcntd", F_XLOG2, OP(31) | XO10(506), 0, "3.3.13.1"),
    /* 3.3.14.1.1 64-bit rotate */
    RC2("rldicl", F_MD,  OP(30) | MD3(0), 0, "3.3.14.1.1"),
    RC2("rldicr", F_MD,  OP(30) | MD3(1), 0, "3.3.14.1.1"),
    RC2("rldic",  F_MD,  OP(30) | MD3(2), 0, "3.3.14.1.1"),
    RC2("rldcl",  F_MDS, OP(30) | MDS4(8), G_SHCOUNT, "3.3.14.1.1"),
    RC2("rldimi", F_MDI, OP(30) | MD3(3), 0, "3.3.14.1.1"),
    /* 3.3.14.2.1 64-bit shift */
    RC2("sld",   F_XLOG3, OP(31) | XO10(27), G_SHCOUNT, "3.3.14.2.1"),
    RC2("srd",   F_XLOG3, OP(31) | XO10(539), G_SHCOUNT, "3.3.14.2.1"),
    RC2("sradi", F_XS,    OP(31) | XS9(413), 0, "3.3.14.2.1"),
    RC2("srad",  F_XLOG3, OP(31) | XO10(794), G_SHCOUNT, "3.3.14.2.1"),
    /* 3.3.17 move to/from system registers */
    { "mtxer", "mtspr", &F_RSONLY, OP(31) | XO10(467) | SPRF(1), NULL, "1,", 0, "3.3.17" },
    { "mtlr",  "mtspr", &F_RSONLY, OP(31) | XO10(467) | SPRF(8), NULL, "8,", 0, "3.3.17" },
    { "mtctr", "mtspr", &F_RSONLY, OP(31) | XO10(467) | SPRF(9), NULL, "9,", 0, "3.3.17" },
    { "mfxer", "mfspr", &F_RTONLY, OP(31) | XO10(339) | SPRF(1), ",1", NULL, 0, "3.3.17" },
    { "mflr",  "mfspr", &F_RTONLY, OP(31) | XO10(339) | SPRF(8), ",8", NULL, 0, "3.3.17" },
    { "mfctr", "mfspr", &F_RTONLY, OP(31) | XO10(339) | SPRF(9), ",9", NULL, 0, "3.3.17" },
    I("mtcrf",  "mtcrf",  F_MTCRF, OP(31) | XO10(144), 0, "3.3.17"),
    I("mtocrf", "mtocrf", F_MTCRF, OP(31) | XO10(144) | (1u << 20), G_ONEHOT, "3.3.17"),
    I("mfcr",   "mfcr",   F_RTONLY, OP(31) | XO10(19), 0, "3.3.17"),
};
const size_t ppc_ninsns = sizeof ppc_insns / sizeof ppc_insns[0];

const struct ppc_insn *ppc_find(const char *mnem)
{
    for (size_t i = 0; i < ppc_ninsns; i++)
        if (!strcmp(ppc_insns[i].mnem, mnem)) return &ppc_insns[i];
    return NULL;
}

int ppc_nfields(const struct ppc_form *f)
{
    int n = 0;
    while (n < 5 && f->f[n].kind != K_END) n++;
    return n;
}

int ppc_encode(const struct ppc_insn *d, const long *ops, uint32_t *word)
{
    uint32_t w = d->fixed;
    int n = ppc_nfields(d->form);
    for (int i = 0; i < n; i++) {
        const struct ppc_field *f = &d->form->f[i];
        long v = ops[i];
        switch (f->kind) {
        case K_SI16:
            if (v < -32768 || v > 32767) return -1;
            w |= (uint32_t)v & 0xffff;
            break;
        case K_SH6:
            if (v < 0 || v > 63) return -1;
            w |= ((uint32_t)v & 31) << 11 | ((uint32_t)v >> 5) << 1;
            break;
        case K_MB6:
            if (v < 0 || v > 63) return -1;
            w |= ((uint32_t)v & 31) << 6 | ((uint32_t)v >> 5) << 5;
            break;
        default:
            if (v < 0 || v >= (1L << f->width)) return -1;
            w |= (uint32_t)v << f->shift;
            break;
        }
    }
    *word = w;
    return 0;
}

void ppc_render(const struct ppc_insn *d, const long *ops, char *text, size_t tn,
                char *json, size_t jn)
{
    size_t tl = 0, jl = 0;
    int n = ppc_nfields(d->form);
    tl += (size_t)snprintf(text + tl, tn - tl, "%s %s", d->raw, d->prefix ? d->prefix : "");
    jl += (size_t)snprintf(json + jl, jn - jl, "{");
    for (int i = 0; i < n; i++) {
        const struct ppc_field *f = &d->form->f[i];
        const char *sep = i ? "," : "";
        switch (f->kind) {
        case K_REG_OUT: case K_REG_IN: case K_REG_INOUT:
            tl += (size_t)snprintf(text + tl, tn - tl, "%sr%ld", sep, ops[i]);
            break;
        case K_REG_IN0:
            tl += (size_t)snprintf(text + tl, tn - tl, ops[i] ? "%sr%ld" : "%s%ld", sep, ops[i]);
            break;
        case K_CRF:
            tl += (size_t)snprintf(text + tl, tn - tl, "%scr%ld", sep, ops[i]);
            break;
        default:
            tl += (size_t)snprintf(text + tl, tn - tl, "%s%ld", sep, ops[i]);
            break;
        }
        jl += (size_t)snprintf(json + jl, jn - jl, "%s\"%s\":%ld", sep, f->name, ops[i]);
    }
    if (d->suffix) snprintf(text + tl, tn - tl, "%s", d->suffix);
    snprintf(json + jl, jn - jl, "}");
}
