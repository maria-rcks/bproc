/* The first code of the static binary, built for any x86-64. The rest needs AVX2 and its companions,
   so on a processor without them the original runs instead, with every word and variable unchanged. */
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

static int holds(const char *h, long n, const char *text, long size) {
  for (long i = 0; i + size <= n; i++) {
    long k = 0;
    while (k < size && h[i + k] == text[k]) k++;
    if (k == size) return 1;
  }
  return 0;
}

/* Whether `path` may be bproc, a script that starts it, or another Blood tool, which could hand the call back
   for ever: its start says so, or can't be read. */
static int is_ours(const char *path) {
  static char h[1024];
  long fd = call3(2, path, (void *)0x80000, 0), n;
  if (fd < 0) return fd != -2 && fd != -20;
  n = call3(0, (void *)fd, h, (void *)sizeof h);
  call3(3, (void *)fd, 0, 0);
  return n < 0 || holds(h, n, "bproc", 5) || holds(h, n, "blood-tool", sizeof "blood-tool");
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
  static const char *const dirs[] = {"/usr/bin/", "/bin/", "/usr/sbin/", "/sbin/"};
  for (int i = 0; i < 8; i++) {
    if (!is_tool(base(names[i >> 2]))) continue;
    char path[300];
    int n = 0;
    for (const char *p = dirs[i & 3]; *p; p++) path[n++] = *p;
    for (const char *p = base(names[i >> 2]); *p && n < 299; p++) path[n++] = *p;
    path[n] = 0;
    if (!is_ours(path)) call3(59, path, argv, envp);
  }
  static const char no[] = "this processor lacks AVX2, and the original is missing\n";
  call3(1, (void *)2, no, (void *)(sizeof no - 1));
  call3(231, (void *)127, 0, 0);
}

__asm__(".globl kit_start\nkit_start:\n xor %ebp, %ebp\n mov %rsp, %rdi\n mov %rsp, %rbx\n mov %rdx, %r12\n and $-16, %rsp\n"
        " call kit_gate\n mov %rbx, %rsp\n mov %r12, %rdx\n jmp _start\n");
