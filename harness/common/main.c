// Copyright 2026 Elyan Labs
// SPDX-License-Identifier: GPL-3.0-or-later
/* hx driver. */
#define _GNU_SOURCE
#include "hx.h"
#include <stdlib.h>
#include <string.h>

struct run_ctx {
    FILE *trace;
    int list_only;
    uint64_t limit, n;
    uint64_t counts[5];
    uint32_t next_id;
};

static void emit(struct hx_test *t, void *vctx)
{
    struct run_ctx *c = vctx;
    t->id = c->next_id++;
    if (c->limit && c->n >= c->limit) return;
    c->n++;
    if (c->list_only) {
        /* id, word, mnemonic, text: input of the binutils cross-check */
        fprintf(c->trace, "%u\t%08x\t%s\t%s\n", t->id, t->insn, t->mnem, t->text);
        return;
    }
    struct hx_result r;
    hx_iso_run(t, &r);
    c->counts[r.outcome]++;
    hx_trace_test(c->trace, t, &r);
}

static struct hx_test grab_first;
static int grab_have;
static void grab(struct hx_test *t, void *x)
{
    (void)x;
    if (!grab_have) { grab_first = *t; grab_have = 1; }
}

static void usage(void)
{
    fputs(
"usage: hx [options]\n"
"  --seed N        RNG seed (default 1; recorded in the header)\n"
"  --out FILE      trace output (default stdout)\n"
"  --only MNEM     generate only this table row (e.g. 'addo.')\n"
"  --limit N       stop after N tests\n"
"  --list          do not execute; print id, word, mnemonic, text (TSV)\n"
"  --selftest      validate the trampoline and fault path, then exit\n"
"  --dump-code F   write the generated code of the first selected test to F\n"
"  --note TEXT     free text stored in the header (e.g. 'qemu-user smoke test')\n"
"  --force         run even if the CPU check fails\n", stderr);
}

int main(int argc, char **argv)
{
    uint64_t seed = 1;
    const char *out = NULL, *only = NULL, *note = NULL, *dump = NULL;
    int list = 0, selftest = 0, force = 0;
    uint64_t limit = 0;
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        const char *v = i + 1 < argc ? argv[i + 1] : NULL;
        if (!strcmp(a, "--seed") && v) { seed = strtoull(v, NULL, 0); i++; }
        else if (!strcmp(a, "--out") && v) { out = v; i++; }
        else if (!strcmp(a, "--only") && v) { only = v; i++; }
        else if (!strcmp(a, "--limit") && v) { limit = strtoull(v, NULL, 0); i++; }
        else if (!strcmp(a, "--note") && v) { note = v; i++; }
        else if (!strcmp(a, "--dump-code") && v) { dump = v; i++; }
        else if (!strcmp(a, "--list")) list = 1;
        else if (!strcmp(a, "--selftest")) selftest = 1;
        else if (!strcmp(a, "--force")) force = 1;
        else { usage(); return 2; }
    }
    struct hx_rng rng;
    hx_rng_seed(&rng, seed);
    FILE *f = stdout;
    if (out && !(f = fopen(out, "w"))) { perror(out); return 2; }

    if (!list) {
        char why[200];
        if (hx_arch_check_cpu(why, sizeof why)) {
            fprintf(stderr, "hx: CPU check failed: %s%s\n", why, force ? " (continuing: --force)" : "");
            if (!force) return 3;
        }
    }
    hx_iso_init();

    if (selftest) {
        if (out) hx_trace_header(f, seed, note);
        int bad = hx_arch_selftest(&rng, stderr, out ? f : NULL);
        fprintf(stderr, "selftest: %s (%d failure%s)\n", bad ? "FAILED" : "PASSED", bad, bad == 1 ? "" : "s");
        return bad ? 1 : 0;
    }

    struct run_ctx c = { .trace = f, .list_only = list || dump, .limit = limit };
    if (dump) {
        /* generate, keep the first test, dump its code */
        hx_arch_generate(&rng, only, grab, NULL);
        if (!grab_have) { fputs("hx: no test selected\n", stderr); return 2; }
        uint8_t buf[4096];
        size_t n = hx_iso_dump_code(&grab_first, buf, sizeof buf);
        FILE *d = fopen(dump, "wb");
        if (!d) { perror(dump); return 2; }
        fwrite(buf, 1, n, d);
        fclose(d);
        fprintf(stderr, "hx: %zu bytes of code for '%s' (base r%d) written to %s\n", n, grab_first.text, grab_first.base, dump);
        return 0;
    }
    if (!list) hx_trace_header(f, seed, note);
    hx_arch_generate(&rng, only, emit, &c);
    if (!list) {
        hx_trace_footer(f, c.n, c.counts);
        fprintf(stderr, "hx: %llu tests: ok=%llu fault=%llu timeout=%llu killed=%llu harness_error=%llu\n",
                (unsigned long long)c.n, (unsigned long long)c.counts[0], (unsigned long long)c.counts[1],
                (unsigned long long)c.counts[2], (unsigned long long)c.counts[3], (unsigned long long)c.counts[4]);
    }
    if (f != stdout) fclose(f);
    return (c.counts[2] || c.counts[3] || c.counts[4]) ? 4 : 0;
}
