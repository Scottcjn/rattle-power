// Copyright 2026 Elyan Labs
// SPDX-License-Identifier: GPL-3.0-or-later
/* abi_behaviour.c: asks Linux itself whether the numbers in src/Abi.antt and src/Numbers.antt
   mean what the tables say, with the numbers written out here and no kernel header for them.
   Run it in an empty scratch directory. It prints one line for each check, and ends with the
   count of failures as its status. Build: gcc -o abi_behaviour abi_behaviour.c */
#define _GNU_SOURCE
#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

#if defined(__powerpc64__)
#define NR_OPENAT 286
#define NR_FSTAT 108
#define NR_NEWFSTATAT 291
#define NR_FCNTL 55
#define B_DIRECT 17
#define B_LARGEFILE 16
#define B_DIRECTORY 14
#define B_NOFOLLOW 15
#define AT_NLINK 16
#define SZ_NLINK 8
#define AT_MODE 24
#define AT_UID 28
#define AT_GID 32
#define AT_RDEV 40
#define AT_BLKSIZE 56
#define SZ_BLKSIZE 8
#define STAT_BYTES 144
#elif defined(__aarch64__)
#define NR_OPENAT 56
#define NR_FSTAT 80
#define NR_NEWFSTATAT 79
#define NR_FCNTL 25
#define B_DIRECT 16
#define B_LARGEFILE 17
#define B_DIRECTORY 14
#define B_NOFOLLOW 15
#define AT_NLINK 20
#define SZ_NLINK 4
#define AT_MODE 16
#define AT_UID 24
#define AT_GID 28
#define AT_RDEV 32
#define AT_BLKSIZE 56
#define SZ_BLKSIZE 4
#define STAT_BYTES 128
#else
#error "only for 64-bit POWER and AArch64"
#endif

static int failures;
static void check(const char *what, int ok) { printf("%s %s\n", ok ? "ok  " : "FAIL", what); if (!ok) failures++; }
static uint64_t field(const unsigned char *bytes, int at, int size) { uint64_t v = 0; memcpy(&v, bytes + at, size); return v; }

int main(void) {
    const long cwd = -100;
    long file = syscall(NR_OPENAT, cwd, "plain", 0102 | 0400, 0644); /* O_RDWR | O_CREAT | O_NOCTTY */
    check("openat makes a file", file >= 0);
    check("write", write(file, "12345", 5) == 5);
    check("mkdir", mkdir("folder", 0755) == 0);
    check("symlink", symlink("plain", "link") == 0);

    long got = syscall(NR_OPENAT, cwd, "plain", 1L << B_DIRECTORY, 0);
    check("O_DIRECTORY refuses a file with ENOTDIR", got == -1 && errno == ENOTDIR);
    got = syscall(NR_OPENAT, cwd, "folder", 1L << B_DIRECTORY, 0);
    check("O_DIRECTORY opens a directory", got >= 0);
    got = syscall(NR_OPENAT, cwd, "link", 1L << B_NOFOLLOW, 0);
    check("O_NOFOLLOW refuses a link with ELOOP", got == -1 && errno == ELOOP);
    got = syscall(NR_OPENAT, cwd, "link", 0, 0);
    check("a link opens without it", got >= 0);
    long flags = syscall(NR_FCNTL, file, 3 /* F_GETFL */, 0);
    check("F_GETFL has O_LARGEFILE's bit, which Linux sets for a 64-bit program", flags >= 0 && (flags >> B_LARGEFILE & 1));
    check("F_GETFL has none of the other three bits", flags >= 0 && !(flags >> B_DIRECT & 1) && !(flags >> B_DIRECTORY & 1) && !(flags >> B_NOFOLLOW & 1));
    got = syscall(NR_OPENAT, cwd, "plain", 1L << B_DIRECT, 0);
    if (got >= 0) {
        flags = syscall(NR_FCNTL, got, 3, 0);
        check("O_DIRECT's bit comes back from F_GETFL", flags >= 0 && (flags >> B_DIRECT & 1));
    } else printf("skip O_DIRECT: this file system refuses it (errno %d)\n", errno);

    unsigned char raw[256];
    struct stat libc;
    memset(raw, 0xEE, sizeof raw);
    check("fstat", syscall(NR_FSTAT, file, raw) == 0 && fstat((int)file, &libc) == 0);
    check("nothing is written past the struct", raw[STAT_BYTES] == 0xEE && raw[STAT_BYTES + 7] == 0xEE);
    check("st_dev", field(raw, 0, 8) == libc.st_dev);
    check("st_ino", field(raw, 8, 8) == libc.st_ino);
    check("st_nlink", field(raw, AT_NLINK, SZ_NLINK) == libc.st_nlink && libc.st_nlink == 1);
    check("st_mode", field(raw, AT_MODE, 4) == libc.st_mode && (libc.st_mode & 0170000) == 0100000);
    check("st_uid", field(raw, AT_UID, 4) == libc.st_uid);
    check("st_gid", field(raw, AT_GID, 4) == libc.st_gid);
    check("st_rdev", field(raw, AT_RDEV, 8) == libc.st_rdev);
    check("st_size", field(raw, 48, 8) == 5);
    check("st_blksize", field(raw, AT_BLKSIZE, SZ_BLKSIZE) == (uint64_t)libc.st_blksize);
    check("st_blocks", field(raw, 64, 8) == (uint64_t)libc.st_blocks);
    check("st_atime", field(raw, 72, 8) == (uint64_t)libc.st_atim.tv_sec && field(raw, 80, 8) == (uint64_t)libc.st_atim.tv_nsec);
    check("st_mtime", field(raw, 88, 8) == (uint64_t)libc.st_mtim.tv_sec && field(raw, 96, 8) == (uint64_t)libc.st_mtim.tv_nsec);
    check("st_ctime", field(raw, 104, 8) == (uint64_t)libc.st_ctim.tv_sec && field(raw, 112, 8) == (uint64_t)libc.st_ctim.tv_nsec);
    memset(raw, 0xEE, sizeof raw);
    check("newfstatat of the directory", syscall(NR_NEWFSTATAT, cwd, "folder", raw, 0) == 0 && (field(raw, AT_MODE, 4) & 0170000) == 0040000);
    printf("%d failures\n", failures);
    return failures;
}
