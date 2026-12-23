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

static int ours(const char *h, long n) { return n > 0 && holds(h, n, "blood-tool", sizeof "blood-tool"); }

/* Whether a script leads to a Blood tool: by the program in its first line, by a path to one, or by the word
   `bproc`, all outside of comments. */
static int script_for_us(const char *h, long n) {
  static char other[1024];
  long at = 2;
  while (at < n) {
    if (h[at] == '\n') {
      at++;
      while (at < n && (h[at] == ' ' || h[at] == '\t')) at++;
      if (at < n && h[at] == '#') while (at < n && h[at] != '\n') at++;
      continue;
    }
    char word[256];
    long k = 0;
    while (at + k < n && k < 255 && (letter(h[at + k]) || holds("/.-+@%:,", 8, h + at + k, 1))) { word[k] = h[at + k]; k++; }
    word[k] = 0;
    if (k == 5 && holds(word, 5, "bproc", 5)) return 1;
    if (word[0] == '/' && ours(other, head_of(word, other, sizeof other))) return 1;
    at += k ? k : 1;
  }
  return 0;
}

struct file { ul device, number; };
static int look(const char *path, struct file *f) {
  ul st[18];
  if (call3(4, path, st, 0) != 0) return 0;
  f->device = st[0];
  f->number = st[1];
  return 1;
}

static int same(const struct file *a, const struct file *b) { return a->device == b->device && a->number == b->number; }

static void place(char *path, const char *dir, const char *tool) {
  while (*dir) *path++ = *dir++;
  while ((*path++ = *tool++)) {}
}

/* Finds the original called `tool` after the first `from` places, and writes its path. Returns the number of
   its place, or -1.

   It must not be one of us, or the call would go round for ever. Our tools carry a mark. A copy that lost it,
   is packed or can't be read doesn't show what it is, so one like that is started. If it was bproc, then that
   bproc runs from the very file it would start next, and knows it. `self` is the path it was started by.

   A script that calls the tool by its name calls itself, with or without us. That is its own affair. */
static int find(const char *tool, const char *self, int from, char *path) {
  static const char *const dirs[] = {"/usr/bin/", "/bin/", "/usr/sbin/", "/sbin/"};
  static char h[1024];
  struct file me = {0, 0}, at[4];
  long size = 0;
  int mine = 4;
  while (tool[size]) size++;
  if (size == 0 || size > 100) return -1;
  int known = self && *self && look(self, &me);
  for (int i = 0; i < 4; i++) {
    place(path, dirs[i], tool);
    if (!look(path, &at[i])) at[i].device = at[i].number = 0;
    if (known && same(&at[i], &me) && i < mine) mine = i;
  }
  for (int i = from; i < 4; i++) {
    /* Nothing there, this very file, or one that had its turn under another path. */
    int skip = !at[i].number || (known && same(&at[i], &me));
    for (int j = 0; j < i; j++) skip |= same(&at[i], &at[j]);
    if (skip) continue;
    place(path, dirs[i], tool);
    long n = head_of(path, h, sizeof h);
    if (ours(h, n)) continue;
    if (n >= 64 && h[0] == 127 && h[1] == 'E' && *(ul *)(h + 24) == (ul)kit_start) continue;
    if (n > 2 && h[0] == '#' && h[1] == '!' && script_for_us(h, n)) continue;
    /* Two hidden copies could start each other: from the second there is no way back to the first. */
    if (mine < 4 && i < mine && (n < 0 || holds(h, n, "UPX!", 4))) continue;
    if (call3(21, path, (void *)1, 0) == 0) return i;
  }
  return -1;
}

int bproc_has_original(const char *tool, const char *self) {
  char path[128];
  return find(tool, self, 0, path) >= 0;
}

/* Becomes the original called `tool`, always by its full path, or returns when there is none. */
void bproc_hand_over(const char *tool, char **argv, const char *self) {
  char path[128];
  for (int i = find(tool, self, 0, path); i >= 0; i = find(tool, self, i + 1, path)) call3(59, path, argv, environ);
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
  environ = envp;
  for (int i = 0; i < 2; i++) if (is_tool(base(names[i]))) bproc_hand_over(base(names[i]), argv, names[0]);
  static const char no[] = "this processor lacks AVX2, and the original is missing\n";
  call3(1, (void *)2, no, (void *)(sizeof no - 1));
  call3(231, (void *)127, 0, 0);
}

__asm__(".globl kit_start\nkit_start:\n xor %ebp, %ebp\n mov %rsp, %rdi\n mov %rsp, %rbx\n mov %rdx, %r12\n and $-16, %rsp\n"
        " call kit_gate\n mov %rbx, %rsp\n mov %r12, %rdx\n jmp _start\n");
