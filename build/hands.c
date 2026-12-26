/* Reads the files of a few dozen to a few hundred processes at the same time. A copy of the whole program
   (src/crew.blood) takes about as long to make as thirty processes take to read, so for a short list the work is
   shared by helpers that live in the same memory instead: they only open, read and close, and what they found
   is taken from here in order. They are processes of their own and no threads, so the program's own line in the
   list still says that it runs alone.

   A helper calls nothing of the C library, because it shares everything that keeps in memory with the program. */
#define _GNU_SOURCE
#include <errno.h>
#include <sched.h>
#include <stdint.h>
#include <sys/mman.h>
#include <sys/syscall.h>
#include <sys/wait.h>

typedef unsigned long ul;

static long call(long n, long a, long b, long c, long d, long e, long f) {
  register long r10 __asm__("r10") = d, r8 __asm__("r8") = e, r9 __asm__("r9") = f;
  long r;
  __asm__ volatile("syscall" : "=a"(r) : "a"(n), "D"(a), "S"(b), "d"(c), "r"(r10), "r"(r8), "r"(r9) : "rcx", "r11", "memory");
  return r;
}

enum { STAT = 1, STATUS = 2, ARGS = 4, OWNER = 8, COMM = 16, PREFIX = 64 };       /* NEED_ in src/proc.blood */
enum { FILES = 4, HANDS = 8, STACK = 16384, PIECE = 4, ROOM = 4096 };
#define UNREAD (-100000)

/* What was found of a process: for each file its length, or below 0 why not, and where it lies. `ready` is set last. */
struct found { int ready, size[FILES], owner; uint32_t uid, gid; char *at[FILES]; };

static struct {
  const ul *pids;
  struct found *found;
  ul count, me, next, area;
  char *text, *at;
  int dir, what, hands;
  /* A process that the program reads itself although a helper has begun with it, plus 1. */
  ul mine;
  int pid[HANDS];
} w;

static char *put(char *p, ul v) {
  char d[20];
  int n = 0;
  do d[n++] = (char)('0' + v % 10); while (v /= 10);
  while (n) *p++ = d[--n];
  return p;
}

/* Leaves out the lines of `status` that nobody asks for, which are half of it. src/proc.blood knows the others. */
static long shorten(char *t, long n) {
  char *to = t;
  for (char *p = t, *end = t + n; p < end;) {
    char *line = p;
    while (p < end && *p != '\n') p++;
    if (p < end) p++;
    char a = line[0], b = p - line > 1 ? line[1] : 0;
    if (a == 'U' || a == 'V' || (a == 'G' && b == 'i') || (a == 'T' && b == 'g') || (a == 'S' && (b == 'i' || b == 'h')))
      while (line < p) *to++ = *line++;
  }
  return to - t;
}

static void finish(ul k) { __atomic_store_n(&w.found[k].ready, 1, __ATOMIC_RELEASE); }

/* Reads about the next few processes. `at` is where there is room. 0 when nobody is left. */
static int work(char **at, char *end) {
  static const struct { int bit; char name[12]; } files[FILES] = {{STAT, "/stat"}, {STATUS, "/status"}, {ARGS, "/cmdline"}, {COMM, "/comm"}};
  ul k = __atomic_fetch_add(&w.next, PIECE, __ATOMIC_RELAXED), to = k + PIECE;
  if (k >= w.count) return 0;
  if (to > w.count) to = w.count;
  for (; k < to; k++) {
    struct found *f = &w.found[k];
    for (int i = 0; i < FILES; i++) f->size[i] = UNREAD;
    f->owner = UNREAD;
    /* What the program says about itself it finds out itself. */
    if (w.pids[k] == w.me) { finish(k); continue; }
    char path[40], *name = put(path, w.pids[k]);
    *name = 0;
    if (w.what & OWNER) {
      uint32_t st[36];
      f->owner = (int)call(SYS_newfstatat, w.dir, (long)path, (long)st, 0, 0, 0);
      f->uid = st[7];
      f->gid = st[8];
    }
    for (int i = 0; i < FILES; i++) {
      /* Without room the program reads the rest itself. */
      if (!(w.what & files[i].bit) || end - *at < ROOM) continue;
      for (int j = 0; j < 10; j++) name[j] = files[i].name[j];
      long fd = call(SYS_openat, w.dir, (long)path, 0x80000, 0, 0, 0);
      if (fd < 0) { f->size[i] = (int)fd; continue; }
      long n = call(SYS_read, fd, (long)*at, ROOM, 0, 0, 0);
      call(SYS_close, fd, 0, 0, 0, 0, 0);
      /* A longer file, or anything but a process that ended. */
      if (n == ROOM || (n < 0 && n != -ESRCH)) continue;
      if (files[i].bit == STATUS && n > 0) n = shorten(*at, n);
      /* The lookup applets need only the beginning. Keep the final delimiter
         of argv[0] or field 20 of stat. The command name may contain ')'. */
      if ((w.what & PREFIX) && n > 0) {
        char *p = *at;
        if (files[i].bit == ARGS) {
          long j = 0;
          while (j < n && p[j]) j++;
          if (j < n) n = j + 1;
        } else if (files[i].bit == STAT) {
          long j = n;
          while (j && p[j - 1] != ')') j--;
          for (int spaces = 0; j < n; j++)
            if (p[j] == ' ' && ++spaces == 19) { n = j + 1; break; }
        }
      }
      f->at[i] = *at;
      f->size[i] = (int)n;
      if (n > 0) *at += n;
    }
    finish(k);
  }
  return 1;
}

