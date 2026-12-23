#!/usr/bin/env python3
"""Whom do `pkill` and `kill` really hit?   usage: kills.py BPROC SEED SECONDS, as root in a container

Each round makes the same dozen processes twice, each time in a process space of their own, lets the
original loose on the first dozen and bproc on the second, and compares who died of what.
"""
import json, os, random, shutil, signal, subprocess, sys, time

CROWD = [("node", ["node", "/srv/app/server.js"], 0), ("vite", ["node", "vite", "dev"], 1000), ("server", ["server", "--port", "3000"], 0), ("server2", ["server", "--port", "3001"], 1000),
         ("python3", ["python3", "-m", "http.server"], 0), ("next-server (v1", ["next-server (v15)"], 1000), ("sleep", ["sleep", "100"], 0), ("sleep", ["sleep", "1000"], 1000),
         ("my.app", ["my.app"], 0), ("myxapp", ["myxapp"], 0), ("stubborn", ["stubborn"], 0), ("worker", ["worker", "--node"], 33)]

SAVE = os.environ.get("SAVE", "/tmp/bproc-differences")

def inner(words):
    """Process 1 of its own space: signals from inside can't end it."""
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    pids = []
    for name, argv, uid in CROWD:
        pid = os.fork()
        if pid == 0:
            if name == "stubborn": signal.signal(signal.SIGTERM, signal.SIG_IGN)
            os.setgid(uid); os.setuid(uid)
            # A copy of the waiting program under the right name, so that the kernel calls it that.
            path = f"/tmp/crowd/{name}"
            os.execv(path, argv)
        pids.append(pid)
    for p, (name, argv, _) in zip(pids, CROWD):
        for _ in range(500):
            if open(f"/proc/{p}/cmdline").read().startswith(argv[0]) and "python3 /" not in open(f"/proc/{p}/cmdline").read().replace("\0", " "): break
            time.sleep(.001)
    words = [w if not w.startswith("%") else str(pids[int(w[1:])]) for w in words]
    r = subprocess.run(words[1:], executable=words[0], capture_output=True, stdin=subprocess.DEVNULL)
    # Whoever was hit needs a moment to die.
    time.sleep(.03)
    fate = []
    for p in pids:
        got, status = os.waitpid(p, os.WNOHANG)
        fate.append("alive" if got == 0 else os.WTERMSIG(status) if os.WIFSIGNALED(status) else "ended")
    num = {str(p): f"#{i}" for i, p in enumerate(pids)}
    say = lambda b: " ".join(num.get(w.strip("():,)"), w) for w in b.decode(errors="replace").split())
    print(json.dumps([fate, r.returncode, say(r.stdout), say(r.stderr)]))

def names():
    """The waiting program once for each name."""
    os.makedirs("/tmp/crowd", exist_ok=True)
    for name, _, _ in CROWD:
        if not os.path.exists(f"/tmp/crowd/{name}"): shutil.copy("/tmp/zoo-wait", f"/tmp/crowd/{name}")

def outer(path, words):
    r = subprocess.run(["unshare", "--fork", "--pid", "--mount-proc", "--kill-child", sys.executable, os.path.abspath(__file__), "--inner", path] + words, capture_output=True, text=True)
    return r.stdout or "nothing: " + r.stderr[-300:]

def main():
    ours, seed, seconds = sys.argv[1], int(sys.argv[2]), float(sys.argv[3])
    names(); r = random.Random(seed); folder = f"/tmp/kills-{seed}"; os.makedirs(folder, exist_ok=True)
    for t in ("pkill", "kill"):
        if not os.path.lexists(f"{folder}/{t}"): os.symlink(os.path.abspath(ours), f"{folder}/{t}")
    pieces = ["node", "vite", "server", "server.js", "--port 300[01]", "3000", "^node", "dev$", "http.server", "python3 -m", "sleep", "sleep 100$", "sleep 10+", "my.app", r"my\.app", "zoo", "zoo-wait", "wait|x", "stub", "worker|vite", "a|b|c", "nosuch", "[n]ode", "^server --port 3000$", "app", "next", "v15", "(v15)", "-m", "n.*e", "", "1000", "^.$"]
    count = same = 0; end = time.time() + seconds
    while time.time() < end:
        if r.random() < .75:
            w = ["pkill"]
            if r.random() < .6: w.append(r.choice(["-9", "-KILL", "-TERM", "-15", "-SIGINT", "-HUP", "-USR1", "-0", "-STOP", "--signal=9"]))
            w += r.choice([["-f"], ["-f"], ["-x"], [], ["-xf"], ["-if"], ["-n"], ["-o", "-f"], ["-u", "1000"], ["-U", "0", "-f"], ["-e", "-f"], ["-c", "-f"], ["-P", "1"]])
            if r.random() < .93: w += ["--", r.choice(pieces)]
        else:
            w = ["kill"] + r.choice([[], ["-9"], ["-KILL"], ["-TERM"], ["-s", "INT"], ["-0"], ["-HUP"]]) + r.sample(["%0", "%1", "%3", "%5", "%10", "999999", "%7", "--"], r.randint(1, 4))
        a = outer(f"/usr/bin/{w[0]}", w); b = outer(f"{folder}/{w[0]}", w); count += 1
        if a == b and not a.startswith("nothing"): same += 1
        else:
            print("DIFFERENT:", w, "\n  original", a.strip(), "\n  bproc   ", b.strip())
            os.makedirs(SAVE, exist_ok=True)
            json.dump({"words": w, "original": a, "bproc": b, "seed": seed, "round": count}, open(f"{SAVE}/kills-{seed}-{count}.json", "w"))
    print(f"{same} of {count} hit the same processes")

inner(sys.argv[2:]) if sys.argv[1:2] == ["--inner"] else main()
