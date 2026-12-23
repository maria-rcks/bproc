#!/usr/bin/env python3
"""Random calls through the original and bproc.   usage: fuzz.py BPROC KIND SEED SECONDS

KIND is `pgrep`, for random patterns, or `ps`, for random options. As root in the container that runs
zoo.py. Prints every call that differs, and how many bproc answered itself.
"""
import os, random, shlex, sys, tempfile, time
sys.argv, args = sys.argv[:1] + ["-", "/dev/null"], sys.argv[1:]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.exit = lambda *a: None
import same
ours, kind, seed, seconds = args[0], args[1], int(args[2]), float(args[3])
r = random.Random(seed)

def texts():
    for pid in filter(str.isdigit, os.listdir("/proc")):
        for f in ("comm", "cmdline"):
            try: d = open(f"/proc/{pid}/{f}", "rb").read().replace(b"\0", b" ")[:80]
            except OSError: continue
            yield d.decode("ascii", "ignore").strip()
words = [t for t in texts() if t]

def quote(c): return "\\" + c if c in "\\.[]{}()*+?^$|" else c

def atom(depth):
    k = r.random()
    t = r.choice(words); i = r.randrange(len(t)); piece = t[i:i + r.choice([1, 1, 2, 3, 5])]
    if k < .55: return "".join(quote(c) for c in piece if 32 <= ord(c) < 127) or "s"
    if k < .65: return "."
    if k < .8:
        c = r.choice("aeilnops0123w "); return r.choice(["[%s]" % c, "[^%s]" % c, "[a-z]", "[0-9]", "[^a-z]", "[%s-]" % c, "[a-e%s]" % c, "[[:digit:]]", "[]%s]" % c])
    if depth > 2: return "e"
    return "(" + choice(depth + 1) + ")"

def row(depth):
    s = "".join(atom(depth) + r.choice(["", "", "", "", "*", "+", "?", "{2}", "{1,3}", "{2,}", ".*"]) for _ in range(r.choice([1, 1, 2, 2, 3, 4])))
    return r.choice(["", "", "", "^"]) + s + r.choice(["", "", "", "$"])

def choice(depth): return "|".join(row(depth) for _ in range(r.choice([1, 1, 1, 2, 3])))

def pgrep():
    p = choice(0)
    if r.random() < .05: i = r.randrange(len(p) + 1); p = p[:i] + r.choice("*+?(){}[]|^$\\") + p[i:]
    o = r.choice([["-f"], ["-f"], ["-fx"], ["-fi"], ["-fc"], ["-fv"], ["-fl"], [], ["-x"], ["-i"]])
    return ["pgrep"] + o + ["--", p]

FIELDS = [l.split(',')[0] for l in "pid,ppid,pgid,sid,user,uid,ruser,group,comm,args,cmd,stat,state,etime,etimes,time,cputimes,lstart,start,stime,bsdtime,pcpu,c,cp,pmem,rss,vsz,sz,size,ni,pri,opri,nlwp,tty,tname,tpgid,psr,cls,f,wchan,min_flt,maj_flt,drs,trs,rtprio,policy,exe,fname,suser,fgroup".replace(",", ",\n").split()]

def ps():
    w = ["ps"]
    pids = [p for p in os.listdir("/proc") if p.isdigit() and int(p) < 200]
    def cols():
        out = []
        for _ in range(r.randint(1, 6)):
            f = r.choice(FIELDS)
            if r.random() < .2: f += ":%d" % r.randint(1, 30)
            if r.random() < .15: f += "=" + r.choice(["", "X", "LONGER-NAME", "ab"])
            out.append(f)
        return ",".join(["pid"] + out)
    for _ in range(r.randint(1, 4)):
        w += r.choice([lambda: ["-e"], lambda: ["ax"], lambda: ["-o", cols()], lambda: ["-o" + cols()], lambda: ["u"], lambda: ["-f"], lambda: ["-l"], lambda: ["-j"],
            lambda: ["-p", ",".join(r.sample(pids, r.randint(1, 4)))], lambda: ["-C", r.choice(["sleep", "zoo-wait", "python3,sleep", "x"])],
            lambda: ["--ppid", r.choice(["100", "1", "145,147"])], lambda: ["-u", r.choice(["root", "dev", "33,dev"])], lambda: ["--sort", ",".join(r.choice(["", "-", "+"]) + r.choice(FIELDS) for _ in range(r.randint(1, 3)))],
            lambda: ["--cols", str(r.randint(1, 200))], lambda: ["--forest"], lambda: ["ww"], lambda: ["w"], lambda: ["h"], lambda: ["--no-headers"], lambda: [r.choice(["-a", "-d", "-N", "-H", "-F", "-y", "-c", "a", "x", "r", "f", "l", "j", "v", "s", "e", "c", "n", "S", "-w", "T", "-A"])],
            lambda: ["-t", r.choice(["pts/0", "-", "pts/0,pts/1"])], lambda: ["-s", r.choice(["100", "138"])], lambda: ["-g", "100"], lambda: ["-G", "dev"], lambda: ["-q", r.choice(pids)]])()
    return w

make = {"pgrep": pgrep, "ps": ps}[kind]
folder = tempfile.mkdtemp(prefix="fuzz-"); os.chmod(folder, 0o755)
counts = {"same": 0, "handed": 0, "different": 0}
end = time.time() + seconds
while time.time() < end:
    w = make(); link = os.path.join(folder, w[0])
    if not os.path.lexists(link): os.symlink(os.path.abspath(ours), link)
    env = {"PATH": os.environ["PATH"], "HOME": "/root"}
    if r.random() < .3: env["LC_ALL"] = "C.UTF-8"
    if kind == "ps" and r.random() < .1: env["COLUMNS"] = str(r.randint(1, 150))
    verdict, detail = same.compare("/usr/bin/" + w[0], link, w, env, {})
    counts[verdict] += 1
    if verdict == "different": print("different:", " ".join(k + "=" + v for k, v in env.items() if k in ("LC_ALL", "COLUMNS")), shlex.join(w), detail)
print(", ".join(f"{v} {k}" for k, v in counts.items()))
