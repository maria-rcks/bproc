#!/usr/bin/env python3
"""Runs each form through the original and through bproc, and compares output, errors and exit code.

usage: same.py BPROC FORMS [-v] [-k TEXT] [-s N/M]     as root in the throwaway container that runs zoo.py

FORMS has one call per line, as in a shell. `VAR=value` in front sets the environment. Both programs
get the same process number, so they look the same in the lists. Their own line is left out, because
its memory and state are really different. When the two disagree the pair runs again, because time
passes between two calls. A call that goes to the original counts as handed over, not as the same.
"""
import os, shlex, sys, tempfile

def main():
    args = [a for a in sys.argv[1:] if a not in ("-v",)]
    verbose = "-v" in sys.argv
    pick = ""
    if "-k" in args:
        i = args.index("-k"); pick = args[i + 1]; del args[i:i + 2]
    part, parts = 0, 1
    if "-s" in args:
        i = args.index("-s"); part, parts = map(int, args[i + 1].split("/")); del args[i:i + 2]
    ours, forms = args
    folder = tempfile.mkdtemp(prefix="same-")
    os.chmod(folder, 0o755)
    counts = {"same": 0, "handed": 0, "different": 0}
    for n, line in enumerate(open(forms, encoding="utf-8", errors="surrogateescape")):
        if n % parts != part: continue
        line = line.rstrip("\n")
        if not line.strip() or line.startswith("#") or pick not in line: continue
        words = shlex.split(line)
        env = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME")}
        while "=" in words[0] and words[0].split("=")[0].isidentifier():
            k, v = words.pop(0).split("=", 1); env[k] = v
        link = os.path.join(folder, words[0])
        if not os.path.lexists(link): os.symlink(os.path.abspath(ours), link)
        real = next(d + words[0] for d in ("/usr/bin/", "/usr/sbin/", "/bin/", "/sbin/") if os.path.exists(d + words[0]))
        verdict, detail = compare(real, link, words, env)
        counts[verdict] += 1
        if verdict == "different" or (verbose and verdict == "handed"):
            print(f"{verdict}: {line}{detail}")
    print(", ".join(f"{v} {k}" for k, v in counts.items()))
    return 1 if counts["different"] else 0

PID = 30000

def run(path, words, env):
    """Returns output, errors and status of `path`, running as process PID."""
    out, err = tempfile.TemporaryFile(), tempfile.TemporaryFile()
    for _ in range(20):
        with open("/proc/sys/kernel/ns_last_pid", "w") as f: f.write(str(PID - 1))
        pid = os.fork()
        if pid == 0:
            try:
                if os.getpid() != PID: os._exit(99)
                null = os.open("/dev/null", os.O_RDONLY)
                os.dup2(null, 0); os.dup2(out.fileno(), 1); os.dup2(err.fileno(), 2)
                os.execve(path, words, env)
            finally: os._exit(98)
        _, status = os.waitpid(pid, 0)
        code = os.waitstatus_to_exitcode(status)
        if code != 99: break
    out.seek(0); err.seek(0)
    return out.read(), err.read(), code

def still(text):
    """The output without the lines of this test itself."""
    mine = [str(p).encode() for p in (PID, os.getpid())]
    return [l for l in text.split(b"\n") if not any(m in l.split()[:8] for m in mine)]

def compare(real, link, words, env):
    for _ in range(4):
        a = run(real, words, env)
        b = run(link, words, {**env, "BPROC_WHY": "1"})
        if b": to the original: " in b[1]: return "handed", "   (" + b[1].split(b"original: ")[1].split(b"\n")[0].decode() + ")"
        c = run(real, words, env)
        for x in (a, c):
            if (still(x[0]), x[1], x[2]) == (still(b[0]), b[1], b[2]): return "same", ""
    x, y = still(c[0]), still(b[0])
    text = f"\n   exit {c[2]} and {b[2]}" if c[2] != b[2] else ""
    if c[1] != b[1]: text += f"\n   errors {c[1][:200]!r}\n      and {b[1][:200]!r}"
    if len(x) != len(y): text += f"\n   {len(x)} and {len(y)} lines"
    n = 0
    for p, q in zip(x, y):
        if p != q:
            text += f"\n   - {p[:170]!r}\n   + {q[:170]!r}"; n += 1
            if n == 3: break
    return "different", text

sys.exit(main())
