#!/usr/bin/env python3
"""Every row, bproc and its rivals in turn.   usage: run.py PLACE ROUNDS [-k TEXT]

PLACE is `small`, `crowd` or `net`, the container it runs in, or `one`, which is `crowd` on a single core. Rivals that are missing are left out.
Prints one JSON object per line.
"""
import json, os, subprocess, sys
place, rounds = sys.argv[1], int(sys.argv[2])
if place == "one": os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
pick = sys.argv[4] if "-k" in sys.argv else ""
B, O, R = "/t/", "/usr/bin/", "/r/"
server = subprocess.run(["pgrep", "-x", "server"], capture_output=True, text=True, check=True).stdout.split()[0]
bb, tb, uu = [R + "busybox"], [R + "toybox"], R + "uu-"
def row(title, ours, **rivals): return title, {"bproc": [B + ours.split()[0]] + ours.split()[1:], "original": [O + ours.split()[0]] + ours.split()[1:], **rivals}
W = lambda s: s.split()
rows = [
    row("ps aux", "ps aux", busybox=bb + W("ps -o user,pid,vsz,rss,tty,stat,args"), toybox=tb + W("ps -A -o USER,PID,%CPU,%MEM,VSZ,RSS,TTY,STAT,STIME,TIME,ARGS"), uutils=[uu + "ps", "aux"], procs=[R + "procs", "--pager", "disable", "--color", "disable"]),
    row("ps -ef", "ps -ef", busybox=bb + W("ps -o user,pid,ppid,tty,args"), toybox=tb + W("ps -ef"), uutils=[uu + "ps", "-ef"]),
    row("ps -eo pid,args", "ps -eo pid,args", busybox=bb + W("ps -o pid,args"), toybox=tb + W("ps -A -o PID,ARGS"), uutils=[uu + "ps", "-eo", "pid,args"]),
    row("ps -p", f"ps -p {server} -o pid,comm", toybox=tb + W(f"ps -p {server} -o PID,COMM"), uutils=[uu + "ps", "-p", server, "-o", "pid,comm"]),
    row("pgrep -f", "pgrep -f id.99.--config", toybox=tb + W("pgrep -f id.99.--config"), uutils=[uu + "pgrep", "-f", "id.99.--config"]),
    row("pgrep -x", "pgrep -x server", toybox=tb + W("pgrep -x server"), uutils=[uu + "pgrep", "-x", "server"]),
    row("ss -ltnp", "ss -ltnp", toybox=tb + W("netstat -ltnp"), somo=[R + "somo", "-l", "-t"]),
    row("ss -tan", "ss -tan", busybox=bb + W("netstat -tan"), toybox=tb + W("netstat -tan")),
    row("lsof one port", "lsof -nP -iTCP:3000 -sTCP:LISTEN", fuser=[O + "fuser", "3000/tcp"], lsfd=[O + "lsfd", "-Q", "(TCP.LADDR == '127.0.0.1:3000')"], ss=[O + "ss", "-ltnp", "sport", "=", ":3000"]),
    row("lsof -nP -i", "lsof -nP -i", lsfd=[O + "lsfd", "-i"]),
    row("free -m", "free -m", busybox=bb + W("free -m"), toybox=tb + W("free -m"), uutils=[uu + "free", "-m"]),
    row("uptime", "uptime", busybox=bb + W("uptime"), toybox=tb + W("uptime")),
    row("mount", "mount", busybox=bb + W("mount"), toybox=tb + W("mount")),
    row("kill -0", f"kill -0 {server}", busybox=bb + W(f"kill -0 {server}"), toybox=tb + W(f"kill -0 {server}")),
]
results = []
for title, runs in rows:
    if pick not in title: continue
    if place != "small" and title in ("free -m", "uptime", "mount", "kill -0"): continue
    if place == "net" and title.startswith(("ps", "pgrep")): continue
    if place in ("crowd", "one") and title in ("ss -tan", "lsof -nP -i"): continue
    runs = {k: v for k, v in runs.items() if os.path.exists(v[0])}
    if "bproc" not in runs:
        sys.exit(f"{title}: missing bproc executable")
    text = "".join(k + "\t" + "\t".join(v) + "\n" for k, v in runs.items())
    timer = subprocess.run([R + "turns", str(rounds)], input=text, stdout=subprocess.PIPE, text=True, check=True)
    # The small fixture has no worker numbered 99.
    expected = 1 if place == "small" and title == "pgrep -f" else 0
    pending = set(runs)
    for line in timer.stdout.splitlines():
        who, mid, worst, mem, code = line.split("\t")
        mid, worst, mem, code = map(int, (mid, worst, mem, code))
        if who not in pending or not 0 < mid <= worst or mem < 0:
            sys.exit(f"{title}: invalid timer result for {who}")
        pending.remove(who)
        if code != expected:
            sys.exit(f"{title}: {who} exited {code}, expected {expected}")
        results.append({"place": place, "row": title, "who": who, "us": mid, "worst": worst, "kib": mem, "exit": code})
    if pending:
        sys.exit(f"{title}: missing timer results for {sorted(pending)}")

# A later failed timer must not leave a partial measurement on stdout.
for result in results:
    print(json.dumps(result))
