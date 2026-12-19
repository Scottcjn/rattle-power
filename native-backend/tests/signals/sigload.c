// Copyright 2026 Elyan Labs
// SPDX-License-Identifier: GPL-3.0-or-later
/* sigload.c: runs one of this backend's executables inside a process that already has a signal
   handler and a timer, to test that nothing the generated code needs lies below its stack
   pointer. A Rattle program cannot install a handler itself (upstream's runtime has none, and
   its own x86-64 Spawn keeps two words below the stack pointer), so the handler has to come from
   outside: exec would drop it, so this loads the executable itself.

     sigload MICROSECONDS PROGRAM [ARGUMENT]...

   It maps the program's three loadable segments, makes a fresh 16 MiB stack with the arguments
   and an auxiliary vector as Linux would, starts a timer that sends SIGALRM every MICROSECONDS,
   and jumps to the program's entry. The handler runs on the program's own stack (no alternate
   stack), where Linux puts its frame below the interrupted stack pointer. It then also fills
   with 0xA5 the bytes just below the interrupted stack pointer that Linux may have skipped (the
   288 bytes that POWER's ABI lets a function use there), and 4096 bytes of its own frame.
   A child process runs the program; the parent prints how many signals were handled and passes
   the program's status on.

   The handler runs with the program's registers. On POWER the program's thread register is r13,
   which is also where C keeps its thread pointer, so the handler must not touch thread-local
   state: no stack protector (it reads its canary through r13) and no library calls.

   Build: gcc -O1 -static -fno-stack-protector -o sigload sigload.c */
#define _GNU_SOURCE
#include <elf.h>
#include <fcntl.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/time.h>
#include <sys/wait.h>
#include <ucontext.h>
#include <unistd.h>

static volatile long *handled;
static uintptr_t program_start, program_end;

static void handler(int number, siginfo_t *info, void *context) {
    ucontext_t *uc = context;
    volatile unsigned char own[4096];
    (void)number; (void)info;
    for (unsigned i = 0; i < sizeof own; i++) own[i] = 0xA5;
#if defined(__powerpc64__)
    /* Only where the program's own code was interrupted: this loader's C code may use those bytes. */
    uintptr_t pc = uc->uc_mcontext.gp_regs[32];
    if (pc >= program_start && pc < program_end) {
        volatile unsigned char *below = (volatile unsigned char *)(uc->uc_mcontext.gp_regs[1] - 288);
        for (unsigned i = 0; i < 288; i++) below[i] = 0xA5;
        ++handled[1];
    }
#else
    /* On AArch64 Linux's own frame starts right below the stack pointer. This counts how often
       the program's own code was interrupted with a stack pointer that isn't a multiple of 16. */
    if (uc->uc_mcontext.pc >= program_start && uc->uc_mcontext.pc < program_end) {
        ++handled[2];
        if (uc->uc_mcontext.sp % 16 != 0) ++handled[3];
    }
#endif
    ++handled[0];
}

static void die(const char *what) { perror(what); exit(125); }