static __attribute__((noreturn, used)) void helper(long hand) {
  char *at = w.text + (ul)hand * w.area, *end = at + w.area;
  while (work(&at, end)) {}
  for (;;) call(SYS_exit, 0, 0, 0, 0, 0, 0);
}

/* Makes helper `hand`, a process in the same memory on a stack of its own. No signal tells of its end. */
static long start(int hand) {
  char *top = w.text - (ul)(hand - 1) * STACK - 16;
  register long mine __asm__("r12") = hand;
  long r;
  __asm__ volatile("syscall\n test %%rax, %%rax\n jnz 1f\n xor %%ebp, %%ebp\n mov %%r12, %%rdi\n call helper\n hlt\n1:"
                   : "=a"(r) : "a"(SYS_clone), "D"((long)(CLONE_VM | CLONE_FS)), "S"(top), "d"(0L), "r"(mine)
                   : "rcx", "r11", "r8", "r9", "r10", "memory");
  return r;
}

/* Has up to `hands` helpers read what `what` asks for of all `count` processes. `me` is this program. 1 when they
   are at work, and then `bproc_taken` gives what they find. `pids` has to stay until `bproc_rest`. */
int bproc_read_all(int dir, const ul *pids, ul count, int what, ul me, int hands) {
  ul set[128];
  long size = call(SYS_sched_getaffinity, 0, sizeof set, (long)set, 0, 0, 0);
  int cpus = 0;
  for (long i = 0; i < size / 8; i++) cpus += __builtin_popcountl(set[i]);
  if (hands > cpus - 1) hands = cpus - 1;
  if (hands > HANDS - 1) hands = HANDS - 1;
  if (hands < 1 || w.found) return 0;
  /* Room for one that does all of the work alone. Only what is written to is really there. */
  ul area = count * 2048 + 65536, index = (count * sizeof(struct found) + 4095) & ~4095ul;
  ul all = index + (ul)hands * STACK + (ul)(hands + 1) * area;
  char *m = (char *)call(SYS_mmap, 0, (long)all, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE, -1, 0);
  if ((ul)m > -4096ul) return 0;
  w.pids = pids; w.count = count; w.me = me; w.dir = dir; w.what = what;
  w.found = (struct found *)m;
  w.text = m + index + (ul)hands * STACK;
  w.area = area;
  w.at = w.text;
  while (w.hands < hands) {
    long pid = start(w.hands + 1);
    if (pid < 0) break;
    w.pid[w.hands++] = (int)pid;
  }
  return 1;
}

/* Whether process `k` was read. Works along as long as there is something to do. After that it doesn't wait for a
   helper that is slow, because its processor does something else, or that somebody killed: the program is
   as quick in reading this one itself. */
static int await(ul k) {
  int *ready = &w.found[k].ready;
  if (w.mine == k + 1) return 0;
  while (!__atomic_load_n(ready, __ATOMIC_ACQUIRE)) {
    if (work(&w.at, w.text + w.area)) continue;
    for (int i = 0; i < 200; i++) {
      if (__atomic_load_n(ready, __ATOMIC_ACQUIRE)) return 1;
      __builtin_ia32_pause();
    }
    w.mine = k + 1;
    return 0;
  }
  return 1;
}

/* Lets the helpers go, when they have ended. */
void bproc_rest(void) {
  __atomic_store_n(&w.next, w.count, __ATOMIC_RELAXED);
  for (int i = 0; i < w.hands; i++) while (call(SYS_wait4, w.pid[i], 0, __WALL, 0, 0, 0) == -EINTR) {}
  w.hands = 0;
}

/* Copies file `which` of process `k` to `to`, where ROOM bytes fit, and returns its length; or below 0 why it
   can't be read, or UNREAD. For `which` 4 it is the owner and the group. */
int bproc_taken(ul k, int which, char *to) {
  if (!await(k)) return UNREAD;
  struct found *f = &w.found[k];
  if (which == FILES) {
    __builtin_memcpy(to, &f->uid, 8);
    return f->owner;
  }
  if (f->size[which] > 0) __builtin_memcpy(to, f->at[which], (ul)f->size[which]);
  return f->size[which];
}
