/* malloc for one short run without threads. musl's asks the kernel for memory six times before the first
   line of a tool runs, and touches a page for each. That was a tenth of a call like `kill -0`.

   Here the first blocks lie in the program's own zeroed memory, right behind its other data. Blocks that are
   freed are kept by size and taken again. Those from 128 KiB on are the kernel's, and go back at once. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdint.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/mount.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <unistd.h>

void bproc_rest(void);
_Noreturn void bproc_without_memory(int begun);

#define HEADER 16
#define LARGE ((size_t)1 << 17)
#define PIECE ((size_t)1 << 20)
#define MOST ((size_t)1 << 46)

/* Before each block: the bytes behind this head, and for a block at a rarer alignment how far it was moved. */
struct head { size_t size, moved; };
struct item { struct item *next; };

/* In this order: the lists lie in a page with other data then, and not in one of their own behind the blocks. */
static struct { struct item *kept[64]; _Alignas(16) char first[40960]; } own;
#define kept own.kept
#define first own.first
static char *at = first, *end = first + sizeof first;

static struct head *head_of(void *p) { return (struct head *)((char *)p - HEADER); }
/* The start of the block that `p` lies in. */
static char *start_of(void *p) { return (char *)p - head_of(p)->moved; }

/* Sizes up to 128 in steps of 16, then four to each doubling. */
static unsigned class_of(size_t n) {
  if (n <= 128) return n ? (unsigned)((n - 1) / 16) : 0;
  unsigned top = 63 - (unsigned)__builtin_clzll(n - 1);
  return 8 + (top - 7) * 4 + (unsigned)((n - 1) >> (top - 2) & 3);
}
static size_t size_of(unsigned c) {
  if (c < 8) return ((size_t)c + 1) * 16;
  unsigned top = 7 + (c - 8) / 4;
  return ((size_t)1 << top) + (size_t)((c - 8) % 4 + 1) * ((size_t)1 << (top - 2));
}

static void *none(void) { errno = ENOMEM; return 0; }

