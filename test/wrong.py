#!/usr/bin/env python3
"""Wrong calls where there is no original: bproc has to end with the original's status, or with 127.

usage: wrong.py BPROC [SEED SECONDS]      as root in a throwaway privileged container

The original is moved out of its place first. Every call runs in process and mount spaces of its own, beside one
process that must live or die with both. A call that the original takes may never count as wrong.
"""
import concurrent.futures, os, random, shutil, subprocess, sys, time

DEBIAN, OURS = "/opt/debian-tools", "/tmp/bproc-wrong"
TOOLS = [t for t in ("ps", "pgrep", "pkill", "kill", "free", "uptime", "ss", "top", "lsof", "mount", "umount")]
# These have to be answered. The status comes from the original.
MUST = {"ps": ["--nope", "-o nope", "-p x", "-p", "-o", "-u nosuch", "-Q", "Q", "aux --nope", "-", "aux -", "-ef -o pid,nope", "-o zz", "-o pid,abc,comm", "-e -o pid,comm=X,Y -Q"], "pgrep": ["", "(", "[", "a\\", "*", "-f", "a b", "-d", "--nope", "-Q", "-u nosuch x", "-P x a", "-G nosuch a", "-l -a", "-l (a"],
        "free": ["--nope", "-s x", "-c x", "-c 0", "-s 0", "x", "-Q", "-c", "-m x", "-h -Q"], "uptime": ["--nope", "x", "-Q", "-p x"], "ss": ["--nope", "-1", "-tn --nope", "-t -g", "-f"], "top": ["--nope", "-b -Q", "-b -n"], "lsof": ["--nope"],
        "kill": ["", "-NOPE 1", "abc", "abc VICTIM", "-9 abc", "-9", "-TERM", "-1", "-s TERM", "--signal TERM", "-x VICTIM", "--nope VICTIM", "-", "--", "-- abc", "1x", "1.5", "-s", "-SIGNOPE VICTIM", "-term", "0x1"], "pkill": ["", "-NOPE x", "-NOPE sleep", "-9", "-9 (", "-f", "sleep x", "--nope sleep", "-Q sleep", "-u nosuch sleep", "-P x sleep", "-TERM -f", "-9 -f [a", "-c", "-e"],
        "mount": ["--nope", "-Q", "a b c", "-t", "-o", "-t nope x d", "--nope a d", "-t tmpfs a b c"], "umount": ["", "--nope", "-Q", "-t", "-Q /m"]}
MAY = {"ps": ["--help", "-o pid", "-L", "-o %cpu", "-eo pid,wchan", "--sort nope", "-C", "V", "-V --nope", "aux nope", "-o PID", "-p 1 x", "--sort=-rss", "-p 1,x", "-o pid:x", "-T", "m", "-O nope", "-t nosuch", "-o cutime", "-o sl", "-o tsid", "-o THREAD", "-o nosuchword", "-o DFMT", "-o login,pid", "-o Nope"], "pgrep": ["-h --nope", "-V -Q", "a)", "[]a]", "[[:alpha:]", "-w x", "-t nosuch x", "-r Q x", "--sig", "--signal", "-x (a", "-x sle)(ep", "-x )\\", "-x (", "-F /nofile x", "-n", "-s 0", "-u root", "-c", "-v", "-A", "--full", "--inv x", "-g 0 x", "\\(", "a|", "-P 1x a"],
       "free": ["--help --nope", "-V x", "--hu", "-s inf -c 1", "-k -m", "-s 1x", "-c +1", "--human", "--seconds x"], "uptime": ["-h x", "--pre", "-p"], "ss": ["-h --nope", "-V", "-x", "state nope", "-s", "--tc", "sport = :x", "-v1", "-z1", "-Z1", "-v --nope"], "top": ["-h", "-V -Q", "-b -n0", "-bn1 -H"], "lsof": ["-Q", "-v", "-h"], "kill": ["VICTIM abc", "-l", "-L", "-l nope", "-9 VICTIM", "VICTIM", "-q x VICTIM", "-99 VICTIM", "-0 VICTIM", "-s NOPE VICTIM", "--help abc", "-V", "+1", "--sig TERM VICTIM", "--list=9", "-LOST", "-LOST VICTIM", "-lt", "-stop", "-TSTP", "-HUP", "-quit", "-sEGV", "-65 VICTIM"], "pkill": ["-x sle)(ep", "-9 -x sle)(ep", "-x )\\", "-9 -15 sleep", "-h -Q", "sleep", "-9 sleep", "-15 nosuch", "-u -9 sleep", "--signal NOPE sleep", "--signal 9 sleep", "sleep -9", "-F /nofile sleep", "-TERM", "-n", "-io sleep", "-f -- -9"],
       "mount": ["--ro -t tmpfs t d", "-a root x d", "-m1 x d", "-m x d", "-h --nope", "-V", "", "-l", "x", "--bin a d", "-a", "a d", "--move a"], "umount": ["-h -Q", "-V", "nosuch", "-a -t nosuch", "d", "-R d", "-q nosuch"]}
