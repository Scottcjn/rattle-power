// Copyright 2026 Elyan Labs
// SPDX-License-Identifier: GPL-3.0-or-later
// Facts about macOS that the backend's macOS target relies on. Prints one line for each.
#include <stdio.h>
#include <stddef.h>
#include <string.h>
#include <unistd.h>
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <signal.h>
#include <time.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <sys/resource.h>
#include <os/os_sync_wait_on_address.h>
#include <os/clock.h>
#define F(f) printf("stat." #f " %zu %zu\n", offsetof(struct stat, f), sizeof(((struct stat*)0)->f))
static int status_of(void (*f)(void)){ pid_t p=fork(); if(!p){ f(); _exit(0);} int s; waitpid(p,&s,0); return WIFSIGNALED(s)?128+WTERMSIG(s):WEXITSTATUS(s);}
static void u(void){ __asm__ volatile("udf #0"); }
static void b(void){ __asm__ volatile("brk #0"); }
static unsigned word=1; static unsigned cold[8192]={1};
static void*waker(void*a){ usleep(20000); __atomic_store_n(&word,2,__ATOMIC_SEQ_CST); int r=os_sync_wake_by_address_all(&word,4,0); printf("wake_all %d\n",r); return 0; }
int main(int c,char**v,char**e,char**apple){
  printf("pagesize %d main %p\n",getpagesize(),(void*)main);
  printf("sizeof stat %zu\n",sizeof(struct stat));
  F(st_dev);F(st_mode);F(st_nlink);F(st_ino);F(st_uid);F(st_gid);F(st_rdev);F(st_atimespec);F(st_mtimespec);F(st_ctimespec);F(st_size);F(st_blocks);F(st_blksize);
  printf("udf %d brk %d\n",status_of(u),status_of(b));
  void*p=mmap((void*)0x10000,16384,3,MAP_PRIVATE|MAP_ANON|MAP_FIXED,-1,0); printf("low fixed mmap %p errno %d\n",p,p==MAP_FAILED?errno:0);
  printf("argc word below argv %ld argv end null %p envp is next %d\n",((long*)v)[-1],(void*)v[c],e==v+c+1);
  char**q=e; while(*q)q++; printf("apple follows env %d\n",apple==q+1);
  struct rlimit r; getrlimit(RLIMIT_STACK,&r); printf("stack soft %llu hard %llu\n",r.rlim_cur,r.rlim_max);
  errno=0; int w0=os_sync_wait_on_address(&cold[4100],7,4,0); printf("never touched page %d errno %d\n",w0,errno); __atomic_store_n(&cold[4100],0,0); errno=0; w0=os_sync_wait_on_address(&cold[4100],7,4,0); printf("written page %d errno %d\n",w0,errno); __atomic_store_n(&word,1,0);
  errno=0; int w=os_sync_wait_on_address(&word,7,4,0); printf("wait on other value %d errno %d\n",w,errno);
  errno=0; w=os_sync_wait_on_address_with_timeout(&word,1,4,0,OS_CLOCK_MACH_ABSOLUTE_TIME,5000000); printf("timeout %d errno %d\n",w,errno);
  errno=0; w=os_sync_wait_on_address_with_timeout(&word,1,4,0,OS_CLOCK_MACH_ABSOLUTE_TIME,0); printf("timeout of 0 %d errno %d\n",w,errno);
  pthread_t t; pthread_create(&t,0,waker,0); errno=0; w=os_sync_wait_on_address(&word,1,4,0); printf("woken %d errno %d word %u\n",w,errno,word); pthread_join(t,0);
  errno=0; w=os_sync_wake_by_address_any(&word,4,0); printf("wake with no waiter %d errno %d\n",w,errno);
  printf("CLOCK_MONOTONIC %d CLOCK_REALTIME %d PROCESS %d THREAD %d\n",CLOCK_MONOTONIC,CLOCK_REALTIME,CLOCK_PROCESS_CPUTIME_ID,CLOCK_THREAD_CPUTIME_ID);
}
