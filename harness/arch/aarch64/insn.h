// Copyright 2026 Elyan Labs
// SPDX-License-Identifier: GPL-3.0-or-later
/* aarch64 instruction table: declarations. */
#ifndef HX_A64_INSN_H
#define HX_A64_INSN_H
#include <stdint.h>
#include <stddef.h>

/* Operand kinds.  Every field is `width` bits at `shift` (counted from the
 * least significant bit of the word), except K_ADR whose 21 bits are split
 * (low 2 bits at 29, high 19 bits at 5).
 *
 * Register number 31 has two meanings in A64 and the kind says which one
 * the field has: the "_SP" kinds mean the stack pointer, all other register
 * kinds mean the zero register (reads as 0, writes are discarded). */
enum a64_kind {
    K_END = 0,
    K_RD,           /* register written; 31 = zero register                */
    K_RD_SP,        /* register written; 31 = stack pointer                */
    K_RDIO,         /* register read and written; 31 = zero register       */
    K_RN,           /* register read; 31 = zero register                   */
    K_RN_SP,        /* register read; 31 = stack pointer                   */
    K_RM,           /* register read; 31 = zero register                   */
    K_RA,           /* register read; 31 = zero register                   */
    K_IMM12,        /* unsigned 12-bit immediate                           */
    K_SH,           /* 1: the 12-bit immediate is shifted left by 12       */
    K_SHIFT,        /* shift kind: 0 lsl, 1 lsr, 2 asr, 3 ror              */
    K_IMM6,         /* shift amount                                        */
    K_OPTION,       /* extend kind, 3 bits                                 */
    K_IMM3,         /* left shift after the extend, 0..4                   */
    K_N,            /* bitmask immediate: N                                */
    K_IMMR,         /* bitmask immediate / bitfield: rotate                */
    K_IMMS,         /* bitmask immediate / bitfield: size / last bit       */
    K_HW,           /* which 16-bit quarter a move-wide immediate targets  */
    K_IMM16,
    K_COND,         /* condition code, 4 bits                              */
    K_NZCV,         /* immediate flags value, 4 bits                       */
    K_IMM5,         /* unsigned 5-bit immediate                            */
    K_ADR,          /* signed 21-bit byte offset from the instruction      */
};

struct a64_field {
    const char *name;           /* member name in the trace "ops" object   */
    uint8_t kind, shift, width;
};

#define A64_MAXF 6
struct a64_form {
    const char *name;
    struct a64_field f[A64_MAXF];
};

/* Hints for the test generator and the validity rules (never used to place
 * bits). */
#define G_W         0x0001      /* 32-bit (W) row                           */
#define G_SETFLAGS  0x0002      /* writes NZCV                              */
#define G_CARRY_IN  0x0004      /* reads the C flag                         */
#define G_COND      0x0008      /* reads NZCV through a condition           */
#define G_DIV_S     0x0010
#define G_DIV_U     0x0020
#define G_SHCOUNT   0x0040      /* Rm is a shift count                      */
#define G_ROR_OK    0x0080      /* shift kind 3 (ror) is allocated          */

struct a64_insn {
    const char *mnem;           /* unique row name used in the trace       */
    const char *raw;            /* mnemonic objdump prints with -M no-aliases */
    const struct a64_form *form;
    uint32_t fixed;             /* all constant bits                       */
    unsigned gen;               /* G_* hints                               */
    const char *src;            /* provenance key, see PROVENANCE.md       */
};

extern const struct a64_insn a64_insns[];
extern const size_t a64_ninsns;
extern const struct a64_form F_ADDSUB_IMM, F_ADDSUB_IMM_S, F_ADDSUB_SH, F_ADDSUB_EXT, F_ADDSUB_EXT_S,
    F_RRR, F_RRRR, F_LOG_SH, F_LOG_IMM, F_LOG_IMM_S, F_MOVW, F_MOVK, F_BITFIELD, F_BFM, F_EXTR,
    F_RR, F_CSEL, F_CCMP_REG, F_CCMP_IMM, F_ADR, F_MRS, F_MSR;

const struct a64_insn *a64_find(const char *mnem);
int a64_nfields(const struct a64_form *f);
/* Is this choice of field values an allocated encoding of the row? */
int a64_valid(const struct a64_insn *d, const long *ops);
/* Encode: ops[] holds one value per field.  Returns 0 and the word, or -1
 * if a value does not fit its field or the encoding is unallocated. */
int a64_encode(const struct a64_insn *d, const long *ops, uint32_t *word);
/* Assembler text in the syntax of `objdump -M no-aliases` (an ADR target
 * is written as ".+N" / ".-N"), and the JSON ops object. */
void a64_render(const struct a64_insn *d, const long *ops, char *text, size_t tn,
                char *json, size_t jn);
/* Value of a bitmask immediate (N, immr, imms) for a 32- or 64-bit row;
 * returns 0 and the value, or -1 if the triple is unallocated. */
int a64_bitmask(int n, int immr, int imms, int is64, uint64_t *value);
#endif
