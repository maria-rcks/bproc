/* The first code of the static binary, built for any x86-64. The rest needs AVX2 and its companions,
   so on a processor without them the original runs instead, with every word unchanged. The way to the
   original is here too, for all processors. */
typedef unsigned long ul;

static long call3(long n, const void *a, const void *b, const void *c) {
  long r;
  __asm__ volatile("syscall" : "=a"(r) : "a"(n), "D"(a), "S"(b), "d"(c) : "rcx", "r11", "memory");
  return r;
}

static void cpuid(unsigned leaf, unsigned *b, unsigned *c) {
  unsigned a = leaf, d;
  *c = 0;
  __asm__ volatile("cpuid" : "+a"(a), "=b"(*b), "+c"(*c), "=d"(d));
}

static int fast_enough(void) {
  unsigned b, c, lo, hi;
  cpuid(1, &b, &c);
  /* FMA, MOVBE, OSXSAVE, F16C */
  if ((c & 0x28401000u) != 0x28401000u) return 0;
  __asm__ volatile("xgetbv" : "=a"(lo), "=d"(hi) : "c"(0));
  if ((lo & 6) != 6) return 0;
  cpuid(7, &b, &c);
  /* BMI1, AVX2, BMI2 */
  return (b & 0x128u) == 0x128u;
}

static const char *base(const char *s) {
  const char *r = s;
  for (; *s; s++) if (*s == '/') r = s + 1;
  return r;
}

/* Whether bproc answers to `name`. Nothing else is ever started. The list is that of src/main.blood. */
static int is_tool(const char *name) {
  static const char all[] = " ps ss lsof free kill pgrep pkill uptime top mount umount watch pstree fuser lsblk findmnt netstat setsid flock renice ionice taskset vmstat ";
  if (!*name) return 0;
  for (const char *p = all; p[1]; p++) {
    if (*p != ' ') continue;
    int k = 0;
    while (name[k] && name[k] != ' ' && p[1 + k] == name[k]) k++;
    if (!name[k] && p[1 + k] == ' ') return 1;
  }
  return 0;
}

/* The mark all Blood tools share, and which one this is. The linker puts notes first in the file, and strip
   keeps them because they are loaded with the program. */
__attribute__((used, section(".note.blood-tool"), aligned(4))) static const struct { unsigned name, text, kind; char who[12], what[8]; } mark = {
    sizeof "blood-tool", sizeof "bproc", 1, "blood-tool", "bproc"};

extern void kit_start(void);
extern char **environ;