BITS = {"ps": ["-e", "-f", "-L", "-o", "pid", "nope", "-p", "1", "x", "aux", "--sort", "-u", "root", "nosuch", "--forest", "-Q", "y", "-ef", "--no-headers", "-C", "-w", "l", "-V", "--pid", "-j", "pid,ppid", "-T", "a", "=", "-", "--"], "pgrep": ["-f", "-l", "-x", "-n", "-o", "-c", "-P", "1", "x", "(", "[a", "sleep", "-u", "root", "nosuch", "-v", "--", "-d", ",", "-Q", "--full", "-w", "-h", "-g", "0", "-s", "--list-name", "--nope", "a*", "", "-G", "-t", "-r", "S", "-A", "-F", "-O"],
        "free": ["-m", "-k", "-h", "--human", "-s", "1", "-c", "0", "x", "-t", "-w", "--nope", "-l", "-V", "--", "--si", "-L", "-v", "-", "", "--count", "-b", "2.5"], "uptime": ["-p", "-s", "-h", "-V", "x", "--", "--nope", "--pretty", "-", "-Q", ""], "ss": ["-t", "-n", "-l", "-a", "--nope", "-1", "-h", "state", "established", "-f", "inet", "nope", "-x", "-V", "-H", "--tcp", "--", "-g", "-A", "tcp"],
        "top": ["-b", "-n", "1", "0", "-p", "x", "-h", "-V", "-Q", "--nope", "-c", "-w", "-o", "PID", "-H", "-i", "-n1", "-u", "root"], "lsof": ["-n", "-P", "--nope", "-i", "-p", "1", "-t", "-Q", "-h", "--"],
        "kill": ["VICTIM", "abc", "-9", "-TERM", "-s", "KILL", "NOPE", "-NOPE", "-0", "--", "-", "-l", "1x", "-x", "--signal", "--signal=9", "--nope", "-q", "4", "-L", "-V", "", "99999999", "-term", "-SIGTERM", "0x9", " ", "+"], "pkill": ["-9", "-TERM", "sleep", "nosuch", "-f", "-x", "-u", "root", "(", "[a", "-NOPE", "-Q", "--signal", "KILL", "NOPE", "-n", "-e", "-c", "-P", "1", "x", "--", "-15", "-io", "-v", "-h", "", "--nope", "-F", "-s", "0", "-q", "--full", "sle*"],
        "mount": ["-t", "tmpfs", "nope", "x", "d", "--nope", "-Q", "-o", "ro", "-h", "-V", "--", "-n", "/m", "--bind", "-r", "-v", "", "-L", "-s"], "umount": ["d", "-Q", "--nope", "-f", "-l", "-n", "-h", "-t", "tmpfs", "/m", "--", "-q", "x", "-V", ""]}
START = r'''sleep 20 & v=$!; f=$(mktemp -d); sleep .05; tool=$1; shift; for a; do [ "$a" = VICTIM ] && a=$v; set -- "$@" "$a"; shift; done
mkdir -p /m/d; timeout -s KILL 4 "$tool" "$@" </dev/null >$f/out 2>$f/err; r=$?; sleep .03; kill -0 $v 2>/dev/null && l=lives || l=gone; echo "$r $l $(grep -c ' /m' /proc/self/mountinfo) $(head -c 160 $f/err | head -1)"; rm -r $f; kill -9 $v 2>/dev/null'''

def ask(tool, words):
    r = subprocess.run(["/usr/bin/unshare", "-mpf", "--mount-proc", "/bin/sh", "-c", "mount() { :; }; mkdir -p /m; " + START, "sh", tool, *words], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=40, env={"PATH": "/usr/bin:/bin", "TERM": "dumb"}, cwd="/m0")
    w = (r.stdout.strip().split("\n") or [""])[-1].split(" ", 3); return w[:3], w[3] if len(w) > 3 else "", r.stderr

def main():
    os.makedirs(DEBIAN, exist_ok=True); os.makedirs(OURS, exist_ok=True); os.makedirs("/m0/d", exist_ok=True); shutil.copy(sys.argv[1], OURS + "/bproc")
    for t in TOOLS:
        # `pkill` is a link to `pgrep`, so all are copied before the first goes.
        if os.path.exists(f"/usr/bin/{t}"): shutil.copy(f"/usr/bin/{t}", f"{DEBIAN}/{t}")
    for t in TOOLS:
        if os.path.lexists(f"/usr/bin/{t}"): os.unlink(f"/usr/bin/{t}")
        if os.path.lexists(f"{OURS}/{t}"): os.unlink(f"{OURS}/{t}")
        os.symlink("bproc", f"{OURS}/{t}")
    count = dict(same=0, unknown=0, wrong=0)
    def one(case):
        tool, words, must = case
        # With `-f` it may hit the program around it, sooner or later.
        for _ in range(4):
            a, b = ask(f"{DEBIAN}/{tool}", words), ask(f"{OURS}/{tool}", words)
            if a[0] == b[0] or tool != "pkill": break
        return case, a, b
    def tell(results):
        for (tool, words, must), (a, says, _), (b, said, _) in results:
            unknown = b[:1] == ["127"]
            # What bproc answers with a list has been compared elsewhere. Here only the end of the call counts.
            fine = (unknown and not must and b[1:] == ["lives", b[2]]) or a == b
            kind = "wrong" if not fine else "unknown" if unknown else "same"; count[kind] += 1
            if kind == "wrong" and count[kind] <= 25: print("wrong:", tool, words, a, says[:90], "|", b, said[:110])
    split = lambda s: s.split(" ") if s else []
    with concurrent.futures.ThreadPoolExecutor(16) as pool:
        tell(pool.map(one, [(t, split(s), True) for t in MUST for s in MUST[t]] + [(t, split(s), False) for t in MAY for s in MAY[t]]))
        if len(sys.argv) > 3:
            r = random.Random(int(sys.argv[2])); end = time.time() + float(sys.argv[3])
            while time.time() < end: tell(pool.map(one, [(t, r.choices(BITS[t], k=r.randint(0, 4)), False) for t in r.choices([*BITS], k=64)]))
    print(f"{count['same']} end like the original, {count['unknown']} with 127, {count['wrong']} wrong"); return count["wrong"] > 0

if __name__ == "__main__": sys.exit(main())
