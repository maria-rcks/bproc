#!/usr/bin/env python3
"""Every row, bproc and its rivals in turn.   usage: run.py PLACE ROUNDS [--lookups] [-k TEXT] [--compare NAME DIR]...

PLACE is `small`, `crowd` or `net`, the container it runs in, or `one`, which is `crowd` on a single core. Rivals that are missing are left out.
--lookups selects the read-only process lookup rows. BPROC_BASELINE can name a directory
of links to a previous build. --compare adds another directory of lookup tools.
Prints one JSON object per line, diagnostics to stderr.
"""
import json, os, subprocess, sys
place, rounds = sys.argv[1], int(sys.argv[2])
if place == "one": os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
pick = sys.argv[sys.argv.index("-k") + 1] if "-k" in sys.argv else ""
B, O, R = os.environ.get("BPROC_BIN", "/t").rstrip("/") + "/", os.environ.get("BPROC_ORIGINAL", "/usr/bin").rstrip("/") + "/", "/r/"
server = subprocess.run(["pgrep", "-x", "server"], capture_output=True, text=True).stdout.split()[0]
# The server's parent owns the stable worker subtree. The timing program and observers
# are outside it, so every invocation sees the same names, edges and process numbers.
with open(f"/proc/{server}/stat") as stat:
    parent = stat.read().rsplit(")", 1)[1].split()[1]
