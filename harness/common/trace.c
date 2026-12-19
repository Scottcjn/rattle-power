// Copyright 2026 Elyan Labs
// SPDX-License-Identifier: GPL-3.0-or-later
/* Trace writer: JSON Lines, described in TRACE_FORMAT.md. */
#define _GNU_SOURCE
#include "hx.h"
#include <string.h>
#include <sys/utsname.h>
#include <time.h>
#include <unistd.h>

static void json_str(FILE *f, const char *s)
{
    fputc('"', f);
    for (; *s; s++) {
        unsigned char c = (unsigned char)*s;
        if (c == '"' || c == '\\') { fputc('\\', f); fputc(c, f); }
        else if (c < 0x20) fprintf(f, "\\u%04x", c);
        else fputc(c, f);
    }
    fputc('"', f);
}

/* First value of a "key : value" line of /proc/cpuinfo, or "". */
static void cpuinfo_field(const char *key, char *out, size_t n)
{
    out[0] = 0;
    FILE *f = fopen("/proc/cpuinfo", "r");
    if (!f) return;
    char line[512];
    size_t kl = strlen(key);
    while (fgets(line, sizeof line, f)) {
        if (strncmp(line, key, kl) != 0) continue;
        const char *p = line + kl;
        while (*p == ' ' || *p == '\t') p++;
        if (*p != ':') continue;
        p++;
        while (*p == ' ' || *p == '\t') p++;
        size_t l = strcspn(p, "\n");
        if (l >= n) l = n - 1;
        memcpy(out, p, l);
        out[l] = 0;
        break;
    }
    fclose(f);
}

static void state_json(FILE *f, const struct hx_state *s)
{
    fputs("{\"gpr\":[", f);
    for (int i = 0; i < hx_arch_ngpr; i++)
        fprintf(f, "%s\"0x%016llx\"", i ? "," : "", (unsigned long long)s->r[i]);
    fputc(']', f);
    for (int i = 0; i < hx_arch_nspecial; i++)
        fprintf(f, ",\"%s\":\"0x%016llx\"", hx_arch_special_names[i],
                (unsigned long long)s->r[hx_arch_ngpr + i]);
    fputc('}', f);
}

void hx_trace_header(FILE *f, uint64_t seed, const char *note)
{
    struct utsname u;
    char buf[1024], date[40];
    time_t now = time(NULL);
    struct tm tm;
    gmtime_r(&now, &tm);
    strftime(date, sizeof date, "%Y-%m-%dT%H:%M:%SZ", &tm);
    uname(&u);
    fprintf(f, "{\"type\":\"header\",\"format\":\"%s\",\"harness\":", HX_TRACE_FORMAT);
    json_str(f, HX_VERSION);
    fprintf(f, ",\"arch\":\"%s\",\"isa\":", hx_arch_name);
    json_str(f, hx_arch_isa);
    static const char *const keys[] = { "cpu", "revision", "model", "platform", "machine", "firmware", "model name",
        /* aarch64 */ "CPU implementer", "CPU architecture", "CPU variant", "CPU part", "CPU revision", "Features", NULL };
    fputs(",\"cpuinfo\":{", f);
    int first = 1;
    for (int i = 0; keys[i]; i++) {
        cpuinfo_field(keys[i], buf, sizeof buf);
        if (!buf[0]) continue;
        if (!first) fputc(',', f);
        first = 0;
        json_str(f, keys[i]);
        fputc(':', f);
        json_str(f, buf);
    }
    fputs("},\"kernel\":{\"sysname\":", f);
    json_str(f, u.sysname);
    fputs(",\"release\":", f);
    json_str(f, u.release);
    fputs(",\"version\":", f);
    json_str(f, u.version);
    fputs(",\"machine\":", f);
    json_str(f, u.machine);
    fprintf(f, "},\"page_size\":%ld,\"seed\":\"0x%016llx\",\"date_utc\":\"%s\"",
            sysconf(_SC_PAGESIZE), (unsigned long long)seed, date);
    fprintf(f, ",\"block_addr\":\"0x%016llx\"", (unsigned long long)hx_iso_block_addr());
    fprintf(f, ",\"state\":{\"gpr_count\":%d,\"special\":[", hx_arch_ngpr);
    for (int i = 0; i < hx_arch_nspecial; i++)
        fprintf(f, "%s\"%s\"", i ? "," : "", hx_arch_special_names[i]);
    fputs("]}", f);
    hx_arch_header_extra(f);
    fputs(",\"note\":", f);
    json_str(f, note ? note : "");
    fputs("}\n", f);
}

