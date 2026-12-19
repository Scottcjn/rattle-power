// Copyright 2026 Elyan Labs
// SPDX-License-Identifier: GPL-3.0-or-later
/* ppc64le instruction table: declarations. */
#ifndef HX_PPC_INSN_H
#define HX_PPC_INSN_H
#include <stdint.h>
#include <stddef.h>

/* Operand kinds.  Position in the word is given per field (shift counted
 * from the least significant bit, width in bits), except for the two split
 * 6-bit fields whose layout is part of their kind. */
enum ppc_kind {
    K_END = 0,
    K_REG_OUT,      /* GPR written                                         */
    K_REG_IN,       /* GPR read                                            */
    K_REG_IN0,      /* GPR read; register number 0 means the value zero    */
    K_REG_INOUT,    /* GPR read and written                                */
    K_SI16,         /* signed 16-bit immediate                             */
    K_UI16,         /* unsigned 16-bit immediate                           */
    K_SH6,          /* shift amount: low 5 bits at 11, high bit at 1       */
    K_MB6,          /* mask begin/end: low 5 bits at 6, high bit at 5      */
    K_CRF,          /* condition register field number, 3 bits             */
    K_L,            /* compare length bit                                  */
    K_BC,           /* condition register bit number, 5 bits               */
    K_FXM,          /* field mask, 8 bits                                  */
};

struct ppc_field {
    const char *name;           /* member name in the trace "ops" object   */
    uint8_t kind, shift, width;
};

struct ppc_form {
    const char *name;
    struct ppc_field f[5];      /* in assembler operand order              */
};

/* Hints for the test generator (never used for encoding). */
#define G_CA_IN     0x01        /* consumes XER[CA]                        */
#define G_DIV_S     0x02        /* signed divide: undefined-result cases   */
#define G_DIV_U     0x04        /* unsigned divide                         */
#define G_SHCOUNT   0x08        /* last register operand is a shift count  */
#define G_ONEHOT    0x10        /* FXM must have exactly one bit set       */

struct ppc_insn {
    const char *mnem;           /* unique name used in the trace           */
    const char *raw;            /* mnemonic binutils prints with -M raw    */
    const struct ppc_form *form;
    uint32_t fixed;             /* opcode, extended opcode, OE, Rc, SPR    */
    const char *suffix;         /* fixed operand text after the fields     */
    const char *prefix;         /* fixed operand text before the fields    */
    unsigned gen;               /* G_* hints                               */
    const char *isa;            /* Power ISA 3.0C Book I section followed  */
};

extern const struct ppc_insn ppc_insns[];
extern const size_t ppc_ninsns;
extern const struct ppc_form F_XO3, F_XO2, F_DARITH, F_DARITH0, F_DLOGIC, F_XLOG3, F_XLOG2,
    F_XS, F_MD, F_MDI, F_MDS, F_CMPX, F_CMPDS, F_CMPDU, F_ISEL, F_RTONLY, F_RSONLY, F_MTCRF;

const struct ppc_insn *ppc_find(const char *mnem);
/* Encode: ops[] holds one value per field (register number or immediate).
 * Returns 0 and the word, or -1 if a value does not fit its field. */
int ppc_encode(const struct ppc_insn *d, const long *ops, uint32_t *word);
/* Assembler text in the syntax of `objdump -M raw`, and the JSON ops object. */
void ppc_render(const struct ppc_insn *d, const long *ops, char *text, size_t tn,
                char *json, size_t jn);
int ppc_nfields(const struct ppc_form *f);
#endif