static int letter(char c) { return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_'; }

static int holds(const char *h, long n, const char *text, long size) {
  for (long i = 0; i + size <= n; i++) {
    long k = 0;
    while (k < size && h[i + k] == text[k]) k++;
    if (k == size) return 1;
  }
  return 0;
}

/* The first bytes of a file, or why not. */
static long head_of(const char *path, char *h, long size) {
  long fd = call3(2, path, (void *)0x80000, 0), n;
  if (fd < 0) return fd;
  n = call3(0, (void *)fd, h, (void *)size);
  call3(3, (void *)fd, 0, 0);
  return n;
}

/* What the program at `path` is to us. OURS: bproc, another Blood tool, or a script for one of them; it
   could hand the call back for ever. MAYBE: a script or a file that can't be read, which could lead back to
   us in ways that can't be seen from here. */
enum { FINE, OURS, MAYBE, ABSENT };
int bproc_candidate(const char *path) {
  static char h[1024];
  long n = head_of(path, h, sizeof h);
  if (n < 0) return call3(21, path, (void *)1, 0) == 0 ? MAYBE : ABSENT;
  if (holds(h, n, "blood-tool", sizeof "blood-tool")) return OURS;
  /* A copy of this very build that lost its notes still starts at the same address. */
  if (n >= 64 && h[0] == 127 && h[1] == 'E' && *(ul *)(h + 24) == (ul)kit_start) return OURS;
  if (n < 3 || h[0] != '#' || h[1] != '!') return FINE;
  long line = 2, from = 2;
  while (line < n && h[line] != '\n') line++;
  for (long i = 2; i + 5 <= line; i++)
    if (holds(h + i, 5, "bproc", 5) && !letter(h[i - 1]) && (i + 5 == line || !letter(h[i + 5]))) return OURS;
  while (from < line && (h[from] == ' ' || h[from] == '\t')) from++;
  char runs[256];
  long k = 0;
  while (from + k < line && k < 255 && h[from + k] != ' ' && h[from + k] != '\t') { runs[k] = h[from + k]; k++; }
  runs[k] = 0;
  n = head_of(runs, h, sizeof h);
  return n > 0 && holds(h, n, "blood-tool", sizeof "blood-tool") ? OURS : MAYBE;
}

static long put(char *to, long at, const char *s) { while (*s) to[at++] = *s++; return at; }

/* How many hand-overs led here without a pause, or -1 when there were too many.

   A wrapper, a packed copy of ourselves or a file that can't be read may lead back here, in ways that can't be
   seen from outside, and then for ever. What `exec`, `fork`, `env -i` and `sudo` all keep is the timer slack, by
   which the kernel may be late with a timer: usually 50,000 ns. We add at most 4 us to it. That is too little
   for anybody to notice, and holds the count of hand-overs and the second of the last one. Calls inside each
   other don't come close to the limit, a circle reaches it in about a second. */
enum { TOO_MANY = 200 };
static long count_round(void) {
  long now[2] = {0, 0}, slack = call3(157, (void *)30, 0, 0), mark, times = 0;
  if (slack <= 0) return 0;
  call3(228, (void *)1, now, 0);
  mark = slack % 10000;
  if (mark >= 16 && mark < 4096) {
    slack -= mark;
    /* A second later is still without a pause. */
    if (((now[0] - mark) & 15) <= 1) times = mark >> 4;
  } else if (mark) return 0;
  if (times >= TOO_MANY) return -1;
  call3(157, (void *)29, (void *)(slack + (times + 1) * 16 + (now[0] & 15)), 0);
  return times;
}

/* Becomes the original called `tool`, always by its full path, or returns when there is none. */
void bproc_hand_over(const char *tool, char **argv, char **envp) {
  static const char *const dirs[] = {"/usr/bin/", "/bin/", "/usr/sbin/", "/sbin/"};
  long size = 0;
  while (tool[size]) size++;
  if (size == 0 || size > 100 || count_round() < 0) return;
  for (int i = 0; i < 4; i++) {
    char path[128];
    long k = put(path, 0, dirs[i]);
    path[put(path, k, tool)] = 0;
    int kind = bproc_candidate(path);
    if (kind == FINE || kind == MAYBE) call3(59, path, argv, envp ? envp : environ);
  }
}

/* sp: argc, argv..., 0, envp..., 0, auxv... */
__attribute__((used)) void kit_gate(ul *sp) {
  if (fast_enough()) return;
  char **argv = (char **)(sp + 1), **envp = argv + sp[0] + 1;
  ul *aux = (ul *)envp;
  while (*aux) aux++;
  /* The path that was run (AT_EXECFN) knows the tool even under another name; then what it was called. */
  const char *names[2] = {"", sp[0] ? argv[0] : ""};
  for (aux++; aux[0]; aux += 2) if (aux[0] == 31) names[0] = (const char *)aux[1];
  /* `bproc NAME ...` is a call of NAME with the words from there on. */
  if (sp[0] > 1 && !is_tool(base(names[0])) && !is_tool(base(names[1]))) { argv++; names[1] = argv[0]; }
  for (int i = 0; i < 2; i++) if (is_tool(base(names[i]))) bproc_hand_over(base(names[i]), argv, envp);
  static const char no[] = "this processor lacks AVX2, and the original is missing\n";
  call3(1, (void *)2, no, (void *)(sizeof no - 1));
  call3(231, (void *)127, 0, 0);
}

__asm__(".globl kit_start\nkit_start:\n xor %ebp, %ebp\n mov %rsp, %rdi\n mov %rsp, %rbx\n mov %rdx, %r12\n and $-16, %rsp\n"
        " call kit_gate\n mov %rbx, %rsp\n mov %r12, %rdx\n jmp _start\n");
