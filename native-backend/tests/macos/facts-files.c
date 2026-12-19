// Copyright 2026 Elyan Labs
// SPDX-License-Identifier: GPL-3.0-or-later
// Facts about macOS's files that the macOS target relies on. It makes and removes a folder here.
#include <sys/stat.h>
#include <sys/attr.h>
#include <sys/vnode.h>
#include <fcntl.h>
#include <stdio.h>
#include <stddef.h>
#include <string.h>
#include <errno.h>
#include <unistd.h>
#include <sys/stdio.h>
#define o(f) printf("stat." #f " %zu %zu\n", offsetof(struct stat,f), sizeof(((struct stat*)0)->f))
#define v(x) printf(#x " 0x%llx\n", (unsigned long long)(x))
int main(void){
 o(st_dev);o(st_mode);o(st_nlink);o(st_ino);o(st_uid);o(st_gid);o(st_rdev);o(st_atimespec);o(st_mtimespec);o(st_ctimespec);o(st_birthtimespec);o(st_size);o(st_blocks);o(st_blksize);
 printf("struct stat %zu, attrlist %zu\n", sizeof(struct stat), sizeof(struct attrlist));
 v(O_CREAT);v(O_EXCL);v(O_NOCTTY);v(O_TRUNC);v(O_APPEND);v(O_NONBLOCK);v(O_DSYNC);v(O_ASYNC);v(O_DIRECTORY);v(O_NOFOLLOW);v(O_CLOEXEC);v(O_SYNC);
 v((unsigned)AT_FDCWD);v(AT_SYMLINK_NOFOLLOW);v(AT_SYMLINK_FOLLOW);v(AT_REMOVEDIR);v(RENAME_EXCL);v(RENAME_SWAP);v(ELOOP);v(ENOTEMPTY);v(ENAMETOOLONG);
 v(VREG);v(VDIR);v(VBLK);v(VCHR);v(VLNK);v(VSOCK);v(VFIFO);
 v(major(0x12345678));v(minor(0x12345678));
 mkdir("pd",0700); close(open("pd/abc",O_CREAT|O_WRONLY,0600)); symlink("abc","pd/l");
 int fd=open("pd",O_RDONLY|O_DIRECTORY); struct attrlist a={5,0,ATTR_CMN_RETURNED_ATTRS|ATTR_CMN_NAME|ATTR_CMN_OBJTYPE|ATTR_CMN_FILEID};
 char b[4096]; int n;
 for(int k=0;k<3;k++){ n=getattrlistbulk(fd,&a,b,4096,FSOPT_PACK_INVAL_ATTRS); printf("bulk %d\n",n);
  char*p=b; for(int i=0;i<n;i++){ int*w=(int*)p; printf("len %d name@%d size %d '%s' kind %d\n",w[0],24+w[6],w[7],p+24+w[6],w[8]); p+=w[0];}
  if(k==1) printf("lseek %lld\n",(long long)lseek(fd,0,SEEK_SET)); }
 close(fd); unlink("pd/abc"); unlink("pd/l"); rmdir("pd"); }
