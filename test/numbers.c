/* Makes the kernel count up its numbers for sockets, so that new ones are as long as on a machine that has run
   for months.   usage: numbers TARGET     It stops when a new socket has a number above TARGET. */
#include <stdio.h>
#include <stdlib.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>

static unsigned long number(int fd) { struct stat s; return fstat(fd, &s) ? 0 : s.st_ino; }

int main(int n, char **words) {
  unsigned long target = n > 1 ? strtoul(words[1], 0, 10) : 10000000, at = 0;
  long cpus = sysconf(_SC_NPROCESSORS_ONLN);
  for (long k = 0; k < cpus; k++) if (fork() == 0) {
    int pair[2];
    for (unsigned long i = 1;; i++) {
      if (socketpair(AF_UNIX, SOCK_STREAM, 0, pair)) _exit(1);
      int done = i % 512 == 0 && number(pair[0]) > target;
      close(pair[0]); close(pair[1]);
      if (done) _exit(0);
    }
  }
  while (wait(0) > 0) {}
  int fd = socket(AF_UNIX, SOCK_STREAM, 0);
  at = number(fd);
  printf("%lu\n", at);
  return at <= target;
}
