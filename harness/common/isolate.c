// Copyright 2026 Elyan Labs
// SPDX-License-Identifier: GPL-3.0-or-later
/* Process isolation: each test runs in its own forked child.
 *
 * Parent, once:
 *   - a shared anonymous block page (struct hx_block) between two PROT_NONE
 *     guard regions; the child reports through it;
 *   - a private code region between two PROT_NONE guard regions.
 * Child, per test:
 *   - alternate signal stack + handlers for SIGILL/SIGSEGV/SIGBUS/SIGFPE/
 *     SIGTRAP (the handler records the fault in the block and exits);
 *   - alarm() as an in-child wall-clock limit;
 *   - writes the code, makes it read+execute only, flushes the instruction
 *     cache, enters it.
 * Parent waits with its own wall-clock limit and kills the child if needed.
 */
#define _GNU_SOURCE
#include "hx.h"
#include <errno.h>
#include <signal.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

static struct hx_block *g_blk;
static uint8_t *g_code;
static size_t g_page, g_code_len;
static unsigned g_default_timeout = 5;

/* Preferred addresses, so that the block pointer (which is the value of one
 * register in every test) is the same from run to run.  Only a preference:
 * if the address is taken we fall back to wherever the kernel puts us. */
#define HX_BLOCK_HINT 0x0000100000000000ULL
#define HX_CODE_HINT  0x0000100010000000ULL

static void *guarded_map(uint64_t hint, size_t len, int shared)
{
    size_t total = len + 2 * g_page;
    int flags = MAP_ANONYMOUS | (shared ? MAP_SHARED : MAP_PRIVATE);
    void *p = MAP_FAILED;
#ifdef MAP_FIXED_NOREPLACE
    p = mmap((void *)hint, total, PROT_NONE, flags | MAP_FIXED_NOREPLACE, -1, 0);
    if (p != MAP_FAILED && p != (void *)hint) { munmap(p, total); p = MAP_FAILED; }
#endif
    if (p == MAP_FAILED)
        p = mmap(NULL, total, PROT_NONE, flags, -1, 0);
    if (p == MAP_FAILED) { perror("hx: mmap"); exit(2); }
    uint8_t *mid = (uint8_t *)p + g_page;
    if (mprotect(mid, len, PROT_READ | PROT_WRITE)) { perror("hx: mprotect"); exit(2); }
    return mid;
}

void hx_iso_init(void)
{
    g_page = (size_t)sysconf(_SC_PAGESIZE);
    size_t blen = (sizeof(struct hx_block) + g_page - 1) / g_page * g_page;
    g_blk = guarded_map(HX_BLOCK_HINT, blen, 1);
    g_code_len = g_page;
    g_code = guarded_map(HX_CODE_HINT, g_code_len, 0);
    sigset_t m;
    sigemptyset(&m);
    sigaddset(&m, SIGCHLD);
    sigprocmask(SIG_BLOCK, &m, NULL);     /* collected with sigtimedwait */
}

uint64_t hx_iso_block_addr(void) { return (uint64_t)(uintptr_t)g_blk; }

/* Called from the assembly signal stub once it has re-established the
 * registers C code depends on. */
void hx_sig_c(int signo, siginfo_t *si, void *uc);
void hx_sig_c(int signo, siginfo_t *si, void *uc)
{
    struct hx_fault *f = &g_blk->fault;
    f->signo = (uint64_t)signo;
    f->sig_code = (uint64_t)(int64_t)si->si_code;
    f->fault_addr = (uint64_t)(uintptr_t)si->si_addr;
    hx_arch_sig_capture(uc, f);
    g_blk->status = HX_ST_FAULT;
    _exit(0);
}

static void fill_block(const struct hx_test *t)
{
    memset(g_blk, 0, sizeof *g_blk);
    g_blk->in = t->in;
    if (t->base >= 0)
        g_blk->in.r[t->base] = hx_iso_block_addr();
    /* Poison the output so that a path which never stores is visible. */
    for (int i = 0; i < HX_STATE_SLOTS; i++)
        g_blk->out.r[i] = 0xDEAD0000DEAD0000ULL | (uint64_t)i;
    g_blk->code_base = (uint64_t)(uintptr_t)g_code;
}

