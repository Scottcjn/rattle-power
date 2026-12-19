// Copyright 2026 Elyan Labs
// SPDX-License-Identifier: GPL-3.0-or-later
/* hx: instruction-level differential-testing harness. Common definitions.
 *
 * The common layer knows nothing about any instruction set.  An architecture
 * back end (arch/<name>/) provides the pieces declared under "back end
 * interface" below.
 */
#ifndef HX_H
#define HX_H
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>

#define HX_VERSION "hx-0.2.0 (2026-12-19)"
#define HX_TRACE_FORMAT "hx-trace-1"

/* Integer machine state.  Slots are 64-bit; the back end names them.
 * HX_STATE_SLOTS leaves spare room so that later extensions (more special
 * registers) do not move existing offsets.  FP/vector state will be a
 * separate, optional structure and a separate JSON member. */
#define HX_STATE_SLOTS 48
struct hx_state { uint64_t r[HX_STATE_SLOTS]; };

/* What a caught signal looked like. */
struct hx_fault {
    uint64_t signo;
    uint64_t sig_code;
    uint64_t fault_addr;
    uint64_t pc;            /* program counter at the fault            */
    uint64_t have_regs;     /* 1 if `regs` was filled from the context  */
    struct hx_state regs;   /* integer state at the fault               */
};

/* Shared between parent and child; also addressed by generated code.
 * The first four members and `in`/`out` have offsets that the back-end
 * code generator relies on (checked with static assertions there). */
#define HX_DONE_MAGIC 0x600dULL
enum { HX_ST_INIT = 0, HX_ST_ENTERED = 1, HX_ST_FAULT = 2, HX_ST_RETURNED = 3 };
struct hx_block {
    uint64_t host_sp;       /*   0 */
    uint64_t host_lr;       /*   8 */
    uint64_t done;          /*  16: generated code stores HX_DONE_MAGIC  */
    uint64_t status;        /*  24: HX_ST_*                              */
    struct hx_state in;     /*  32 */
    struct hx_state out;    /* 416 */
    struct hx_fault fault;
    uint64_t code_base;     /* address of generated code                 */
    uint64_t test_pc;       /* address of the instruction under test     */
};

#define HX_MAX_OPS 6
struct hx_test {
    uint32_t id;
    uint32_t insn;              /* instruction word under test            */
    const char *mnem;           /* harness mnemonic (unique per table row)*/
    char text[64];              /* assembler text, binutils raw syntax    */
    char ops_json[128];         /* {"rt":3,...}                           */
    const char *cls;            /* boundary / random / alias / ...        */
    int base;                   /* register holding the block pointer     */
    struct hx_state in;
    /* ISA-undefined result fields: do not compare. */
    uint64_t undef_gpr;         /* bit n set: GPR n undefined             */
    uint64_t undef_special[4];  /* masks for the special slots, back-end order */
    const char *undef_why;      /* NULL if nothing is undefined           */
    unsigned timeout_s;         /* 0: default                             */
    /* Position-dependent results: bit n set means GPR slot n of the final
     * state is written to the trace minus the address of the instruction
     * under test (used for PC-relative address computations). */
    uint64_t pcrel_gpr;
};

/* ---- back end interface ------------------------------------------------ */
extern const char *const hx_arch_name;          /* "ppc64le", "aarch64"    */
extern const char *const hx_arch_isa;           /* "Power ISA 3.0"          */
extern const int hx_arch_ngpr;                  /* GPR slots 0..n-1         */
extern const int hx_arch_nspecial;              /* slots n..n+k-1           */
extern const char *const hx_arch_special_names[];
/* Refuse to run on a CPU lacking what the instruction table needs.
 * Returns 0 if fine, else writes a reason. */
int  hx_arch_check_cpu(char *why, size_t n);
/* Extra header members (JSON fragment starting with a comma, or empty). */
void hx_arch_header_extra(FILE *f);
/* Write the code for one test into `code` (cap bytes); the block will be at
 * address `blk`.  Returns bytes used, sets *test_off to the offset of the
 * instruction under test.  */
size_t hx_arch_build(const struct hx_test *t, void *code, size_t cap,
                     const struct hx_block *blk, size_t *test_off);
void hx_arch_flush_icache(void *p, size_t n);
/* Enter generated code.  Returns only if the test returned normally. */
void hx_arch_enter(void *code, struct hx_block *blk);
/* Signal entry stub (assembly) and what it needs. */
void hx_arch_sig_stub(int, void *, void *);
void hx_arch_sig_prepare(void);
void hx_arch_sig_capture(void *ucontext, struct hx_fault *f);
/* Generate every test, calling emit() for each (ids assigned by emit). */
struct hx_rng;
typedef void (*hx_emit_fn)(struct hx_test *t, void *ctx);
void hx_arch_generate(struct hx_rng *rng, const char *only, hx_emit_fn emit, void *ctx);
/* Self-validation of the trampoline; returns number of failures. */
int  hx_arch_selftest(struct hx_rng *rng, FILE *log, FILE *trace);

/* ---- common services ---------------------------------------------------- */
struct hx_rng { uint64_t s; };
void     hx_rng_seed(struct hx_rng *g, uint64_t seed);
uint64_t hx_rng_u64(struct hx_rng *g);
uint64_t hx_rng_below(struct hx_rng *g, uint64_t n);   /* 0..n-1 */

enum hx_outcome { HX_OK, HX_FAULT, HX_TIMEOUT, HX_KILLED, HX_HARNESS_ERROR };
struct hx_result {
    enum hx_outcome outcome;
    int kill_signal;            /* HX_KILLED                               */
    const char *detail;         /* HX_HARNESS_ERROR                        */
    struct hx_state in;         /* as actually used (base register filled) */
    struct hx_state out;
    struct hx_fault fault;
    uint64_t test_pc, code_base;
};
void hx_iso_init(void);                         /* mappings, signal mask   */
uint64_t hx_iso_block_addr(void);
void hx_iso_run(const struct hx_test *t, struct hx_result *res);
/* Copy of the code generated for a test (for inspection); returns bytes. */
size_t hx_iso_dump_code(const struct hx_test *t, void *buf, size_t cap);

void hx_trace_header(FILE *f, uint64_t seed, const char *note);
void hx_trace_test(FILE *f, const struct hx_test *t, const struct hx_result *r);
void hx_trace_footer(FILE *f, uint64_t n, const uint64_t counts[5]);
const char *hx_signal_name(int signo);
#endif
