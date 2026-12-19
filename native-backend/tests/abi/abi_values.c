// Copyright 2026 Elyan Labs
// SPDX-License-Identifier: GPL-3.0-or-later
/* abi_values.c: prints, from the system's own kernel headers, each number that the native runtime
   takes as given: system call numbers, open flags, the layout of struct stat and of the kernel's
   struct sigaction, and the flags for clone, mmap and futex. Build: gcc -o abi_values abi_values.c
   Only kernel (uapi) headers are included besides stdio and stddef, so the values are the system
   call interface's and not a C library's. */
#include <stdio.h>
#include <stddef.h>
#include <asm/unistd.h>
#include <asm/fcntl.h>
#include <linux/fcntl.h>
#include <asm/stat.h>
#include <linux/sched.h>
#include <asm/signal.h>
#include <asm/mman.h>
#include <linux/mman.h>
#include <linux/futex.h>
#include <asm/resource.h>
#include <asm/termios.h>
#include <asm/ioctls.h>
#include <asm/socket.h>

int main(void) {
#ifdef __NR_read
  printf("nr read %d\n", (int)__NR_read);
#else
  printf("nr read none\n");
#endif
#ifdef __NR_write
  printf("nr write %d\n", (int)__NR_write);
#else
  printf("nr write none\n");
#endif
#ifdef __NR_openat
  printf("nr openat %d\n", (int)__NR_openat);
#else
  printf("nr openat none\n");
#endif
#ifdef __NR_openat2
  printf("nr openat2 %d\n", (int)__NR_openat2);
#else
  printf("nr openat2 none\n");
#endif
#ifdef __NR_open
  printf("nr open %d\n", (int)__NR_open);
#else
  printf("nr open none\n");
#endif
#ifdef __NR_close
  printf("nr close %d\n", (int)__NR_close);
#else
  printf("nr close none\n");
#endif
#ifdef __NR_lseek
  printf("nr lseek %d\n", (int)__NR_lseek);
#else
  printf("nr lseek none\n");
#endif
#ifdef __NR_pread64
  printf("nr pread64 %d\n", (int)__NR_pread64);
#else
  printf("nr pread64 none\n");
#endif
#ifdef __NR_pwrite64
  printf("nr pwrite64 %d\n", (int)__NR_pwrite64);
#else
  printf("nr pwrite64 none\n");
#endif
#ifdef __NR_readv
  printf("nr readv %d\n", (int)__NR_readv);
#else
  printf("nr readv none\n");
#endif
#ifdef __NR_writev
  printf("nr writev %d\n", (int)__NR_writev);
#else
  printf("nr writev none\n");
#endif
#ifdef __NR_exit
  printf("nr exit %d\n", (int)__NR_exit);
#else
  printf("nr exit none\n");
#endif
#ifdef __NR_exit_group
  printf("nr exit_group %d\n", (int)__NR_exit_group);
#else
  printf("nr exit_group none\n");
#endif
#ifdef __NR_getpid
  printf("nr getpid %d\n", (int)__NR_getpid);
#else
  printf("nr getpid none\n");
#endif
#ifdef __NR_gettid
  printf("nr gettid %d\n", (int)__NR_gettid);
#else
  printf("nr gettid none\n");
#endif
#ifdef __NR_getppid
  printf("nr getppid %d\n", (int)__NR_getppid);
#else
  printf("nr getppid none\n");
#endif
#ifdef __NR_getuid
  printf("nr getuid %d\n", (int)__NR_getuid);
#else
  printf("nr getuid none\n");
#endif
#ifdef __NR_geteuid
  printf("nr geteuid %d\n", (int)__NR_geteuid);
#else
  printf("nr geteuid none\n");
#endif
#ifdef __NR_getgid
  printf("nr getgid %d\n", (int)__NR_getgid);
#else
  printf("nr getgid none\n");
#endif
#ifdef __NR_getegid
  printf("nr getegid %d\n", (int)__NR_getegid);
#else
  printf("nr getegid none\n");
#endif
#ifdef __NR_clock_gettime
  printf("nr clock_gettime %d\n", (int)__NR_clock_gettime);
#else
  printf("nr clock_gettime none\n");
#endif
#ifdef __NR_clock_getres
  printf("nr clock_getres %d\n", (int)__NR_clock_getres);
#else
  printf("nr clock_getres none\n");
#endif
#ifdef __NR_nanosleep
  printf("nr nanosleep %d\n", (int)__NR_nanosleep);
#else
  printf("nr nanosleep none\n");
#endif
#ifdef __NR_clock_nanosleep
  printf("nr clock_nanosleep %d\n", (int)__NR_clock_nanosleep);
#else
  printf("nr clock_nanosleep none\n");
#endif
#ifdef __NR_getrandom
  printf("nr getrandom %d\n", (int)__NR_getrandom);
#else
  printf("nr getrandom none\n");
#endif
#ifdef __NR_dup
  printf("nr dup %d\n", (int)__NR_dup);
#else
  printf("nr dup none\n");
#endif
#ifdef __NR_dup3
  printf("nr dup3 %d\n", (int)__NR_dup3);
#else
  printf("nr dup3 none\n");
#endif
#ifdef __NR_pipe2
  printf("nr pipe2 %d\n", (int)__NR_pipe2);
#else
  printf("nr pipe2 none\n");
#endif
#ifdef __NR_fsync
  printf("nr fsync %d\n", (int)__NR_fsync);
#else
  printf("nr fsync none\n");
#endif
#ifdef __NR_fdatasync
  printf("nr fdatasync %d\n", (int)__NR_fdatasync);
#else
  printf("nr fdatasync none\n");
#endif
#ifdef __NR_ftruncate
  printf("nr ftruncate %d\n", (int)__NR_ftruncate);
#else
  printf("nr ftruncate none\n");
#endif
#ifdef __NR_getcwd
  printf("nr getcwd %d\n", (int)__NR_getcwd);
#else
  printf("nr getcwd none\n");
#endif
#ifdef __NR_chdir
  printf("nr chdir %d\n", (int)__NR_chdir);
#else
  printf("nr chdir none\n");
#endif
#ifdef __NR_fchdir
  printf("nr fchdir %d\n", (int)__NR_fchdir);
#else
  printf("nr fchdir none\n");
#endif
#ifdef __NR_uname
  printf("nr uname %d\n", (int)__NR_uname);
#else
  printf("nr uname none\n");
#endif
#ifdef __NR_umask
  printf("nr umask %d\n", (int)__NR_umask);
#else
  printf("nr umask none\n");
#endif
#ifdef __NR_sync
  printf("nr sync %d\n", (int)__NR_sync);
#else
  printf("nr sync none\n");
#endif
#ifdef __NR_getdents64
  printf("nr getdents64 %d\n", (int)__NR_getdents64);
#else
  printf("nr getdents64 none\n");
#endif
#ifdef __NR_mkdirat
  printf("nr mkdirat %d\n", (int)__NR_mkdirat);
#else
  printf("nr mkdirat none\n");
#endif
#ifdef __NR_unlinkat
  printf("nr unlinkat %d\n", (int)__NR_unlinkat);
#else
  printf("nr unlinkat none\n");
#endif
#ifdef __NR_symlinkat
  printf("nr symlinkat %d\n", (int)__NR_symlinkat);
#else
  printf("nr symlinkat none\n");
#endif
#ifdef __NR_readlinkat
  printf("nr readlinkat %d\n", (int)__NR_readlinkat);
#else
  printf("nr readlinkat none\n");
#endif
#ifdef __NR_linkat
  printf("nr linkat %d\n", (int)__NR_linkat);
#else
  printf("nr linkat none\n");
#endif
#ifdef __NR_renameat2
  printf("nr renameat2 %d\n", (int)__NR_renameat2);
#else
  printf("nr renameat2 none\n");
#endif
#ifdef __NR_fchmod
  printf("nr fchmod %d\n", (int)__NR_fchmod);
#else
  printf("nr fchmod none\n");
#endif
#ifdef __NR_fchmodat
  printf("nr fchmodat %d\n", (int)__NR_fchmodat);
#else
  printf("nr fchmodat none\n");
#endif
#ifdef __NR_prlimit64
  printf("nr prlimit64 %d\n", (int)__NR_prlimit64);
#else
  printf("nr prlimit64 none\n");
#endif
#ifdef __NR_stat
  printf("nr stat %d\n", (int)__NR_stat);
#else
  printf("nr stat none\n");
#endif
#ifdef __NR_lstat
  printf("nr lstat %d\n", (int)__NR_lstat);
#else
  printf("nr lstat none\n");
#endif
#ifdef __NR_fstat
  printf("nr fstat %d\n", (int)__NR_fstat);
#else
  printf("nr fstat none\n");
#endif
#ifdef __NR_newfstatat
  printf("nr newfstatat %d\n", (int)__NR_newfstatat);
#else
  printf("nr newfstatat none\n");
#endif
#ifdef __NR_statx
  printf("nr statx %d\n", (int)__NR_statx);
#else
  printf("nr statx none\n");
#endif
#ifdef __NR_fstatfs
  printf("nr fstatfs %d\n", (int)__NR_fstatfs);
#else
  printf("nr fstatfs none\n");
#endif
#ifdef __NR_statfs
  printf("nr statfs %d\n", (int)__NR_statfs);
#else
  printf("nr statfs none\n");
#endif
#ifdef __NR_faccessat
  printf("nr faccessat %d\n", (int)__NR_faccessat);
#else
  printf("nr faccessat none\n");
#endif
#ifdef __NR_faccessat2
  printf("nr faccessat2 %d\n", (int)__NR_faccessat2);
#else
  printf("nr faccessat2 none\n");
#endif
#ifdef __NR_fcntl
  printf("nr fcntl %d\n", (int)__NR_fcntl);
#else
  printf("nr fcntl none\n");
#endif
#ifdef __NR_ioctl
  printf("nr ioctl %d\n", (int)__NR_ioctl);
#else
  printf("nr ioctl none\n");
#endif
#ifdef __NR_flock
  printf("nr flock %d\n", (int)__NR_flock);
#else
  printf("nr flock none\n");
#endif
#ifdef __NR_utimensat
  printf("nr utimensat %d\n", (int)__NR_utimensat);
#else
  printf("nr utimensat none\n");
#endif
#ifdef __NR_fchownat
  printf("nr fchownat %d\n", (int)__NR_fchownat);
#else
  printf("nr fchownat none\n");
#endif
#ifdef __NR_fallocate
  printf("nr fallocate %d\n", (int)__NR_fallocate);
#else
  printf("nr fallocate none\n");
#endif
#ifdef __NR_mmap
  printf("nr mmap %d\n", (int)__NR_mmap);
#else
  printf("nr mmap none\n");
#endif
#ifdef __NR_munmap
  printf("nr munmap %d\n", (int)__NR_munmap);
#else
  printf("nr munmap none\n");
#endif
#ifdef __NR_mremap
  printf("nr mremap %d\n", (int)__NR_mremap);
#else
  printf("nr mremap none\n");
#endif
#ifdef __NR_madvise
  printf("nr madvise %d\n", (int)__NR_madvise);
#else
  printf("nr madvise none\n");
#endif
#ifdef __NR_mprotect
  printf("nr mprotect %d\n", (int)__NR_mprotect);
#else
  printf("nr mprotect none\n");
#endif
#ifdef __NR_futex
  printf("nr futex %d\n", (int)__NR_futex);
#else
  printf("nr futex none\n");
#endif
#ifdef __NR_sched_yield
  printf("nr sched_yield %d\n", (int)__NR_sched_yield);
#else
  printf("nr sched_yield none\n");
#endif
#ifdef __NR_rt_sigaction
  printf("nr rt_sigaction %d\n", (int)__NR_rt_sigaction);
#else
  printf("nr rt_sigaction none\n");
#endif
#ifdef __NR_rt_sigprocmask
  printf("nr rt_sigprocmask %d\n", (int)__NR_rt_sigprocmask);
#else
  printf("nr rt_sigprocmask none\n");
#endif
#ifdef __NR_rt_sigreturn
  printf("nr rt_sigreturn %d\n", (int)__NR_rt_sigreturn);
#else
  printf("nr rt_sigreturn none\n");
#endif
#ifdef __NR_sysinfo
  printf("nr sysinfo %d\n", (int)__NR_sysinfo);
#else
  printf("nr sysinfo none\n");
#endif
#ifdef __NR_clone
  printf("nr clone %d\n", (int)__NR_clone);
#else
  printf("nr clone none\n");
#endif
#ifdef __NR_clone3
  printf("nr clone3 %d\n", (int)__NR_clone3);
#else
  printf("nr clone3 none\n");
#endif
#ifdef __NR_set_tid_address
  printf("nr set_tid_address %d\n", (int)__NR_set_tid_address);
#else
  printf("nr set_tid_address none\n");
#endif
#ifdef __NR_tgkill
  printf("nr tgkill %d\n", (int)__NR_tgkill);
#else
  printf("nr tgkill none\n");
#endif
#ifdef __NR_kill
  printf("nr kill %d\n", (int)__NR_kill);
#else
  printf("nr kill none\n");
#endif
#ifdef __NR_timer_create
  printf("nr timer_create %d\n", (int)__NR_timer_create);
#else
  printf("nr timer_create none\n");
#endif
#ifdef __NR_timer_settime
  printf("nr timer_settime %d\n", (int)__NR_timer_settime);
#else
  printf("nr timer_settime none\n");
#endif
#ifdef __NR_setitimer
  printf("nr setitimer %d\n", (int)__NR_setitimer);
#else
  printf("nr setitimer none\n");
#endif
#ifdef O_RDONLY
  printf("const O_RDONLY 0%lo\n", (unsigned long)(unsigned int)(O_RDONLY));
#else
  printf("const O_RDONLY none\n");
#endif
#ifdef O_WRONLY
  printf("const O_WRONLY 0%lo\n", (unsigned long)(unsigned int)(O_WRONLY));
#else
  printf("const O_WRONLY none\n");
#endif
#ifdef O_RDWR
  printf("const O_RDWR 0%lo\n", (unsigned long)(unsigned int)(O_RDWR));
#else
  printf("const O_RDWR none\n");
#endif
#ifdef O_ACCMODE
  printf("const O_ACCMODE 0%lo\n", (unsigned long)(unsigned int)(O_ACCMODE));
#else
  printf("const O_ACCMODE none\n");
#endif
#ifdef O_CREAT
  printf("const O_CREAT 0%lo\n", (unsigned long)(unsigned int)(O_CREAT));
#else
  printf("const O_CREAT none\n");
#endif
#ifdef O_EXCL
  printf("const O_EXCL 0%lo\n", (unsigned long)(unsigned int)(O_EXCL));
#else
  printf("const O_EXCL none\n");
#endif
#ifdef O_NOCTTY
  printf("const O_NOCTTY 0%lo\n", (unsigned long)(unsigned int)(O_NOCTTY));
#else
  printf("const O_NOCTTY none\n");
#endif
#ifdef O_TRUNC
  printf("const O_TRUNC 0%lo\n", (unsigned long)(unsigned int)(O_TRUNC));
#else
  printf("const O_TRUNC none\n");
#endif
#ifdef O_APPEND
  printf("const O_APPEND 0%lo\n", (unsigned long)(unsigned int)(O_APPEND));
#else
  printf("const O_APPEND none\n");
#endif
#ifdef O_NONBLOCK
  printf("const O_NONBLOCK 0%lo\n", (unsigned long)(unsigned int)(O_NONBLOCK));
#else
  printf("const O_NONBLOCK none\n");
#endif
#ifdef O_DSYNC
  printf("const O_DSYNC 0%lo\n", (unsigned long)(unsigned int)(O_DSYNC));
#else
  printf("const O_DSYNC none\n");
#endif
#ifdef FASYNC
  printf("const FASYNC 0%lo\n", (unsigned long)(unsigned int)(FASYNC));
#else
  printf("const FASYNC none\n");
#endif
#ifdef O_DIRECT
  printf("const O_DIRECT 0%lo\n", (unsigned long)(unsigned int)(O_DIRECT));
#else
  printf("const O_DIRECT none\n");
#endif
#ifdef O_LARGEFILE
  printf("const O_LARGEFILE 0%lo\n", (unsigned long)(unsigned int)(O_LARGEFILE));
#else
  printf("const O_LARGEFILE none\n");
#endif
#ifdef O_DIRECTORY
  printf("const O_DIRECTORY 0%lo\n", (unsigned long)(unsigned int)(O_DIRECTORY));
#else
  printf("const O_DIRECTORY none\n");
#endif
#ifdef O_NOFOLLOW
  printf("const O_NOFOLLOW 0%lo\n", (unsigned long)(unsigned int)(O_NOFOLLOW));
#else
  printf("const O_NOFOLLOW none\n");
#endif
#ifdef O_NOATIME
  printf("const O_NOATIME 0%lo\n", (unsigned long)(unsigned int)(O_NOATIME));
#else
  printf("const O_NOATIME none\n");
#endif
#ifdef O_CLOEXEC
  printf("const O_CLOEXEC 0%lo\n", (unsigned long)(unsigned int)(O_CLOEXEC));
#else
  printf("const O_CLOEXEC none\n");
#endif
#ifdef __O_SYNC
  printf("const __O_SYNC 0%lo\n", (unsigned long)(unsigned int)(__O_SYNC));
#else
  printf("const __O_SYNC none\n");
#endif
#ifdef O_SYNC
  printf("const O_SYNC 0%lo\n", (unsigned long)(unsigned int)(O_SYNC));
#else
  printf("const O_SYNC none\n");
#endif
#ifdef O_PATH
  printf("const O_PATH 0%lo\n", (unsigned long)(unsigned int)(O_PATH));
#else
  printf("const O_PATH none\n");
#endif
#ifdef __O_TMPFILE
  printf("const __O_TMPFILE 0%lo\n", (unsigned long)(unsigned int)(__O_TMPFILE));
#else
  printf("const __O_TMPFILE none\n");
#endif
#ifdef O_TMPFILE
  printf("const O_TMPFILE 0%lo\n", (unsigned long)(unsigned int)(O_TMPFILE));
#else
  printf("const O_TMPFILE none\n");
#endif
#ifdef AT_FDCWD
  printf("const AT_FDCWD 0%lo\n", (unsigned long)(unsigned int)(AT_FDCWD));
#else
  printf("const AT_FDCWD none\n");
#endif
#ifdef AT_SYMLINK_NOFOLLOW
  printf("const AT_SYMLINK_NOFOLLOW 0%lo\n", (unsigned long)(unsigned int)(AT_SYMLINK_NOFOLLOW));
#else
  printf("const AT_SYMLINK_NOFOLLOW none\n");
#endif
#ifdef AT_REMOVEDIR
  printf("const AT_REMOVEDIR 0%lo\n", (unsigned long)(unsigned int)(AT_REMOVEDIR));
#else
  printf("const AT_REMOVEDIR none\n");
#endif
#ifdef AT_SYMLINK_FOLLOW
  printf("const AT_SYMLINK_FOLLOW 0%lo\n", (unsigned long)(unsigned int)(AT_SYMLINK_FOLLOW));
#else
  printf("const AT_SYMLINK_FOLLOW none\n");
#endif
#ifdef AT_EMPTY_PATH
  printf("const AT_EMPTY_PATH 0%lo\n", (unsigned long)(unsigned int)(AT_EMPTY_PATH));
#else
  printf("const AT_EMPTY_PATH none\n");
#endif
#ifdef F_DUPFD
  printf("const F_DUPFD 0%lo\n", (unsigned long)(unsigned int)(F_DUPFD));
#else
  printf("const F_DUPFD none\n");
#endif
#ifdef F_GETFD
  printf("const F_GETFD 0%lo\n", (unsigned long)(unsigned int)(F_GETFD));
#else
  printf("const F_GETFD none\n");
#endif
#ifdef F_SETFD
  printf("const F_SETFD 0%lo\n", (unsigned long)(unsigned int)(F_SETFD));
#else
  printf("const F_SETFD none\n");
#endif
#ifdef F_GETFL
  printf("const F_GETFL 0%lo\n", (unsigned long)(unsigned int)(F_GETFL));
#else
  printf("const F_GETFL none\n");
#endif
#ifdef F_SETFL
  printf("const F_SETFL 0%lo\n", (unsigned long)(unsigned int)(F_SETFL));
#else
  printf("const F_SETFL none\n");
#endif
#ifdef F_GETLK
  printf("const F_GETLK 0%lo\n", (unsigned long)(unsigned int)(F_GETLK));
#else
  printf("const F_GETLK none\n");
#endif
#ifdef F_SETLK
  printf("const F_SETLK 0%lo\n", (unsigned long)(unsigned int)(F_SETLK));
#else
  printf("const F_SETLK none\n");
#endif
#ifdef F_SETLKW
  printf("const F_SETLKW 0%lo\n", (unsigned long)(unsigned int)(F_SETLKW));
#else
  printf("const F_SETLKW none\n");
#endif
#ifdef F_OFD_GETLK
  printf("const F_OFD_GETLK 0%lo\n", (unsigned long)(unsigned int)(F_OFD_GETLK));
#else
  printf("const F_OFD_GETLK none\n");
#endif
#ifdef F_OFD_SETLK
  printf("const F_OFD_SETLK 0%lo\n", (unsigned long)(unsigned int)(F_OFD_SETLK));
#else
  printf("const F_OFD_SETLK none\n");
#endif
#ifdef F_OFD_SETLKW
  printf("const F_OFD_SETLKW 0%lo\n", (unsigned long)(unsigned int)(F_OFD_SETLKW));
#else
  printf("const F_OFD_SETLKW none\n");
#endif
#ifdef F_DUPFD_CLOEXEC
  printf("const F_DUPFD_CLOEXEC 0%lo\n", (unsigned long)(unsigned int)(F_DUPFD_CLOEXEC));
#else
  printf("const F_DUPFD_CLOEXEC none\n");
#endif
#ifdef CLONE_VM
  printf("const CLONE_VM 0%lo\n", (unsigned long)(unsigned int)(CLONE_VM));
#else
  printf("const CLONE_VM none\n");
#endif
#ifdef CLONE_FS
  printf("const CLONE_FS 0%lo\n", (unsigned long)(unsigned int)(CLONE_FS));
#else
  printf("const CLONE_FS none\n");
#endif
#ifdef CLONE_FILES
  printf("const CLONE_FILES 0%lo\n", (unsigned long)(unsigned int)(CLONE_FILES));
#else
  printf("const CLONE_FILES none\n");
#endif
#ifdef CLONE_SIGHAND
  printf("const CLONE_SIGHAND 0%lo\n", (unsigned long)(unsigned int)(CLONE_SIGHAND));
#else
  printf("const CLONE_SIGHAND none\n");
#endif
#ifdef CLONE_THREAD
  printf("const CLONE_THREAD 0%lo\n", (unsigned long)(unsigned int)(CLONE_THREAD));
#else
  printf("const CLONE_THREAD none\n");
#endif
#ifdef CLONE_SYSVSEM
  printf("const CLONE_SYSVSEM 0%lo\n", (unsigned long)(unsigned int)(CLONE_SYSVSEM));
#else
  printf("const CLONE_SYSVSEM none\n");
#endif
#ifdef CLONE_SETTLS
  printf("const CLONE_SETTLS 0%lo\n", (unsigned long)(unsigned int)(CLONE_SETTLS));
#else
  printf("const CLONE_SETTLS none\n");
#endif
#ifdef CLONE_PARENT_SETTID
  printf("const CLONE_PARENT_SETTID 0%lo\n", (unsigned long)(unsigned int)(CLONE_PARENT_SETTID));
#else
  printf("const CLONE_PARENT_SETTID none\n");
#endif
#ifdef CLONE_CHILD_CLEARTID
  printf("const CLONE_CHILD_CLEARTID 0%lo\n", (unsigned long)(unsigned int)(CLONE_CHILD_CLEARTID));
#else
  printf("const CLONE_CHILD_CLEARTID none\n");
#endif
#ifdef PROT_READ
  printf("const PROT_READ 0%lo\n", (unsigned long)(unsigned int)(PROT_READ));
#else
  printf("const PROT_READ none\n");
#endif
#ifdef PROT_WRITE
  printf("const PROT_WRITE 0%lo\n", (unsigned long)(unsigned int)(PROT_WRITE));
#else
  printf("const PROT_WRITE none\n");
#endif
#ifdef MAP_PRIVATE
  printf("const MAP_PRIVATE 0%lo\n", (unsigned long)(unsigned int)(MAP_PRIVATE));
#else
  printf("const MAP_PRIVATE none\n");
#endif
#ifdef MAP_ANONYMOUS
  printf("const MAP_ANONYMOUS 0%lo\n", (unsigned long)(unsigned int)(MAP_ANONYMOUS));
#else
  printf("const MAP_ANONYMOUS none\n");
#endif
#ifdef MAP_FIXED
  printf("const MAP_FIXED 0%lo\n", (unsigned long)(unsigned int)(MAP_FIXED));
#else
  printf("const MAP_FIXED none\n");
#endif
#ifdef MAP_STACK
  printf("const MAP_STACK 0%lo\n", (unsigned long)(unsigned int)(MAP_STACK));
#else
  printf("const MAP_STACK none\n");
#endif
#ifdef MAP_NORESERVE
  printf("const MAP_NORESERVE 0%lo\n", (unsigned long)(unsigned int)(MAP_NORESERVE));
#else
  printf("const MAP_NORESERVE none\n");
#endif
#ifdef MAP_GROWSDOWN
  printf("const MAP_GROWSDOWN 0%lo\n", (unsigned long)(unsigned int)(MAP_GROWSDOWN));
#else
  printf("const MAP_GROWSDOWN none\n");
#endif
#ifdef MREMAP_MAYMOVE
  printf("const MREMAP_MAYMOVE 0%lo\n", (unsigned long)(unsigned int)(MREMAP_MAYMOVE));
#else
  printf("const MREMAP_MAYMOVE none\n");
#endif
#ifdef MADV_DONTNEED
  printf("const MADV_DONTNEED 0%lo\n", (unsigned long)(unsigned int)(MADV_DONTNEED));
#else
  printf("const MADV_DONTNEED none\n");
#endif
#ifdef MADV_HUGEPAGE
  printf("const MADV_HUGEPAGE 0%lo\n", (unsigned long)(unsigned int)(MADV_HUGEPAGE));
#else
  printf("const MADV_HUGEPAGE none\n");
#endif
#ifdef MADV_NOHUGEPAGE
  printf("const MADV_NOHUGEPAGE 0%lo\n", (unsigned long)(unsigned int)(MADV_NOHUGEPAGE));
#else
  printf("const MADV_NOHUGEPAGE none\n");
#endif
#ifdef MADV_FREE
  printf("const MADV_FREE 0%lo\n", (unsigned long)(unsigned int)(MADV_FREE));
#else
  printf("const MADV_FREE none\n");
#endif
#ifdef FUTEX_WAIT
  printf("const FUTEX_WAIT 0%lo\n", (unsigned long)(unsigned int)(FUTEX_WAIT));
#else
  printf("const FUTEX_WAIT none\n");
#endif
#ifdef FUTEX_WAKE
  printf("const FUTEX_WAKE 0%lo\n", (unsigned long)(unsigned int)(FUTEX_WAKE));
#else
  printf("const FUTEX_WAKE none\n");
#endif
#ifdef FUTEX_PRIVATE_FLAG
  printf("const FUTEX_PRIVATE_FLAG 0%lo\n", (unsigned long)(unsigned int)(FUTEX_PRIVATE_FLAG));
#else
  printf("const FUTEX_PRIVATE_FLAG none\n");
#endif
#ifdef SA_SIGINFO
  printf("const SA_SIGINFO 0%lo\n", (unsigned long)(unsigned int)(SA_SIGINFO));
#else
  printf("const SA_SIGINFO none\n");
#endif
#ifdef SA_RESTART
  printf("const SA_RESTART 0%lo\n", (unsigned long)(unsigned int)(SA_RESTART));
#else
  printf("const SA_RESTART none\n");
#endif
#ifdef SA_ONSTACK
  printf("const SA_ONSTACK 0%lo\n", (unsigned long)(unsigned int)(SA_ONSTACK));
#else
  printf("const SA_ONSTACK none\n");
#endif
#ifdef SA_NODEFER
  printf("const SA_NODEFER 0%lo\n", (unsigned long)(unsigned int)(SA_NODEFER));
#else
  printf("const SA_NODEFER none\n");
#endif
#ifdef SA_RESTORER
  printf("const SA_RESTORER 0%lo\n", (unsigned long)(unsigned int)(SA_RESTORER));
#else
  printf("const SA_RESTORER none\n");
#endif
#ifdef SIGPIPE
  printf("const SIGPIPE 0%lo\n", (unsigned long)(unsigned int)(SIGPIPE));
#else
  printf("const SIGPIPE none\n");
#endif
#ifdef SIGUSR1
  printf("const SIGUSR1 0%lo\n", (unsigned long)(unsigned int)(SIGUSR1));
#else
  printf("const SIGUSR1 none\n");
#endif
#ifdef SIGALRM
  printf("const SIGALRM 0%lo\n", (unsigned long)(unsigned int)(SIGALRM));
#else
  printf("const SIGALRM none\n");
#endif
#ifdef SIG_BLOCK
  printf("const SIG_BLOCK 0%lo\n", (unsigned long)(unsigned int)(SIG_BLOCK));
#else
  printf("const SIG_BLOCK none\n");
#endif
#ifdef SIG_SETMASK
  printf("const SIG_SETMASK 0%lo\n", (unsigned long)(unsigned int)(SIG_SETMASK));
#else
  printf("const SIG_SETMASK none\n");
#endif
#ifdef _NSIG
  printf("const _NSIG 0%lo\n", (unsigned long)(unsigned int)(_NSIG));
#else
  printf("const _NSIG none\n");
#endif
#ifdef RLIMIT_STACK
  printf("const RLIMIT_STACK 0%lo\n", (unsigned long)(unsigned int)(RLIMIT_STACK));
#else
  printf("const RLIMIT_STACK none\n");
#endif
#ifdef TCGETS
  printf("const TCGETS 0%lo\n", (unsigned long)(unsigned int)(TCGETS));
#else
  printf("const TCGETS none\n");
#endif
#ifdef TIOCGWINSZ
  printf("const TIOCGWINSZ 0%lo\n", (unsigned long)(unsigned int)(TIOCGWINSZ));
#else
  printf("const TIOCGWINSZ none\n");
#endif
#ifdef FIONREAD
  printf("const FIONREAD 0%lo\n", (unsigned long)(unsigned int)(FIONREAD));
#else
  printf("const FIONREAD none\n");
#endif
#ifdef FIONBIO
  printf("const FIONBIO 0%lo\n", (unsigned long)(unsigned int)(FIONBIO));
#else
  printf("const FIONBIO none\n");
#endif
#ifdef TIOCOUTQ
  printf("const TIOCOUTQ 0%lo\n", (unsigned long)(unsigned int)(TIOCOUTQ));
#else
  printf("const TIOCOUTQ none\n");
#endif
#ifdef SOL_SOCKET
  printf("const SOL_SOCKET 0%lo\n", (unsigned long)(unsigned int)(SOL_SOCKET));
#else
  printf("const SOL_SOCKET none\n");
#endif
#ifdef SO_REUSEADDR
  printf("const SO_REUSEADDR 0%lo\n", (unsigned long)(unsigned int)(SO_REUSEADDR));
#else
  printf("const SO_REUSEADDR none\n");
#endif
#ifdef SO_TYPE
  printf("const SO_TYPE 0%lo\n", (unsigned long)(unsigned int)(SO_TYPE));
#else
  printf("const SO_TYPE none\n");
#endif
#ifdef SO_ERROR
  printf("const SO_ERROR 0%lo\n", (unsigned long)(unsigned int)(SO_ERROR));
#else
  printf("const SO_ERROR none\n");
#endif
#ifdef SO_BROADCAST
  printf("const SO_BROADCAST 0%lo\n", (unsigned long)(unsigned int)(SO_BROADCAST));
#else
  printf("const SO_BROADCAST none\n");
#endif
#ifdef SO_SNDBUF
  printf("const SO_SNDBUF 0%lo\n", (unsigned long)(unsigned int)(SO_SNDBUF));
#else
  printf("const SO_SNDBUF none\n");
#endif
#ifdef SO_RCVBUF
  printf("const SO_RCVBUF 0%lo\n", (unsigned long)(unsigned int)(SO_RCVBUF));
#else
  printf("const SO_RCVBUF none\n");
#endif
#ifdef SO_KEEPALIVE
  printf("const SO_KEEPALIVE 0%lo\n", (unsigned long)(unsigned int)(SO_KEEPALIVE));
#else
  printf("const SO_KEEPALIVE none\n");
#endif
#ifdef SO_LINGER
  printf("const SO_LINGER 0%lo\n", (unsigned long)(unsigned int)(SO_LINGER));
#else
  printf("const SO_LINGER none\n");
#endif
#ifdef SO_REUSEPORT
  printf("const SO_REUSEPORT 0%lo\n", (unsigned long)(unsigned int)(SO_REUSEPORT));
#else
  printf("const SO_REUSEPORT none\n");
#endif
#ifdef SO_PASSCRED
  printf("const SO_PASSCRED 0%lo\n", (unsigned long)(unsigned int)(SO_PASSCRED));
#else
  printf("const SO_PASSCRED none\n");
#endif
#ifdef SO_PEERCRED
  printf("const SO_PEERCRED 0%lo\n", (unsigned long)(unsigned int)(SO_PEERCRED));
#else
  printf("const SO_PEERCRED none\n");
#endif
#ifdef SO_RCVLOWAT
  printf("const SO_RCVLOWAT 0%lo\n", (unsigned long)(unsigned int)(SO_RCVLOWAT));
#else
  printf("const SO_RCVLOWAT none\n");
#endif
#ifdef SO_SNDLOWAT
  printf("const SO_SNDLOWAT 0%lo\n", (unsigned long)(unsigned int)(SO_SNDLOWAT));
#else
  printf("const SO_SNDLOWAT none\n");
#endif
#ifdef SO_RCVTIMEO_OLD
  printf("const SO_RCVTIMEO_OLD 0%lo\n", (unsigned long)(unsigned int)(SO_RCVTIMEO_OLD));
#else
  printf("const SO_RCVTIMEO_OLD none\n");
#endif
#ifdef SO_SNDTIMEO_OLD
  printf("const SO_SNDTIMEO_OLD 0%lo\n", (unsigned long)(unsigned int)(SO_SNDTIMEO_OLD));
#else
  printf("const SO_SNDTIMEO_OLD none\n");
#endif
#ifdef SO_RCVTIMEO
  printf("const SO_RCVTIMEO 0%lo\n", (unsigned long)(unsigned int)(SO_RCVTIMEO));
#else
  printf("const SO_RCVTIMEO none\n");
#endif
#ifdef SO_SNDTIMEO
  printf("const SO_SNDTIMEO 0%lo\n", (unsigned long)(unsigned int)(SO_SNDTIMEO));
#else
  printf("const SO_SNDTIMEO none\n");
#endif
  printf("stat size %zu\n", sizeof(struct stat));
  printf("stat st_dev %zu %zu\n", offsetof(struct stat, st_dev), sizeof(((struct stat *)0)->st_dev));
  printf("stat st_ino %zu %zu\n", offsetof(struct stat, st_ino), sizeof(((struct stat *)0)->st_ino));
  printf("stat st_nlink %zu %zu\n", offsetof(struct stat, st_nlink), sizeof(((struct stat *)0)->st_nlink));
  printf("stat st_mode %zu %zu\n", offsetof(struct stat, st_mode), sizeof(((struct stat *)0)->st_mode));
  printf("stat st_uid %zu %zu\n", offsetof(struct stat, st_uid), sizeof(((struct stat *)0)->st_uid));
  printf("stat st_gid %zu %zu\n", offsetof(struct stat, st_gid), sizeof(((struct stat *)0)->st_gid));
  printf("stat st_rdev %zu %zu\n", offsetof(struct stat, st_rdev), sizeof(((struct stat *)0)->st_rdev));
  printf("stat st_size %zu %zu\n", offsetof(struct stat, st_size), sizeof(((struct stat *)0)->st_size));
  printf("stat st_blksize %zu %zu\n", offsetof(struct stat, st_blksize), sizeof(((struct stat *)0)->st_blksize));
  printf("stat st_blocks %zu %zu\n", offsetof(struct stat, st_blocks), sizeof(((struct stat *)0)->st_blocks));
  printf("stat st_atime %zu %zu\n", offsetof(struct stat, st_atime), sizeof(((struct stat *)0)->st_atime));
  printf("stat st_atime_nsec %zu %zu\n", offsetof(struct stat, st_atime_nsec), sizeof(((struct stat *)0)->st_atime_nsec));
  printf("stat st_mtime %zu %zu\n", offsetof(struct stat, st_mtime), sizeof(((struct stat *)0)->st_mtime));
  printf("stat st_mtime_nsec %zu %zu\n", offsetof(struct stat, st_mtime_nsec), sizeof(((struct stat *)0)->st_mtime_nsec));
  printf("stat st_ctime %zu %zu\n", offsetof(struct stat, st_ctime), sizeof(((struct stat *)0)->st_ctime));
  printf("stat st_ctime_nsec %zu %zu\n", offsetof(struct stat, st_ctime_nsec), sizeof(((struct stat *)0)->st_ctime_nsec));
  printf("sigaction size %zu\n", sizeof(struct sigaction));
  printf("sigaction sa_handler %zu %zu\n", offsetof(struct sigaction, sa_handler), sizeof(((struct sigaction *)0)->sa_handler));
  printf("sigaction sa_flags %zu %zu\n", offsetof(struct sigaction, sa_flags), sizeof(((struct sigaction *)0)->sa_flags));
#ifdef SA_RESTORER
  printf("sigaction sa_restorer %zu %zu\n", offsetof(struct sigaction, sa_restorer), sizeof(((struct sigaction *)0)->sa_restorer));
#else
  printf("sigaction sa_restorer none\n");
#endif
  printf("sigaction sa_mask %zu %zu\n", offsetof(struct sigaction, sa_mask), sizeof(((struct sigaction *)0)->sa_mask));
  return 0;
}
