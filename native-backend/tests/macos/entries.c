// Copyright 2026 Elyan Labs
// SPDX-License-Identifier: GPL-3.0-or-later
// What tests/lab/entries.rt prints, from C's readdir. `.` and `..` are left out.
#include <dirent.h>
#include <stdio.h>
#include <string.h>
int main(int n, char **v) {
  static const char *kinds[16] = {"unknown", "pipe", "character", 0, "directory", 0, "block", 0, "file", 0, "link", 0, "socket"};
  for (int i = 1; i < n; i++) {
    DIR *d = opendir(v[i]);
    struct dirent *e;
    if (!d) return 1;
    puts(v[i]);
    while ((e = readdir(d)))
      if (strcmp(e->d_name, ".") && strcmp(e->d_name, ".."))
        printf("%llu %s %s\n", (unsigned long long)e->d_ino, kinds[e->d_type], e->d_name);
    closedir(d);
  }
}