/* `used` says whether the memory may hold something, so that `calloc` clears only that. */
static void *take(size_t n, int *used) {
  *used = 0;
  if (n >= LARGE) {
    if (n > MOST) return none();
    size_t all = (n + HEADER + 4095) & ~(size_t)4095;
    struct head *h = mmap(0, all, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (h == MAP_FAILED) return none();
    h->size = all - HEADER;
    return h + 1;
  }
  unsigned c = class_of(n);
  if (kept[c]) {
    struct item *p = kept[c];
    kept[c] = p->next;
    *used = 1;
    return p;
  }
  size_t size = size_of(c);
  if ((size_t)(end - at) < size + HEADER) {
    char *m = mmap(0, PIECE, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (m == MAP_FAILED) return none();
    at = m;
    end = m + PIECE;
  }
  struct head *h = (struct head *)at;
  at += size + HEADER;
  h->size = size;
  return h + 1;
}

/* What prints or changes something goes through here. After that the original can't take over any more.
   These two stand with the data that every call writes to, or they would cost each one a page of their own. */
static __attribute__((section(".data"))) int begun = 0, copy = 0;
static int kids[16], kid_count;
long bproc_write(int fd, const void *d, size_t n) { if (fd == 1 || fd == 2) begun = 1; return write(fd, d, n); }
int bproc_kill(int pid, int sig) { begun = 1; return kill(pid, sig); }
int bproc_mount(const char *a, const char *b, const char *kind, unsigned long flags, const void *data) { begun = 1; return mount(a, b, kind, flags, data); }
int bproc_umount(const char *at, int flags) { begun = 1; return umount2(at, flags); }
long bproc_syscall(long n, long a, long b, long c, long d, long e) { begun = 1; return syscall(n, a, b, c, d, e); }
int bproc_fork(void) {
  int pid = fork();
  if (pid == 0) copy = 1;
  if (pid > 0 && kid_count < 16) kids[kid_count++] = pid;
  return pid;
}

/* The runtime calls this when it gets no memory. Its own version, which build.sh takes out, ends the program with a
   status that means nothing to who asked. A copy of the program just ends: the first one sees that its part is
   missing. That one lets its copies and helpers go, or they would show up as children of the original. */
_Noreturn void __blood_trap_arena_out_of_memory(void *site) {
  (void)site;
  if (copy) _exit(1);
  bproc_rest();
  /* With nobody at the other end of their pipes the copies end by themselves. */
  if (kid_count) for (int fd = 3; fd < 256; fd++) if (fcntl(fd, F_GETFD) == FD_CLOEXEC) close(fd);
  for (int i = 0; i < kid_count; i++) while (waitpid(kids[i], 0, 0) < 0 && errno == EINTR) {}
  /* Finding the original takes a little room. Nothing on the heap is needed any more. */
  if (end != first + sizeof first) munmap(end - PIECE, PIECE);
  bproc_without_memory(begun);
}

void *malloc(size_t n) { int used; return take(n, &used); }

void *calloc(size_t k, size_t each) {
  size_t n;
  int used;
  if (__builtin_mul_overflow(k, each, &n)) return none();
  void *p = take(n, &used);
  if (p && used) memset(p, 0, n);
  return p;
}

void free(void *p) {
  if (!p) return;
  int before = errno;
  p = start_of(p);
  struct head *h = head_of(p);
  if (h->size > LARGE) munmap(h, h->size + HEADER);
  else {
    struct item *i = p;
    unsigned c = class_of(h->size);
    i->next = kept[c];
    kept[c] = i;
  }
  errno = before;
}

void *realloc(void *p, size_t n) {
  if (!p) return malloc(n);
  struct head *h = head_of(p);
  size_t moved = h->moved, had = head_of(start_of(p))->size - moved;
  if (n <= had && (n >= had / 2 || had <= LARGE)) return p;
  if (!moved && had > LARGE && n >= LARGE && n <= MOST) {
    size_t all = (n + HEADER + 4095) & ~(size_t)4095;
    h = mremap(h, had + HEADER, all, MREMAP_MAYMOVE);
    if (h == MAP_FAILED) return none();
    h->size = all - HEADER;
    return h + 1;
  }
  void *q = malloc(n);
  if (!q) return 0;
  memcpy(q, p, had < n ? had : n);
  free(p);
  return q;
}

int posix_memalign(void **out, size_t to, size_t n) {
  if (to < sizeof(void *) || to & (to - 1)) return EINVAL;
  int before = errno;
  void *p = n > MOST || to > MOST ? 0 : malloc(to <= 16 ? n : n + to);
  errno = before;
  if (!p) return ENOMEM;
  if (to > 16 && (uintptr_t)p & (to - 1)) {
    char *q = (char *)(((uintptr_t)p + to - 1) & ~(to - 1));
    head_of(q)->moved = (size_t)(q - (char *)p);
    p = q;
  }
  *out = p;
  return 0;
}

void *aligned_alloc(size_t to, size_t n) {
  void *p;
  int e = posix_memalign(&p, to < sizeof(void *) ? sizeof(void *) : to, n);
  if (e) { errno = e; return 0; }
  return p;
}
void *memalign(size_t to, size_t n) { return aligned_alloc(to, n); }
size_t malloc_usable_size(void *p) { return p ? head_of(start_of(p))->size - head_of(p)->moved : 0; }

#include <sys/file.h>
#include <sys/time.h>

/* A blocking flock must wake as soon as the owner lets go, even with a deadline.
   The handler has no SA_RESTART. Restore the disposition before exec. */
static volatile sig_atomic_t expired;
static void deadline(int sig) { (void)sig; expired = 1; }
int bproc_lock(int fd, int op, uint64_t ns) {
  begun = 1;
  struct sigaction old, act = { .sa_handler = deadline };
  sigset_t alarm_set, saved;
  struct itimerval timer = {0};
  if (ns) {
    uint64_t us = (ns + 999) / 1000;
    timer.it_value.tv_sec = us / 1000000;
    timer.it_value.tv_usec = us % 1000000;
    /* Cover a deadline delivered between arming the timer and entering flock. */
    timer.it_interval.tv_usec = 1000;
    sigemptyset(&act.sa_mask);
    sigemptyset(&alarm_set); sigaddset(&alarm_set, SIGALRM);
    if (sigprocmask(SIG_UNBLOCK, &alarm_set, &saved)) return errno;
    if (sigaction(SIGALRM, &act, &old) || setitimer(ITIMER_REAL, &timer, 0)) return errno;
  }
  int e;
  /* 256 asks for a lock of fcntl that belongs to the open file, as flock's do. */
  struct flock all = { .l_type = op & LOCK_UN ? F_UNLCK : op & LOCK_SH ? F_RDLCK : F_WRLCK, .l_whence = SEEK_SET };
  int how = op & LOCK_NB ? 37 : 38; /* F_OFD_SETLK, F_OFD_SETLKW */
  do { e = (op & 256 ? fcntl(fd, how, &all) : flock(fd, op)) ? errno : 0; } while (e == EINTR && !expired);
  if (op & 256 && e == EACCES) e = EAGAIN;
  if (ns) {
    setitimer(ITIMER_REAL, &(struct itimerval){0}, 0);
    sigaction(SIGALRM, &old, 0);
    sigprocmask(SIG_SETMASK, &saved, 0);
  }
  return expired && e == EINTR ? EAGAIN : e;
}
