#!/usr/bin/env python3
"""Random calls through the original and bproc.   usage: fuzz.py BPROC KIND SEED SECONDS

       fuzz.py BPROC numbers PART PARTS

KIND is `pgrep`, for random patterns, or `ps`, for random options. `numbers` gives every option that takes a
number, and every variable, all spellings of one that C reads in its own way, PART of PARTS of them.
As root in the container that runs zoo.py. Prints every call that differs, and how many bproc answered itself.
"""
import os, random, shlex, sys, tempfile, time
sys.argv, args = sys.argv[:1] + ["-", "/dev/null"], sys.argv[1:]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import same
still = same.still
# What `top` says about the whole machine is another thing at every call.
same.still = lambda text: [l for l in still(text) if not l.startswith((b"top - ", b"%Cpu", b"MiB "))]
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

def spellings(n, small=False):
    """`n` and what looks like it: by eights and sixteens, with signs, blanks and letters, and past what fits."""
    out = [str(n), "0%d" % n, "00%d" % n, "0%o" % n, "0x%x" % n, "0X%X" % n, "+%d" % n, " %d" % n, "%d " % n, "\t%d" % n, "%dx" % n, "%d.0" % n, "%d," % n, ",%d" % n, "%de0" % n, "0b11", "08", "00", "0", "-0", "+0", "", " ", "x", "\u0663"]
    return out if small else out + ["-%d" % n, "%d" % (n + 2**32), "%d" % (n + 2**64), "2147483647", "2147483648", "4294967294", "4294967295", "4294967296", "18446744073709551615", "9" * 30, "%d,0%o" % (n, n), "%d %d" % (n, n + 1), "%d-%d" % (n, n + 1)]

PID, UID, PORT, NONE = 100, 1000, 3000, 4000000
NUMBERS = [(f, PID) for f in """ps -p {}|ps p {}|ps {}|ps --pid {}|ps --pid={}|ps -p{}|ps -q {}|ps q {}|ps --quick-pid {}|ps --ppid {}|ps --ppid={}|ps -s {}|ps --sid {}|ps -g {}|ps --group {}|ps -t {}|ps t {}|ps -o pid= -p {}|ps -N -p {}
    |pgrep -P {}|pgrep --parent {}|pgrep -g {}|pgrep -s {}|pgrep --session={}|pkill -0 -e -P {}|pkill -0 -e -s {}|pkill -0 -g {}|kill -0 {}|kill -0 -- {}|kill -0 -{}|kill -s 0 {}|kill -0 1 {}|lsof -p {}|lsof -a -p {} -d cwd|lsof -a -g {} -d cwd|top -b -n1 -p {}|top -b -n1 -p{}""".replace("\n    ", "").split("|")]
