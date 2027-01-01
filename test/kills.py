#!/usr/bin/env python3
"""Whom do `pkill`, `kill` and `killall` really hit?   usage: kills.py BPROC SEED SECONDS [FORMS], as root in a container

Each round makes the same dozen processes twice, each time in a process space of their own, lets the
original loose on the first dozen and bproc on the second, and compares who died of what. The calls come from
FORMS first (`%N` is the number of the Nth process, and `<TEXT` in front is what it reads), then from chance.

bproc's `killall` never takes 15 equal letters for a long name, as the original does without `-e`. So the original gets `-e` here.
"""
import json, os, random, re, shlex, shutil, signal, subprocess, sys, time

CROWD = [("node", ["node", "/srv/app/server.js"], 0), ("vite", ["node", "vite", "dev"], 1000), ("server", ["server", "--port", "3000"], 0), ("server2", ["server", "--port", "3001"], 1000),
         ("python3", ["python3", "-m", "http.server"], 0), ("next-server (v1", ["next-server (v15)"], 1000), ("sleep", ["sleep", "100"], 0), ("sleep", ["sleep", "1000"], 1000),
         ("my.app", ["my.app"], 0), ("myxapp", ["myxapp"], 0), ("stubborn", ["stubborn"], 0), ("worker", ["worker", "--node", "-TERM", "-9", "-15", "-HUP", "-io", "-term", "-x"], 33),
         ("app", ["app h\u2028llo \u0378"], 0), ("app", ["app h\u00e9llo"], 1000), ("app", ["app hello"], 0), ("app", ["app x\u3000y"], 0), ("app", ["app xzy"], 0), ("app", ["app \u212a\u017f"], 0),
         ("app", ["app", "y" * 70000, "z" * 70000, "NEEDLE"], 0), ("app", ["app", "y" * 70000, "z" * 50000, "NEEDLE"], 0),
         # Names past the 15 letters that the kernel keeps: two alike up to there, one that goes by another name, one without any, and one of just 15.
         ("long-name-for-killall", ["long-name-for-killall", "a"], 0), ("long-name-for-kilXXXX", ["/srv/long-name-for-kilXXXX"], 1000), ("long-name-for-kill", ["renamed-to-something"], 0), ("long-name-for-empty", [""], 0), ("long-name-for-k", ["long-name-for-k"], 0), ("Sleep", ["Sleep"], 0)]

SAVE = os.environ.get("SAVE", "/tmp/bproc-differences")

def inner(words):
    """Process 1 of its own space: signals from inside can't end it."""
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    pids = []
    for name, argv, uid in CROWD:
        pid = os.fork()
        if pid == 0:
            if name in ("vite", "server2"): os.setpgid(0, 0)
            if name == "stubborn": signal.signal(signal.SIGTERM, signal.SIG_IGN)
            os.setgid(uid); os.setuid(uid)
            # A copy of the waiting program under the right name, so that the kernel calls it that.
            path = f"/tmp/crowd/{name}"
            os.execv(path, argv)
        pids.append(pid)
    for p, (name, argv, _) in zip(pids, CROWD):
        for _ in range(500):
            said = open(f"/proc/{p}/cmdline", "rb").read()
            asleep = open(f"/proc/{p}/stat", "rb").read().rsplit(b")", 1)[1][:2] == b" S"
            if asleep and said.startswith(argv[0].encode()) and b"python3 /" not in said.replace(b"\0", b" "): break
            time.sleep(.001)
    words = [w if not w.startswith("%") else str(pids[int(w[1:])]) for w in words]
    typed = [words.pop(1)[1:].encode().decode("unicode_escape").encode()] if words[1].startswith("<") else [b""]
    r = subprocess.run(words[1:], executable=words[0], capture_output=True, input=typed[0], timeout=20, env={**os.environ, "BPROC_WHY": "1"})
    err = re.sub(rb"(?m)^\w+: to the original: .*\n", b"", r.stderr)
    # Whoever was hit needs a moment to die.
    time.sleep(.03)
    fate = []
    for p in pids:
        got, status = os.waitpid(p, os.WNOHANG)
        fate.append("alive" if got == 0 else os.WTERMSIG(status) if os.WIFSIGNALED(status) else "ended")
    num = {str(p): f"#{i}" for i, p in enumerate(pids)}
    if os.path.basename(words[0]) == "killall":
        # Its help has words of its own, and the original's `-e` names everybody whose name was cut off, whoever was asked for.
        err = re.sub(rb"(?s)Usage: .*", b"Usage\n", err); err = re.sub(rb"(?m)^killall: skipp(?:ing partial match|ed) .*\n", b"", err)
    say = lambda b: " ".join(num.get(w.strip("():,)"), w) for w in re.sub(r"\((\d+)\)", r" \1 ", b.decode(errors="replace")).split())
    print(json.dumps([fate, r.returncode, say(r.stdout), say(err)] + (["handed"] if b": to the original: " in r.stderr else [])))

