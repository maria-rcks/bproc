/* Reads the files of a few dozen to a few hundred processes at the same time. A copy of the whole program
   (src/crew.blood) takes about as long to make as thirty processes take to read, so for a short list the work is
   shared by helpers that live in the same memory instead: they only open, read and close, and what they found
   is taken from here in order. They are processes of their own and no threads, so the program's own line in the
   list still says that it runs alone.

   A helper calls nothing of the C library, because it shares everything that keeps in memory with the program. */
#define _GNU_SOURCE
#include <errno.h>
#include <linux/futex.h>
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

enum { STAT = 1, STATUS = 2, ARGS = 4, OWNER = 8, COMM = 16 };       /* NEED_ in src/proc.blood */
enum { FILES = 4, HANDS = 8, STACK = 16384, PIECE = 4, ROOM = 4096 };
#define UNREAD (-100000)

/* What was found of a process: for each file its length, or below 0 why not, and where it lies. */
struct found { int seen, size[FILES], owner; uint32_t uid, gid; char *at[FILES]; };

static struct {
  const ul *pids;
  struct found *found;
  ul count, me, next, area;
  char *text;
  int dir, what, busy, waiting, hands;
  int pid[HANDS];
} w;

static char *put(char *p, ul v) {
  char d[20];
  int n = 0;
  do d[n++] = (char)('0' + v % 10); while (v /= 10);
  while (n) *p++ = d[--n];
  return p;
}

static void work(int hand) {
  static const struct { int bit; char name[12]; } files[FILES] = {{STAT, "/stat"}, {STATUS, "/status"}, {ARGS, "/cmdline"}, {COMM, "/comm"}};
  char *at = w.text + (ul)hand * w.area, *end = at + w.area;
  for (;;) {
    ul k = __atomic_fetch_add(&w.next, PIECE, __ATOMIC_RELAXED), to = k + PIECE;
    if (k >= w.count) return;
    if (to > w.count) to = w.count;
    for (; k < to; k++) {
      struct found *f = &w.found[k];
      for (int i = 0; i < FILES; i++) f->size[i] = UNREAD;
      f->owner = UNREAD;
      f->seen = 1;
      /* The program reads about itself when nobody else is at work. */
      if (w.pids[k] == w.me) continue;
      char path[40], *name = put(path, w.pids[k]);
      *name = 0;
      if (w.what & OWNER) {
        uint32_t st[36];
        f->owner = (int)call(SYS_newfstatat, w.dir, (long)path, (long)st, 0, 0, 0);
        f->uid = st[7];
        f->gid = st[8];
      }
      for (int i = 0; i < FILES; i++) {
        if (!(w.what & files[i].bit)) continue;
        /* No room any more: the program reads the rest itself. */
        if (end - at < ROOM) return;
        for (int j = 0; j < 10; j++) name[j] = files[i].name[j];
        long fd = call(SYS_openat, w.dir, (long)path, 0x80000, 0, 0, 0);
        if (fd < 0) { f->size[i] = (int)fd; continue; }
        long n = call(SYS_read, fd, (long)at, ROOM, 0, 0, 0);
        call(SYS_close, fd, 0, 0, 0, 0, 0);
        /* A longer file, or anything but a process that ended. */
        if (n == ROOM || (n < 0 && n != -ESRCH)) continue;
        f->at[i] = at;
        f->size[i] = (int)n;
        if (n > 0) at += n;
      }
    }
  }
}

static __attribute__((noreturn, used)) void helper(long hand) {
  work((int)hand);
  if (__atomic_sub_fetch(&w.busy, 1, __ATOMIC_SEQ_CST) == 0 && __atomic_load_n(&w.waiting, __ATOMIC_SEQ_CST))
    call(SYS_futex, (long)&w.busy, FUTEX_WAKE, 1, 0, 0, 0);
  for (;;) call(SYS_exit, 0, 0, 0, 0, 0, 0);
}

/* A process in the same memory, on a stack of its own. No signal tells of its end. */
static long start(char *top, long hand) {
  register long mine __asm__("r12") = hand;
  long r;
  __asm__ volatile("syscall\n test %%rax, %%rax\n jnz 1f\n xor %%ebp, %%ebp\n mov %%r12, %%rdi\n call helper\n hlt\n1:"
                   : "=a"(r) : "a"(SYS_clone), "D"((long)(CLONE_VM | CLONE_FS)), "S"(top), "d"(0L), "r"(mine)
                   : "rcx", "r11", "r8", "r9", "r10", "memory");
  return r;
}

/* Reads what `what` asks for of all `count` processes, with up to `hands` others at work. `me` is this program.
   1 when `bproc_taken` has something to give. */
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
  w.busy = 1;
  for (int i = 0; i < hands; i++) {
    __atomic_add_fetch(&w.busy, 1, __ATOMIC_SEQ_CST);
    long pid = start(m + index + (ul)(i + 1) * STACK - 16, i + 1);
    if (pid < 0) { __atomic_sub_fetch(&w.busy, 1, __ATOMIC_SEQ_CST); break; }
    w.pid[w.hands++] = (int)pid;
  }
  work(0);
  int left = __atomic_sub_fetch(&w.busy, 1, __ATOMIC_SEQ_CST);
  if (left) {
    __atomic_store_n(&w.waiting, 1, __ATOMIC_SEQ_CST);
    while ((left = __atomic_load_n(&w.busy, __ATOMIC_SEQ_CST))) {
      long soon[2] = {0, 50000000};
      if (call(SYS_futex, (long)&w.busy, FUTEX_WAIT, left, (long)soon, 0, 0) != -ETIMEDOUT) continue;
      /* Somebody may have killed one before its work was done. What it left out, the program reads itself. */
      int alive = 0;
      for (int i = 0; i < w.hands; i++) {
        if (w.pid[i] && call(SYS_wait4, w.pid[i], 0, __WALL | WNOHANG, 0, 0, 0) != 0) w.pid[i] = 0;
        alive += w.pid[i] != 0;
      }
      if (!alive) break;
    }
  }
  return 1;
}

/* Lets the helpers go. They have ended by now, or are about to. */
void bproc_rest(void) {
  for (int i = 0; i < w.hands; i++) while (w.pid[i] && call(SYS_wait4, w.pid[i], 0, __WALL, 0, 0, 0) == -EINTR) {}
  w.hands = 0;
}

/* Copies file `which` of process `k` to `to`, where ROOM bytes fit, and returns its length; or below 0 why it
   can't be read, or UNREAD. For `which` 4 it is the owner and the group. */
int bproc_taken(ul k, int which, char *to) {
  struct found *f = &w.found[k];
  if (!f->seen) return UNREAD;
  if (which == FILES) {
    __builtin_memcpy(to, &f->uid, 8);
    return f->owner;
  }
  if (f->size[which] > 0) __builtin_memcpy(to, f->at[which], (ul)f->size[which]);
  return f->size[which];
}
