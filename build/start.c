/* The first code of the static binary, built for any x86-64. The rest needs AVX2 and its companions,
   so on a processor without them the original runs instead, with every word unchanged. The way to the
   original is here too, for all processors. */
typedef unsigned long ul;

static long call3(long n, const void *a, const void *b, const void *c) {
  long r;
  __asm__ volatile("syscall" : "=a"(r) : "a"(n), "D"(a), "S"(b), "d"(c) : "rcx", "r11", "memory");
  return r;
}

/* Zeroed memory from the kernel, or 0. */
static void *fresh(long size) {
  register long flags __asm__("r10") = 0x22, fd __asm__("r8") = -1, at __asm__("r9") = 0;
  long r;
  __asm__ volatile("syscall" : "=a"(r) : "a"(9L), "D"(0L), "S"(size), "d"(3L), "r"(flags), "r"(fd), "r"(at) : "rcx", "r11", "memory");
  return r < 0 && r > -4096 ? 0 : (void *)r;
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
static int in_list(const char *name, const char *all) {
  if (!*name) return 0;
  for (const char *p = all; p[1]; p++) {
    if (*p != ' ') continue;
    int k = 0;
    while (name[k] && name[k] != ' ' && p[1 + k] == name[k]) k++;
    if (!name[k] && p[1 + k] == ' ') return 1;
  }
  return 0;
}

static int is_tool(const char *name) {
  return in_list(name, " ps ss lsof free kill pgrep pkill uptime top mount umount watch pstree fuser lsblk findmnt netstat setsid flock renice ionice taskset vmstat killall pmap pwdx ");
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

/* Whether the environment has a variable whose name begins with one of `beginnings`, which stand between blanks. */
int bproc_env_has(const char *beginnings) {
  for (char **v = environ; v && *v; v++)
    for (const char *p = beginnings; *p;) {
      long n = 0, k = 0;
      while (p[n] && p[n] != ' ') n++;
      while (k < n && (*v)[k] == p[k]) k++;
      if (n && k == n) return 1;
      p += n + (p[n] == ' ');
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

static int is_blank(char c) { return c == ' ' || c == '\t'; }

static const char *home(void) {
  for (char **v = environ; v && *v; v++) if (holds(*v, 5, "HOME=", 5)) return *v + 5;
  return "";
}

/* Whether a script leads to a Blood tool: by the program in its first line, by a path to one, also from `$HOME`
   or `~`, or by a call `bproc NAME` behind any path. Comments don't count. */
static int script_for_us(const char *h, long n) {
  char other[1024];
  char word[512];
  long first = 2;
  while (first < n && h[first] != '\n') first++;
  for (long at = 2; at < n;) {
    if (h[at] == '#' && (is_blank(h[at - 1]) || h[at - 1] == '\n')) {
      while (at < n && h[at] != '\n') at++;
      continue;
    }
    long from = at, k = 0, base_at = 0;
    while (at < n && (letter(h[at]) || holds("/.-+@%:,", 8, h + at, 1))) at++;
    if (at == from) { at++; continue; }
    /* Where a path begins: `~/x`, `$HOME/x`, `${HOME}/x`. */
    long p = from;
    int at_home = 0;
    if (h[from] == '/' && h[from - 1] == '~') at_home = 1;
    if (h[from] == '/' && from >= 7 && holds(h + from - 7, 7, "${HOME}", 7)) at_home = 1;
    if (at - from > 5 && h[from - 1] == '$' && holds(h + from, 5, "HOME/", 5)) { at_home = 1; p = from + 4; }
    if (at_home) for (const char *c = home(); *c && k < 250; c++) word[k++] = *c;
    for (long c = p; c < at && k < 511; c++) word[k++] = h[c];
    word[k] = 0;
    if (word[0] == '/' && ours(other, head_of(word, other, sizeof other))) return 1;
    for (long c = from; c < at; c++) if (h[c] == '/') base_at = c + 1 - from;
    if (at - from - base_at != 5 || !holds(h + from + base_at, 5, "bproc", 5)) continue;
    /* `#!/usr/bin/env bproc` */
    if (at <= first) return 1;
    /* `bproc ps`, or `bproc $NAME`, but not `--log /var/log/bproc "$@"`. */
    long next = at;
    while (next < n && (is_blank(h[next]) || h[next] == '"' || h[next] == '\'' || h[next] == '}')) next++;
    for (k = 0; next + k < n && k < 30 && letter(h[next + k]); k++) word[k] = h[next + k];
    word[k] = 0;
    if (next > at && (is_tool(word) || (next + 1 < n && h[next] == '$' && h[next + 1] != '@' && h[next + 1] != '*'))) return 1;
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

/* The folders where an original may be: the usual ones, those of other systems, and then whatever `PATH` names
   in full. Writes the path of `tool` in the folder `i`, and returns 0 behind the last one. */
enum { PLACES = 64, LONG = 600 };
static int candidate(int i, const char *tool, char *path) {
  static const char *const dirs[] = {"/usr/bin/", "/bin/", "/usr/sbin/", "/sbin/", "/usr/local/sbin/", "/usr/local/bin/", "/run/wrappers/bin/", "/run/current-system/sw/bin/", "/nix/var/nix/profiles/default/bin/"};
  int fixed = sizeof dirs / sizeof *dirs;
  if (i < fixed) { place(path, dirs[i], tool); return 1; }
  const char *p = "";
  for (char **v = environ; v && *v; v++) if (holds(*v, 5, "PATH=", 5)) { p = *v + 5; break; }
  for (i -= fixed; *p; i--) {
    long n = 0;
    while (p[n] && p[n] != ':') n++;
    if (i == 0) {
      path[0] = 0;
      if (p[0] == '/' && n < LONG - 110) {
        for (long k = 0; k < n; k++) path[k] = p[k];
        path[n] = '/';
        place(path + n + 1, "", tool);
      }
      return 1;
    }
    p += n + (p[n] == ':');
  }
  return 0;
}

/* Whether these first bytes of a file say that it is one of us. */
static int one_of_us(const char *h, long n) {
  return ours(h, n) || (n >= 64 && h[0] == 127 && h[1] == 'E' && *(ul *)(h + 24) == (ul)kit_start);
}

/* Finds the original called `tool` after the first `from` places, and writes its path. Returns the number of
   its place, or -1.

   It must not be one of us, or the call would go round for ever. Our tools carry a mark. A copy that lost it,
   is packed or can't be read doesn't show what it is, so one like that is started. If it was bproc, then that
   bproc runs from the very file it would start next, and knows it. `self` is the path it was started by.

   A script that calls the tool by its name calls itself, with or without us. That is its own affair. */
static int find(const char *tool, const char *self, int from, char *path) {
  /* The mark is at the start. A script is read whole, up to this size. As a block of the kernel's and not as part
     of the program's data, it costs the calls nothing that never come here. */
  enum { WHOLE = 65536 };
  char *h = fresh(WHOLE);
  if (!h) return -1;
  struct file me = {0, 0}, at[PLACES];
  long size = 0;
  int mine = PLACES, all = 0;
  while (tool[size]) size++;
  if (size == 0 || size > 100) return -1;
  int known = self && *self && look(self, &me), hidden = 0;
  if (known) {
    long n = head_of(self, h, 1024);
    hidden = !ours(h, n);
  }
  for (; all < PLACES && candidate(all, tool, path); all++) {
    if (!look(path, &at[all])) at[all].device = at[all].number = 0;
    if (known && same(&at[all], &me) && all < mine) mine = all;
  }
  for (int i = from; i < all; i++) {
    /* Nothing there, this very file, or one that had its turn under another path. */
    int skip = !at[i].number || (known && same(&at[i], &me));
    for (int j = 0; j < i; j++) skip |= same(&at[i], &at[j]);
    if (skip) continue;
    candidate(i, tool, path);
    long n = head_of(path, h, 1024);
    if (one_of_us(h, n)) continue;
    if (n > 2 && h[0] == '#' && h[1] == '!' && script_for_us(h, head_of(path, h, WHOLE))) continue;
    /* Two copies that hide what they are could start each other. So when this file is such a one, there is no
       way back to one before it. */
    if (hidden && i < mine && mine < PLACES && (n < 0 || holds(h, n, "UPX!", 4))) continue;
    if (call3(21, path, (void *)1, 0) == 0) return i;
  }
  return -1;
}

/* Whether anything called `tool` is there that isn't surely one of us: also a script that names us, and a file
   that can't be read or run. What bproc only does on a system without an original is not for such a one. */
int bproc_has_original(const char *tool, const char *self) {
  char h[1024];
  char path[LONG];
  struct file me = {0, 0}, it;
  long size = 0;
  while (tool[size]) size++;
  if (size == 0 || size > 100) return 1;
  int known = self && *self && look(self, &me);
  for (int i = 0; candidate(i, tool, path); i++) {
    if (!look(path, &it) || (known && same(&it, &me))) continue;
    if (!one_of_us(h, head_of(path, h, sizeof h))) return 1;
  }
  return 0;
}

/* Becomes the original called `tool`, always by its full path, or returns when there is none. */
void bproc_hand_over(const char *tool, char **argv, const char *self) {
  /* Also applies at the CPU gate and on allocation failure. */
  if (in_list(tool, " watch pstree fuser lsblk findmnt netstat setsid flock renice ionice taskset vmstat killall pmap pwdx ")) return;
  if (argv[0] && in_list(tool, " ps ")) for (char **arg = argv + 1; *arg; arg++)
    if ((*arg)[0] == '-' && (*arg)[1] == 'C') return;
  /* The CPU gate, allocation failures and ordinary handovers all meet here.
     Match the whole setting without libc or allocation, before looking for a tool. */
  static const char only[] = "BPROC_NATIVE_ONLY=1";
  for (char **v = environ; v && *v; v++) {
    long k = 0;
    while (only[k] && (*v)[k] == only[k]) k++;
    if (!only[k] && !(*v)[k]) for (;;) call3(231, (void *)125, 0, 0);
  }
  char path[LONG];
  for (int i = find(tool, self, 0, path); i >= 0; i = find(tool, self, i + 1, path)) call3(59, path, argv, environ);
}

/* What an answer without memory for it comes to. Nothing here may ask for any. While nothing was printed and nothing
   changed, the original can still do the whole call; `begun` says otherwise. */
__attribute__((noreturn)) void bproc_without_memory(int begun) {
  static const char why[] = ": to the original: memory ran out\n", no[] = ": out of memory\n";
  /* The words stand before the environment, and their number before them. To keep the place from the start on would
     cost every call a page. */
  ul *aux = (ul *)environ, *sp = aux - 2, words = 0;
  while (*sp != words) { sp--; words++; }
  char **argv = (char **)(sp + 1);
  while (*aux) aux++;
  const char *self = "";
  for (aux++; aux[0]; aux += 2) if (aux[0] == 31) self = (const char *)aux[1];
  /* As in src/main.blood: what it was called, then the path that was run. */
  const char *tool = sp[0] ? base(argv[0]) : "";
  if (!is_tool(tool) && is_tool(base(self))) tool = base(self);
  if (!is_tool(tool) && sp[0] > 1) tool = base(*++argv);
  long n = 0;
  while (tool[n]) n++;
  if (!begun) {
    if (bproc_env_has("BPROC_WHY=")) { call3(1, (void *)2, tool, (void *)n); call3(1, (void *)2, why, (void *)(sizeof why - 1)); }
    bproc_hand_over(tool, argv, self);
  }
  call3(1, (void *)2, tool, (void *)n);
  call3(1, (void *)2, no, (void *)(sizeof no - 1));
  /* 1 from `pgrep` and `pkill` would mean that nobody was found. */
  long failed = tool[0] == 'p' && (tool[1] == 'g' || tool[1] == 'k') ? 3 : 1;
  for (;;) call3(231, (void *)(begun ? failed : 127L), 0, 0);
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