def names():
    """The waiting program once for each name."""
    os.makedirs("/tmp/crowd", exist_ok=True)
    # Lines that are no users, and one with an odd but good name.
    text = open("/etc/passwd").read()
    if "+plus" not in text: open("/etc/passwd", "a").write("+plus:x:33:33::/:/bin/sh\n-minus:x:33:33::/:/bin/sh\n#hash:x:33:33::/:/bin/sh\n9:x:33:33::/:/bin/sh\nTERM:x:33:33::/:/bin/sh\n")
    for name, _, _ in CROWD:
        if not os.path.exists(f"/tmp/crowd/{name}"): shutil.copy("/tmp/zoo-wait", f"/tmp/crowd/{name}")

def outer(path, words):
    r = subprocess.run(["unshare", "--fork", "--pid", "--mount-proc", "--kill-child", sys.executable, os.path.abspath(__file__), "--inner", path] + words, capture_output=True, text=True)
    return r.stdout or "nothing: " + r.stderr[-300:]

def main():
    ours, seed, seconds = sys.argv[1], int(sys.argv[2]), float(sys.argv[3])
    names(); r = random.Random(seed); folder = f"/tmp/kills-{seed}"; os.makedirs(folder, exist_ok=True)
    for t in ("pkill", "kill", "killall"):
        if not os.path.lexists(f"{folder}/{t}"): os.symlink(os.path.abspath(ours), f"{folder}/{t}")
    pieces = ["node", "vite", "server", "server.js", "--port 300[01]", "3000", "^node", "dev$", "http.server", "python3 -m", "sleep", "sleep 100$", "sleep 10+", "my.app", r"my\.app", "zoo", "zoo-wait", "wait|x", "stub", "worker|vite", "a|b|c", "nosuch", "[n]ode", "^server --port 3000$", "app", "next", "v15", "(v15)", "-m", "n.*e", "", "1000", "^.$", "^app h.llo", r"^app h\?", r"^app h\?\?\?llo", "h\u00e9llo", "^app .{5}$", "\u2028", "\u0378", "NEEDLE$", "z NEEDLE", "^app y", "z$", "^app x[^[:space:]]y$", "^app x[[:space:]]y$", "^app [[:upper:]]", "[[:alpha:]]{5}$", "app ks", "[^[:alnum:] ]", "[[:punct:]]"]
    languages = [{}, {"LC_ALL": "C.UTF-8"}, {"LANG": "C.UTF-8", "LC_TIME": "xx_XX.UTF-8"}, {"LC_ALL": "en_US.UTF-8"}, {"LANG": "C.UTF-8", "LC_CTYPE": "C"}]
    signals = ["-9", "-KILL", "-TERM", "-15", "-SIGINT", "-HUP", "-USR1", "-0", "-STOP", "--signal=9", "--signal=HUP", "-term", "-kill", "-sigint", "-io", "-SIGIO", "-RTMIN", "-RTMIN+2", "-64", "-009", "-+9", "- 9", "-urg", "-usr1", "-CLD", "-99"]
    count = same = handed = 0; end = time.time() + seconds
    # Every pair and triple of the letters that are options of their own: is one of them a signal?
    letters = [f"-{a}{b}{c}" for a in "fxinoce" for b in "fxinoce" for c in ["", *"fxinoce"]]
    forms = [shlex.split(l) for l in open(sys.argv[4]) if l.strip()] if len(sys.argv) > 4 else []
    if forms: forms = [f for i, f in enumerate(forms + [["pkill", l, "worker"] for l in letters]) if i % 6 == seed % 6]
    while forms or time.time() < end:
        if forms: w = forms.pop()
        elif r.random() < .5:
            # Signals anywhere, several of them, in every spelling.
            w = r.choice([["-f"], ["-x"], [], ["-u", "33"], ["-P", "1", "-f"], ["-e"], ["-fi"], ["-c", "-f"], ["-r", "S"]]) + r.choice([["--"], []]) + r.choice([[r.choice(pieces + ["-x", "-m http", "-TERM", "-node", "--node"])], []])
            for _ in range(r.choice([1, 1, 1, 2, 2, 3])): w.insert(r.randint(0, len(w)), r.choice(signals))
            if r.random() < .15: w[r.randint(0, len(w)):0] = ["--signal", r.choice(["KILL", "9", "HUP", "-9", "term", "bogus"])]
            w = ["pkill"] + w
        elif r.random() < .3:
            # Names of the crowd, whole, cut short and with another end, a path, or a pattern.
            w = ["killall"] + r.choice([[], ["-v"], ["-q"], ["-I", "-v"], ["-u", "root"], ["-g", "-v"], ["-y", "1h"], ["-o", "1h"], ["-r", "-v"]]) + r.choice([[], ["-9"], ["-HUP"], ["-s", "INT"], ["-SIGKILL"], ["-0"]])
            for _ in range(r.choice([1, 1, 2])):
                n = r.choice(CROWD); n = r.choice([n[0], n[0], os.path.basename(n[1][0]), n[0][:15], n[0] + "x", n[0][:-1] + "Q", n[0].upper(), "/tmp/crowd/" + n[0]])
                w.append(re.escape(n).replace("\\-", "-").replace("\\ ", " ") if "-r" in w else n)
            if "" in w: continue
        elif r.random() < .75:
            w = ["pkill"]
            if r.random() < .6: w.append(r.choice(["-9", "-KILL", "-TERM", "-15", "-SIGINT", "-HUP", "-USR1", "-0", "-STOP", "--signal=9"]))
            w += r.choice([["-f"], ["-f"], ["-x"], [], ["-xf"], ["-if"], ["-n"], ["-o", "-f"], ["-u", "1000"], ["-U", "0", "-f"], ["-e", "-f"], ["-c", "-f"], ["-P", "1"]])
            if r.random() < .93: w += ["--", r.choice(pieces)]
        else:
            w = ["kill"] + r.choice([[], ["-9"], ["-KILL"], ["-TERM"], ["-s", "INT"], ["-0"], ["-HUP"]]) + r.sample(["%0", "%1", "%3", "%5", "%10", "999999", "%7", "--"], r.randint(1, 4))
        for k in ("LC_ALL", "LANG", "LC_TIME", "LC_CTYPE"): os.environ.pop(k, None)
        speak = r.choice(languages); os.environ.update(speak)
        t = w[w[0].startswith("<")]; real = w[:w.index(t) + 1] + ["-e"] * (t == "killall") + w[w.index(t) + 1:]
        a = outer(f"/usr/bin/{t}", real); b = outer(f"{folder}/{t}", w); count += 1
        if not b.startswith("nothing") and len(json.loads(b)) > 4: handed += 1; b = json.dumps(json.loads(b)[:4]) + "\n"
        if t == "killall" and a != b and "nothing" not in (a[:7], b[:7]):
            # Who goes by another name than his file is skipped by `-e`, though the file's name is known: bproc may hit whom the original hits without it.
            hit = lambda x: {i for i, f in enumerate(json.loads(x)[0]) if f != "alive"}; free = outer(f"/usr/bin/{t}", w)
            if hit(a) < hit(b) <= hit(free): b = a
        if a == b and not a.startswith("nothing"): same += 1
        else:
            print("DIFFERENT:", speak, w, "\n  original", a.strip(), "\n  bproc   ", b.strip())
            os.makedirs(SAVE, exist_ok=True)
            json.dump({"words": w, "language": speak, "original": a, "bproc": b, "seed": seed, "round": count}, open(f"{SAVE}/kills-{seed}-{count}.json", "w"))
    print(f"{same} of {count} hit the same processes, {handed} of them by the original")

inner(sys.argv[2:]) if sys.argv[1:2] == ["--inner"] else main()