static void child(const struct hx_test *t)
{
    static uint8_t altstack[1 << 16];
    stack_t ss = { .ss_sp = altstack, .ss_size = sizeof altstack, .ss_flags = 0 };
    if (sigaltstack(&ss, NULL)) _exit(70);
    struct sigaction sa;
    memset(&sa, 0, sizeof sa);
    sa.sa_sigaction = (void (*)(int, siginfo_t *, void *))hx_arch_sig_stub;
    sa.sa_flags = SA_SIGINFO | SA_ONSTACK | SA_NODEFER;
    sigemptyset(&sa.sa_mask);
    static const int sigs[] = { SIGILL, SIGSEGV, SIGBUS, SIGFPE, SIGTRAP };
    for (unsigned i = 0; i < sizeof sigs / sizeof sigs[0]; i++)
        if (sigaction(sigs[i], &sa, NULL)) _exit(71);
    hx_arch_sig_prepare();

    size_t off = 0;
    size_t n = hx_arch_build(t, g_code, g_code_len, g_blk, &off);
    if (n == 0 || n > g_code_len) _exit(72);
    g_blk->test_pc = (uint64_t)(uintptr_t)g_code + off;
    if (mprotect(g_code, g_code_len, PROT_READ | PROT_EXEC)) _exit(73);
    hx_arch_flush_icache(g_code, n);

    alarm(t->timeout_s ? t->timeout_s : g_default_timeout);
    g_blk->status = HX_ST_ENTERED;
    hx_arch_enter(g_code, g_blk);
    g_blk->status = HX_ST_RETURNED;
    _exit(0);
}

size_t hx_iso_dump_code(const struct hx_test *t, void *buf, size_t cap)
{
    size_t off = 0;
    fill_block(t);
    size_t n = hx_arch_build(t, g_code, g_code_len, g_blk, &off);
    if (n > cap) n = cap;
    memcpy(buf, g_code, n);
    return n;
}

void hx_iso_run(const struct hx_test *t, struct hx_result *res)
{
    memset(res, 0, sizeof *res);
    fill_block(t);
    res->in = g_blk->in;
    fflush(NULL);
    pid_t pid = fork();
    if (pid < 0) { res->outcome = HX_HARNESS_ERROR; res->detail = "fork failed"; return; }
    if (pid == 0) child(t);

    unsigned limit = (t->timeout_s ? t->timeout_s : g_default_timeout) + 3;
    struct timespec t0, now;
    clock_gettime(CLOCK_MONOTONIC, &t0);
    sigset_t m;
    sigemptyset(&m);
    sigaddset(&m, SIGCHLD);
    int status = 0, killed_by_parent = 0;
    for (;;) {
        pid_t w = waitpid(pid, &status, WNOHANG);
        if (w == pid) break;
        if (w < 0 && errno != EINTR) { res->outcome = HX_HARNESS_ERROR; res->detail = "waitpid failed"; return; }
        clock_gettime(CLOCK_MONOTONIC, &now);
        if ((unsigned)(now.tv_sec - t0.tv_sec) >= limit) {
            kill(pid, SIGKILL);
            killed_by_parent = 1;
            waitpid(pid, &status, 0);
            break;
        }
        struct timespec ts = { .tv_sec = 1, .tv_nsec = 0 };
        sigtimedwait(&m, NULL, &ts);
    }

    res->test_pc = g_blk->test_pc;
    res->code_base = g_blk->code_base;
    res->out = g_blk->out;
    res->fault = g_blk->fault;
    if (killed_by_parent || (WIFSIGNALED(status) && WTERMSIG(status) == SIGALRM)) {
        res->outcome = HX_TIMEOUT;
        res->kill_signal = killed_by_parent ? SIGKILL : SIGALRM;
    } else if (WIFSIGNALED(status)) {
        res->outcome = HX_KILLED;
        res->kill_signal = WTERMSIG(status);
    } else if (WIFEXITED(status) && WEXITSTATUS(status) == 0 && g_blk->status == HX_ST_FAULT) {
        res->outcome = HX_FAULT;
    } else if (WIFEXITED(status) && WEXITSTATUS(status) == 0 && g_blk->status == HX_ST_RETURNED) {
        if (g_blk->done != HX_DONE_MAGIC) {
            res->outcome = HX_HARNESS_ERROR; res->detail = "returned without completion mark";
        } else if (t->base >= 0 && g_blk->out.r[t->base] != hx_iso_block_addr()) {
            res->outcome = HX_HARNESS_ERROR; res->detail = "base register changed";
        } else {
            res->outcome = HX_OK;
        }
    } else {
        res->outcome = HX_HARNESS_ERROR;
        res->detail = "child exited abnormally";
        res->kill_signal = WIFEXITED(status) ? WEXITSTATUS(status) : -1;
    }
}

const char *hx_signal_name(int s)
{
    switch (s) {
    case SIGILL: return "SIGILL";
    case SIGSEGV: return "SIGSEGV";
    case SIGBUS: return "SIGBUS";
    case SIGFPE: return "SIGFPE";
    case SIGTRAP: return "SIGTRAP";
    case SIGALRM: return "SIGALRM";
    case SIGKILL: return "SIGKILL";
    default: return "SIG?";
    }
}