bb, tb, uu = [R + "busybox"], [R + "toybox"], R + "uu-"
def row(title, ours, **rivals): return title, {"bproc": [B + ours.split()[0]] + ours.split()[1:], "original": [O + ours.split()[0]] + ours.split()[1:], **rivals}
W = lambda s: s.split()
lookups = [
    row("pidof worker", "pidof worker", busybox=bb + W("pidof worker"), toybox=tb + W("pidof worker"), uutils=[uu + "pidof", "worker"]),
    row("pidof path", "pidof /tmp/zoo-wait", busybox=bb + W("pidof /tmp/zoo-wait"), toybox=tb + W("pidof /tmp/zoo-wait"), uutils=[uu + "pidof", "/tmp/zoo-wait"]),
    row("pidof two names", "pidof worker python3", busybox=bb + W("pidof worker python3"), toybox=tb + W("pidof worker python3"), uutils=[uu + "pidof", "worker", "python3"]),
    row("pidof -s", "pidof -s worker", busybox=bb + W("pidof -s worker"), toybox=tb + W("pidof -s worker"), uutils=[uu + "pidof", "-s", "worker"]),
    row("pstree", f"pstree {parent}", busybox=bb + ["pstree", parent]),
    row("pstree -p", f"pstree -p {parent}", busybox=bb + ["pstree", "-p", parent]),
    row("pwdx", f"pwdx {server}", busybox=bb + ["pwdx", server], toybox=tb + ["pwdx", server], uutils=[uu + "pwdx", server]),
    row("pgrep -x", "pgrep -x server", busybox=bb + W("pgrep -x server"), toybox=tb + W("pgrep -x server"), uutils=[uu + "pgrep", "-x", "server"]),
]
rows = [
    row("ps aux", "ps aux", busybox=bb + W("ps -o user,pid,vsz,rss,tty,stat,args"), toybox=tb + W("ps -A -o USER,PID,%CPU,%MEM,VSZ,RSS,TTY,STAT,STIME,TIME,ARGS"), uutils=[uu + "ps", "aux"], procs=[R + "procs", "--pager", "disable", "--color", "disable"]),
    row("ps -ef", "ps -ef", busybox=bb + W("ps -o user,pid,ppid,tty,args"), toybox=tb + W("ps -ef"), uutils=[uu + "ps", "-ef"]),
    row("ps -eo pid,args", "ps -eo pid,args", busybox=bb + W("ps -o pid,args"), toybox=tb + W("ps -A -o PID,ARGS"), uutils=[uu + "ps", "-eo", "pid,args"]),
    row("ps -p", f"ps -p {server} -o pid,comm", toybox=tb + W(f"ps -p {server} -o PID,COMM"), uutils=[uu + "ps", "-p", server, "-o", "pid,comm"]),
    row("pgrep -f", "pgrep -f id.99.--config", toybox=tb + W("pgrep -f id.99.--config"), uutils=[uu + "pgrep", "-f", "id.99.--config"]),
    row("ss -ltnp", "ss -ltnp", toybox=tb + W("netstat -ltnp"), somo=[R + "somo", "-l", "-t"]),
    row("ss -tan", "ss -tan", busybox=bb + W("netstat -tan"), toybox=tb + W("netstat -tan")),
    row("lsof one port", "lsof -nP -iTCP:3000 -sTCP:LISTEN", fuser=[O + "fuser", "3000/tcp"], lsfd=[O + "lsfd", "-Q", "(TCP.LADDR == '127.0.0.1:3000')"], ss=[O + "ss", "-ltnp", "sport", "=", ":3000"]),
    row("lsof -nP -i", "lsof -nP -i", lsfd=[O + "lsfd", "-i"]),
    row("free -m", "free -m", busybox=bb + W("free -m"), toybox=tb + W("free -m"), uutils=[uu + "free", "-m"]),
    row("uptime", "uptime", busybox=bb + W("uptime"), toybox=tb + W("uptime")),
    row("mount", "mount", busybox=bb + W("mount"), toybox=tb + W("mount")),
    row("kill -0", f"kill -0 {server}", busybox=bb + W(f"kill -0 {server}"), toybox=tb + W(f"kill -0 {server}")),
]
for title, runs in lookups + ([] if "--lookups" in sys.argv else rows):
    if pick not in title: continue
    if place != "small" and title in ("free -m", "uptime", "mount", "kill -0"): continue
    if place == "net" and title.startswith(("ps", "pgrep", "pidof", "pwdx")): continue
    if place in ("crowd", "one") and title in ("ss -tan", "lsof -nP -i"): continue
    lookup = (title, runs) in lookups
    if lookup:
        cmd = runs["bproc"]
        tool = os.path.basename(cmd[0])
        if "BPROC_BASELINE" in os.environ:
            runs["before"] = [os.path.join(os.environ["BPROC_BASELINE"], tool), *cmd[1:]]
        for i, arg in enumerate(sys.argv):
            if arg != "--compare": continue
            name, directory = sys.argv[i+1:i+3]
            if name in runs: sys.exit(f"duplicate contender: {name}")
            runs[name] = [os.path.join(directory, tool), *cmd[1:]]
    runs = {k: v for k, v in runs.items() if os.path.exists(v[0])}
    if "bproc" not in runs: sys.exit(f"{title}: missing bproc link")
    if lookup:
        # Different applets can use comm instead of argv[0], pick a different single
        # match, or omit threads. Never count an unsupported or shorter answer as a win.
        ref = subprocess.run(runs["original"], capture_output=True, check=True)
        if not ref.stdout or ref.stderr: sys.exit(f"{title}: no clean reference answer")
        if title == "pidof two names" and server.encode() not in ref.stdout.split():
            sys.exit("second name must match the server")
        for who, cmd in list(runs.items()):
            if who == "original": continue
            got = subprocess.run(cmd, capture_output=True, env=dict(os.environ, BPROC_WHY="1" if who == "bproc" else ""))
            equal = got.stdout == ref.stdout
            if who not in ("bproc", "before") and title.startswith("pidof"):
                equal = sorted(got.stdout.split()) == sorted(ref.stdout.split())
            if got.returncode or got.stderr or not equal:
                reason = f"{title}: {who} differs (exit {got.returncode}, stderr {got.stderr[:100]!r})"
                if who in ("bproc", "before"): sys.exit(reason)
                print(reason, file=sys.stderr)
                del runs[who]
    text = "".join(k + "\t" + "\t".join(v) + "\n" for k, v in runs.items())
    out = subprocess.run([R + "turns", str(rounds)], input=text, capture_output=True, text=True, check=True).stdout
    # Only the small crowd (workers 0..89) has no worker 99 for pgrep -f.
    expected = 1 if (place, title) == ("small", "pgrep -f") else 0
    results = []
    for name, line in zip(runs, out.splitlines(), strict=True):
        who, mid, worst, mem, code = line.split("\t")
        if who != name: sys.exit(f"{title}: expected timing for {name}, got {who}")
        if int(code) != expected:
            status = "mixed exits" if code == "-2" else f"exit {code}"
            reason = f"{title}: {who} failed during timing ({status}, expected {expected})"
            if lookup or who == "bproc": sys.exit(reason)
            print(reason, file=sys.stderr)
            continue
        results.append({"bytes": os.stat(runs[who][0]).st_size, "place": place, "row": title, "who": who, "us": float(mid), "worst": float(worst), "kib": int(mem), "exit": int(code)})
    for result in results: print(json.dumps(result), flush=True)