int main(int argc, char **argv) {
    if (argc < 3) { fprintf(stderr, "usage: sigload MICROSECONDS PROGRAM [ARGUMENT]...\n"); return 125; }
    long interval = atol(argv[1]);
    handled = mmap(NULL, 65536, PROT_READ | PROT_WRITE, MAP_SHARED | MAP_ANONYMOUS, -1, 0);
    if (handled == MAP_FAILED) die("mmap");
    pid_t child = fork();
    if (child < 0) die("fork");
    if (child > 0) {
        int status = 0;
        waitpid(child, &status, 0);
        fprintf(stderr, "sigload: %ld signals handled, %ld of them with the 288 bytes below the stack pointer overwritten\n", handled[0], handled[1]);
        if (handled[2]) fprintf(stderr, "sigload: %ld in the program's code, %ld of those with a stack pointer off 16\n", handled[2], handled[3]);
        if (WIFSIGNALED(status)) { fprintf(stderr, "sigload: the program died of signal %d\n", WTERMSIG(status)); return 128 + WTERMSIG(status); }
        return WEXITSTATUS(status);
    }

    int file = open(argv[2], O_RDONLY);
    if (file < 0) die(argv[2]);
    Elf64_Ehdr header;
    if (pread(file, &header, sizeof header, 0) != sizeof header) die("read");
    Elf64_Phdr parts[16];
    if (header.e_phnum > 16) { fprintf(stderr, "too many segments\n"); exit(125); }
    if (pread(file, parts, header.e_phnum * sizeof parts[0], header.e_phoff) != (ssize_t)(header.e_phnum * sizeof parts[0])) die("read");
    uint64_t end = 0;
    for (int i = 0; i < header.e_phnum; i++)
        if (parts[i].p_type == PT_LOAD && parts[i].p_vaddr + parts[i].p_memsz > end) end = parts[i].p_vaddr + parts[i].p_memsz;
    end = (end + 65535) & ~65535ul;
    unsigned char *base = mmap(NULL, end + 65536, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (base == MAP_FAILED) die("mmap");
    base = (unsigned char *)(((uintptr_t)base + 65535) & ~65535ul);
    for (int i = 0; i < header.e_phnum; i++) {
        if (parts[i].p_type != PT_LOAD) continue;
        uint64_t size = (parts[i].p_memsz + 65535) & ~65535ul;
        unsigned char *at = base + parts[i].p_vaddr;
        if (mmap(at, size, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED, -1, 0) == MAP_FAILED) die("mmap");
        if (pread(file, at, parts[i].p_filesz, parts[i].p_offset) != (ssize_t)parts[i].p_filesz) die("read");
        int allow = (parts[i].p_flags & PF_R ? PROT_READ : 0) | (parts[i].p_flags & PF_W ? PROT_WRITE : 0) | (parts[i].p_flags & PF_X ? PROT_EXEC : 0);
        if (mprotect(at, size, allow)) die("mprotect");
    }
    close(file);
    program_start = (uintptr_t)base;
    program_end = (uintptr_t)base + end;

    /* The stack: the texts lie 256 KiB under the top, the vector under them. */
    size_t room = 16ul << 20;
    unsigned char *stack = mmap(NULL, room, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (stack == MAP_FAILED) die("mmap");
    unsigned char *text = stack + room - (256 << 10);
    int count = argc - 2;
    uint64_t *vector = (uint64_t *)(text - 4096);
    vector = (uint64_t *)((uintptr_t)vector & ~15ul);
    int at = 0;
    vector[at++] = count;
    for (int i = 0; i < count; i++) {
        size_t length = strlen(argv[2 + i]) + 1;
        memcpy(text, argv[2 + i], length);
        vector[at++] = (uint64_t)text;
        text += length;
    }
    vector[at++] = 0;
    memcpy(text, "LAB=1", 6);
    vector[at++] = (uint64_t)text;
    vector[at++] = 0;
    vector[at++] = AT_PAGESZ; vector[at++] = sysconf(_SC_PAGESIZE);
    vector[at++] = AT_NULL; vector[at++] = 0;

    struct sigaction action;
    memset(&action, 0, sizeof action);
    action.sa_sigaction = handler;
    action.sa_flags = SA_SIGINFO | SA_RESTART;
    if (sigaction(SIGALRM, &action, NULL)) die("sigaction");
    if (interval > 0) {
        struct itimerval timer = { { 0, interval }, { 0, interval } };
        if (setitimer(ITIMER_REAL, &timer, NULL)) die("setitimer");
    }

    /* Fixed registers, so that neither value is in a register that the jump itself writes. */
#if defined(__powerpc64__)
    register uint64_t *stack_pointer __asm__("r14") = vector;
    register void *entry __asm__("r15") = base + header.e_entry;
    __asm__ volatile("mr 12, 15\n\tmtctr 15\n\tmr 1, 14\n\tli 3, 0\n\tbctr" : : "r"(stack_pointer), "r"(entry));
#elif defined(__aarch64__)
    register uint64_t *stack_pointer __asm__("x9") = vector;
    register void *entry __asm__("x10") = base + header.e_entry;
    __asm__ volatile("mov sp, x9\n\tmov x0, #0\n\tbr x10" : : "r"(stack_pointer), "r"(entry));
#else
#error "only for 64-bit POWER and AArch64"
#endif
    return 125;
}
