/* Runs commands in turn and times each from its start to its end.

   usage: turns ROUNDS < COMMANDS      one command per line: NAME<tab>word<tab>word...
   prints: NAME<tab>median us<tab>slowest us<tab>peak memory in KiB<tab>exit status

   Output goes to /dev/null. Each round has an order of its own, the same ones in every run: what ran just
   before decides how warm the caches are and how deep the processors sleep, so no command may always follow
   the same one. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <spawn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
extern char **environ;
static int up(const void *a, const void *b) { double x = *(double *)a, y = *(double *)b; return (x > y) - (x < y); }
int main(int argc, char **argv) {
  char *end;
  long rounds = argc == 2 ? strtol(argv[1], &end, 10) : 0;
  if (rounds < 1 || rounds > INT_MAX || *end) { fprintf(stderr, "turns: expected a positive round count\n"); return 1; }
  static char line[8192], *cmd[64][40]; static double *t[64]; long mem[64] = {0}; int code[64] = {0}, n = 0;
  while (n < 64 && fgets(line, sizeof line, stdin)) {
    line[strcspn(line, "\n")] = 0; char *s = strdup(line); int k = 0;
    for (char *w; k < 39 && (w = strsep(&s, "\t"));) cmd[n][k++] = w;
    t[n] = malloc(sizeof(double) * rounds);
    if (!t[n]) { perror("turns: samples"); return 1; }
    if (k > 1) n++;
  }
  posix_spawn_file_actions_t fa;
  int err = posix_spawn_file_actions_init(&fa);
  for (int fd = 0; !err && fd < 3; fd++) err = posix_spawn_file_actions_addopen(&fa, fd, "/dev/null", O_RDWR, 0);
  if (err) { fprintf(stderr, "turns: setup: %s\n", strerror(err)); return 1; }
  int order[64]; unsigned long dice = 88172645463325252ul;
  for (int i = 0; i < n; i++) order[i] = i;
  for (int r = 0; r < rounds; r++) for (int i = 0; i < n; i++) {
    /* The next one is drawn from those that are left in this round (xorshift). */
    dice ^= dice << 13; dice ^= dice >> 7; dice ^= dice << 17;
    int from = i + (int)(dice % (unsigned long)(n - i)), c = order[from], st;
    order[from] = order[i]; order[i] = c; pid_t p; struct timespec a, b; struct rusage u;
    clock_gettime(CLOCK_MONOTONIC, &a);
    err = posix_spawn(&p, cmd[c][1], &fa, 0, cmd[c] + 1, environ);
    if (err) { fprintf(stderr, "turns: %s: %s\n", cmd[c][1], strerror(err)); return 1; }
    pid_t waited;
    do { waited = wait4(p, &st, 0, &u); } while (waited < 0 && errno == EINTR);
    if (waited < 0) { perror("turns: wait4"); return 1; }
    clock_gettime(CLOCK_MONOTONIC, &b);
    if (!WIFEXITED(st)) {
      fprintf(stderr, "turns: %s terminated abnormally in round %d\n", cmd[c][0], r + 1);
      return 1;
    }
    // A stable nonzero result can be intentional, e.g. pgrep finding no match.
    if (r && code[c] != WEXITSTATUS(st)) {
      fprintf(stderr, "turns: %s changed exit status from %d to %d in round %d\n",
              cmd[c][0], code[c], WEXITSTATUS(st), r + 1);
      return 1;
    }
    code[c] = WEXITSTATUS(st);
    t[c][r] = (b.tv_sec - a.tv_sec) * 1e6 + (b.tv_nsec - a.tv_nsec) / 1e3;
    if (u.ru_maxrss > mem[c]) mem[c] = u.ru_maxrss;
  }
  for (int c = 0; c < n; c++) { qsort(t[c], rounds, sizeof(double), up); printf("%s\t%.0f\t%.0f\t%ld\t%d\n", cmd[c][0], t[c][rounds / 2], t[c][rounds - 1], mem[c], code[c]); }
}