NUMBERS += [(f, UID) for f in "ps -u {}|ps -U {}|ps -G {}|ps --user {}|ps --User {}|ps U {}|ps -g {}|pgrep -u {}|pgrep -U {}|pgrep -G {}|pgrep --euid={}|pkill -0 -e -u {}|pkill -0 -U {}|pkill -0 -G {}|lsof -a -u {} -d cwd|lsof -a -u ^{} -d cwd|top -b -n1 -u {}|top -b -n1 -U {}".split("|")]
NUMBERS += [(f, PORT) for f in "ss -tan sport = :{}|ss -tan sport :{}|ss -tan dport = :{}|ss -ltn sport ge :{}|ss -tan sport != :{}|ss -tan src 127.0.0.1:{}|ss -tan dst 127.0.0.1:{}|lsof -nP -i :{}|lsof -nP -iTCP:{}|lsof -nP -i TCP@127.0.0.1:{}|lsof -nP -iTCP:{}-3100|lsof -nP -iTCP:22-{}|lsof -nP -iTCP:22,{}".split("|")]
NUMBERS += [(f, 127) for f in "ss -tan src {}.0.0.1|lsof -nP -i @{}.0.0.1".split("|")] + [(f, 1) for f in "ss -tan src 127.0.0.{}|lsof -nP -i @127.0.0.{}|lsof -nP -i {}|lsof -a -p 100 -d {}|lsof -a -p 100 -d 0-{}|lsof -a -p 100 -d ^{}".split("|")]
NUMBERS += [(f, 70) for f in "ps -eo pid,args --cols {}|ps -eo pid,args --columns={}|ps -eo pid,args --width {}|ps -eo pid,args --rows {}|ps -eo pid,args --lines={}|ps -eo args:{}|ps -eo pid:{},comm|ps -eo comm:{}=X,pid|COLUMNS={} ps -eo pid,args|LINES={} ps -eo pid,args|COLUMNS={} top -b -n1 -w|LINES={} top -b -n1|top -b -n1 -w {}|top -b -n1 -w{}".split("|")]
# How often a letter comes in a pattern.
NUMBERS += [(f, 2) for f in ("pgrep -f e{{}}", "pgrep -f e{{},}", "pgrep -f e{1,{}}", "pgrep -f (l|e){{}}e", "pkill -0 -e -f e{{}}")]
# Counts and pauses, where a large one would take for ever.
NUMBERS += [(f, 1, True) for f in "free -s {} -c 1|free -s .{} -c 2|free -s 0.0{} -c 2|free -c {} -s .01|top -b -n {} -d .1|top -b -n{} -d.1|top -b -n1 -d {}|top -b -n2 -d .0{}|COLUMNS={} ss -tan|COLUMNS=7{} ss -tan".split("|")]
# Past 32 bits `kill -N` means process 1, or everybody.
NUMBERS += [(f"kill -{{}} {NONE}", 9, True)]
# As the number of a signal, only to those who aren't there.
NUMBERS += [(f, 9) for f in f"kill -s {{}} {NONE}|kill --signal {{}} {NONE}|kill -l {{}}|pkill -{{}} nosuch|pkill --signal {{}} nosuch|pkill --signal={{}} nosuch|pgrep --signal {{}} nosuch".split("|")]

def numbers():
    for form, *how in NUMBERS:
        for n in spellings(*how):
            words = [w.replace("{}", n, 1) for w in form.split(" ")]
            env = {}
            while "=" in words[0]: k, v = words.pop(0).split("=", 1); env[k] = v
            yield words, env

if kind == "numbers":
    calls = [c for k, c in enumerate(numbers()) if k % int(seconds) == seed]
    make, more = (lambda: calls.pop()), (lambda: calls)
else:
    end = time.time() + seconds
    make, more = (lambda: ({"pgrep": pgrep, "ps": ps}[kind](), {})), (lambda: time.time() < end)
folder = tempfile.mkdtemp(prefix="fuzz-"); os.chmod(folder, 0o755)
counts = {"same": 0, "handed": 0, "different": 0}
while more():
    w, extra = make(); link = os.path.join(folder, w[0])
    if not os.path.lexists(link): os.symlink(os.path.abspath(ours), link)
    env = {"PATH": os.environ["PATH"], "HOME": "/root"}
    env.update(extra)
    if r.random() < .3: env["LC_ALL"] = "C.UTF-8"
    if kind == "ps" and r.random() < .1: env["COLUMNS"] = str(r.randint(1, 150))
    real = next(d + w[0] for d in ("/usr/bin/", "/usr/sbin/", "/bin/", "/sbin/") if os.path.exists(d + w[0]))
    verdict, detail = same.compare(real, link, w, env, {"/proc/meminfo": same.memory(7)} if w[0] == "free" else {})
    counts[verdict] += 1
    if verdict == "different": print("different:", " ".join(k + "=" + v for k, v in env.items() if k in ("LC_ALL", "COLUMNS", "LINES")), shlex.join(w), detail)
print(", ".join(f"{v} {k}" for k, v in counts.items()))