static const char *const outcome_names[] = { "ok", "fault", "timeout", "killed", "harness_error" };

void hx_trace_test(FILE *f, const struct hx_test *t, const struct hx_result *r)
{
    fprintf(f, "{\"type\":\"test\",\"id\":%u,\"insn\":\"0x%08x\",\"mnem\":", t->id, t->insn);
    json_str(f, t->mnem);
    fputs(",\"asm\":", f);
    json_str(f, t->text);
    fprintf(f, ",\"ops\":%s,\"class\":", t->ops_json[0] ? t->ops_json : "{}");
    json_str(f, t->cls);
    fprintf(f, ",\"base\":%d,\"in\":", t->base);
    state_json(f, &r->in);
    fprintf(f, ",\"outcome\":\"%s\"", outcome_names[r->outcome]);
    if (r->outcome == HX_OK) {
        struct hx_state o = r->out;
        for (int i = 0; i < hx_arch_ngpr; i++)
            if (t->pcrel_gpr >> i & 1) o.r[i] -= r->test_pc;
        fputs(",\"out\":", f);
        state_json(f, &o);
    } else if (r->outcome == HX_FAULT) {
        const struct hx_fault *q = &r->fault;
        fprintf(f, ",\"fault\":{\"signal\":\"%s\",\"signo\":%d,\"si_code\":%d,"
                   "\"si_addr\":\"0x%016llx\",\"pc\":\"0x%016llx\",\"pc_offset\":%lld,"
                   "\"at_test_insn\":%s",
                hx_signal_name((int)q->signo), (int)q->signo, (int)(int64_t)q->sig_code,
                (unsigned long long)q->fault_addr, (unsigned long long)q->pc,
                (long long)(q->pc - r->test_pc),
                q->pc == r->test_pc ? "true" : "false");
        if (q->have_regs) {
            fputs(",\"regs\":", f);
            state_json(f, &q->regs);
        }
        fputc('}', f);
    } else if (r->outcome == HX_TIMEOUT || r->outcome == HX_KILLED) {
        fprintf(f, ",\"killed_by\":\"%s\"", hx_signal_name(r->kill_signal));
    } else {
        fputs(",\"detail\":", f);
        json_str(f, r->detail ? r->detail : "");
    }
    if (t->undef_why) {
        fputs(",\"undef\":{\"gpr\":[", f);
        int first = 1;
        for (int i = 0; i < hx_arch_ngpr; i++)
            if (t->undef_gpr >> i & 1) { fprintf(f, "%s%d", first ? "" : ",", i); first = 0; }
        fputc(']', f);
        for (int i = 0; i < hx_arch_nspecial && i < 4; i++)
            if (t->undef_special[i])
                fprintf(f, ",\"%s_mask\":\"0x%016llx\"", hx_arch_special_names[i],
                        (unsigned long long)t->undef_special[i]);
        fputs(",\"why\":", f);
        json_str(f, t->undef_why);
        fputc('}', f);
    }
    if (t->pcrel_gpr) {
        fputs(",\"pcrel\":{\"gpr\":[", f);
        int first = 1;
        for (int i = 0; i < hx_arch_ngpr; i++)
            if (t->pcrel_gpr >> i & 1) { fprintf(f, "%s%d", first ? "" : ",", i); first = 0; }
        fputs("]}", f);
    }
    fputs("}\n", f);
}

void hx_trace_footer(FILE *f, uint64_t n, const uint64_t c[5])
{
    fprintf(f, "{\"type\":\"footer\",\"records\":%llu,\"ok\":%llu,\"fault\":%llu,"
               "\"timeout\":%llu,\"killed\":%llu,\"harness_error\":%llu}\n",
            (unsigned long long)n, (unsigned long long)c[0], (unsigned long long)c[1],
            (unsigned long long)c[2], (unsigned long long)c[3], (unsigned long long)c[4]);
}
