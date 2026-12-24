#!/usr/bin/env python3
"""The edges of a call: pipes nobody reads, full disks, few open files, threads instead of processes.

usage: edges.py BPROC [-v], as root in a throwaway container with /tmp/zoo-wait
"""
import hashlib, os, re, resource, subprocess, sys, threading, time

ours = os.path.abspath(sys.argv[1]); folder = "/tmp/edges"; os.makedirs(folder, exist_ok=True)
TOOLS = ["ps", "ss", "lsof", "free", "kill", "pgrep", "pkill", "uptime", "mount", "umount"]
for t in TOOLS:
    if os.path.lexists(f"{folder}/{t}"): os.unlink(f"{folder}/{t}")
    os.symlink(ours, f"{folder}/{t}")
real = {t: next(d + t for d in ("/usr/bin/", "/usr/sbin/", "/bin/", "/sbin/") if os.path.exists(d + t)) for t in TOOLS}
crowd = [subprocess.Popen(["/tmp/zoo-wait", "y" * 3000]) for _ in range(300)]
threading.Thread(target=time.sleep, args=(3600,), daemon=True).start(); time.sleep(.5)
# More than one processor's work: threads that count together, and children that were waited for.
busy = os.fork()
if busy == 0:
    for _ in range(4): threading.Thread(target=lambda: [hashlib.pbkdf2_hmac("sha256", b"x", b"y", 200000) for _ in range(10**6)], daemon=True).start()
    time.sleep(3600)
thread = next(t for t in os.listdir("/proc/self/task") if int(t) != os.getpid())

LONG = ["ps -eo args,args", "ps aux", "ps -ef --sort pid", "pgrep -a ''", "lsof"]
SHORT = ["ps -p 1", "ps -p 1 --sort pid", "free", "free -s .05 -c 3", "uptime", "pgrep -c .", "pgrep -x nosuch", "pkill -0 -e zoo", "mount", "ss -ltn", "lsof -p 1", "kill -0 1", "ps -p 999999"]
FORMS = [f"{t} | head -c1 >/dev/null; echo ${{PIPESTATUS[0]}}" for t in LONG] + [f"trap '' PIPE; {t} | head -c1 >/dev/null; echo ${{PIPESTATUS[0]}}" for t in LONG]
FORMS += [f"set -o pipefail; ps aux | head -1; echo $?"]
FORMS += [f"(sleep .1; {t}; echo $? >&2) | true" for t in SHORT] + [f"trap '' PIPE; (sleep .1; {t}; echo $? >&2) | true" for t in SHORT]
FORMS += [f"{t} {to}; echo $? >&2" for t in SHORT + LONG[:4] for to in (">/dev/full", ">&-", "2>&-", "<&-")]
FORMS += [f"prlimit --nofile={n} {t}; echo $?" for n in (4, 5, 6, 8, 12, 20, 23, 24, 25, 30, 40) for t in ("ps -eo pid,user,comm", "ps -eo pid,args", "ss -ltnp", "lsof -nP -iTCP", "free -t --si -g", "pgrep -f ^/tmp/zoo", "pkill -0 -e -f ^/tmp/zoo", "kill -0 1", "lsof -a -d cwd -c zoo", "mount")]
# A user who sees the folders of others and may not read what is in them, and a /proc that counts from elsewhere.
FORMS += [f"unshare -m sh -c 'mount -t proc -o hidepid={n} proc /proc; setpriv --reuid 1000 --regid 1000 --clear-groups {t}; echo $?'" for n in (0, 1, 2) for t in ("ps -eo user=", "ps -eo args=", "pgrep -c -u root", "pgrep -c .", "pkill -0 -u root 2> /dev/null")]
FORMS += [f"unshare --fork --pid {t}; echo $?" for t in ("lsof -a -p 1 -d cwd", "pgrep -x zoo-wait", "pkill -0 -x zoo-wait")]
FORMS += [f"ps {a}; echo $?" for a in (f"-q {thread}", f"-q {thread} -o pid,args", f"-q {thread},1 -o pid", f"-q 1,{thread} -o pid,stat", f"-p {thread}", f"-p {thread},1 -o pid", f"--quick-pid {thread} -o pid")] + [f"ps -o {c} -p {busy}; echo $?" for c in ("cuu", "cuc", "pid,cuu,cuc", "cuu:20,pid", "pcpu")] + [f"ps -eo pid,cuu --sort cuu | tail -1; echo $?", f"lsof -p {thread}; echo $?", f"lsof -a -d cwd -p 1,{thread}; echo $?"]

def run(form, own, spare=None):
    text = form
    for t in TOOLS: text = re.sub(rf"(^|[ (]){t}(?= |;|$)", rf"\1{folder + '/' + t if own else real[t]}", text)
    keep = {}
    if spare is not None:
        # Nearly every number that is allowed is taken already.
        files = [os.open("/dev/null", os.O_RDONLY) for _ in range(300)]
        keep = {"pass_fds": files, "preexec_fn": lambda: resource.setrlimit(resource.RLIMIT_NOFILE, (max(files) + 1 + spare,) * 2)}
    r = subprocess.run(["bash", "-c", text], capture_output=True, env={"PATH": "/usr/bin:/bin", "BPROC_WHY": "1"}, **keep)
    if spare is not None: [os.close(f) for f in files]
    err = r.stderr.decode(errors="replace"); handed = ": to the original: " in err
    err = re.sub(r"(?m)^\w+: to the original: .*\n", "", err).replace(folder + "/", "").replace(real["ps"][:-2], "")
    # What differs between any two calls: numbers of new processes, and memory in use.
    out = re.sub(rb"(?m)^.*(?:ps|pgrep|bash|sleep|prlimit|edges|head).*\n", b"", r.stdout)
    if re.search(r"\b(free|uptime|ps aux|ps -ef)\b", form): out = re.sub(rb"[\d.:]+", b"N", out)
    return (re.sub(rb" +", b" ", out), err, r.returncode), handed

count = {"same": 0, "handed": 0, "different": 0}
for form, spare in [(f, None) for f in FORMS] + [(f"{t}; echo $?", n) for n in (1, 2, 3, 4, 6, 9, 14) for t in ("ps -eo pid,user,comm", "ps -eo pid,comm", "ss -ltnp", "lsof -nP -iTCP", "pgrep -f ^/tmp/zoo", "pkill -0 -e -f ^/tmp/zoo", "lsof -a -d cwd -c zoo")]:
    for _ in range(3):
        (a, _), (b, handed) = run(form, False, spare), run(form, True, spare)
        if a == b: break
    kind = "different" if a != b else "handed" if handed else "same"
    # With few numbers left the original may fail where bproc doesn't. Then bproc has to be right.
    if kind == "different" and spare is not None and a[2] == 0 and b == run(form, False)[0]: kind = "same"
    count[kind] += 1
    if kind == "different" or (kind == "handed" and "-v" in sys.argv):
        print(f"{kind}: {form}" + (f"   with {spare} numbers left" if spare is not None else ""))
        if kind == "different":
            for x, y in zip(a, b):
                if x != y: print(f"   {x[-160:]!r}\n   {y[-160:]!r}")
for p in crowd: p.kill()
os.kill(busy, 9)
print(", ".join(f"{v} {k}" for k, v in count.items()))
sys.exit(count["different"] > 0)
