#!/usr/bin/env python3
"""Runs each form through the original and through bproc, and compares output, errors and exit code.

usage: same.py BPROC --controls   on Linux without root, with the system tools installed
usage: same.py BPROC FORMS [-v] [-k TEXT] [-s N/M] [-u USER]
                    as root in the throwaway container that runs zoo.py

FORMS has one call per line, as in a shell. `VAR=value` in front sets the environment, `@FILE=TEXT`
puts a made-up file over /proc/FILE, and `@meminfo=#7` makes one up from the number 7. Both programs
get the same process number, so they look the same in the lists. Their own line is left out, because
its memory and state are really different. Whenever a pair disagrees, the folder $SAVE
(/tmp/bproc-differences) keeps the call, both outputs of every round and what `/proc` said right after. When the two disagree the pair runs again, because time
passes between two calls. A call that goes to the original counts as handed over, not as the same.
"""
import ctypes, io, json, os, random, re, shlex, sys, tarfile, tempfile, time

def main():
    if sys.argv[2:] == ["--controls"]:
        return controls(os.path.abspath(sys.argv[1]))
    args = [a for a in sys.argv[1:] if a not in ("-v",)]
    verbose = "-v" in sys.argv
    pick = ""
    if "-k" in args:
        i = args.index("-k"); pick = args[i + 1]; del args[i:i + 2]
    global USER
    if "-u" in args:
        import pwd
        i = args.index("-u"); USER = pwd.getpwnam(args[i + 1]); del args[i:i + 2]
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
        # The zoo has the numbers from 100 on. Whatever else looks like one of them may move as well: both get the same call.
        if BASE: line = re.sub(r"(?<![\w.])1\d\d(?![\w.])", lambda m: str(int(m[0]) + BASE), line)
        words = shlex.split(line)
        env = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME")}
        made = {}
        while words[0].startswith("@"):
            k, v = words.pop(0)[1:].split("=", 1); made["/proc/" + k] = memory(int(v[1:])) if v[0] == "#" else v.replace("|", "\n") + "\n"
        while "=" in words[0] and words[0].split("=")[0].isidentifier():
            k, v = words.pop(0).split("=", 1); env[k] = v
        link = os.path.join(folder, words[0])
        if not os.path.lexists(link): os.symlink(os.path.abspath(ours), link)
        real = next(d + words[0] for d in ("/usr/bin/", "/usr/sbin/", "/bin/", "/sbin/") if os.path.exists(d + words[0]))
        verdict, detail = compare(real, link, words, env, made)
        counts[verdict] += 1
        if verdict == "different" or (verbose and verdict == "handed"):
            print(f"{verdict}: {line}{detail}")
    print(", ".join(f"{v} {k}" for k, v in counts.items()))
    return 1 if counts["different"] else 0

# $BASE raises all process numbers, those of the zoo and those in the forms, to look like a system that has run long.
BASE = int(os.environ.get("BASE", 0))
PID = 30000 + BASE
USER = None

def memory(seed):
    """A made-up /proc/meminfo of any size, from a phone to a large server."""
    r = random.Random(seed)
    total = int(2 ** r.uniform(10, 32)); part = lambda of, top=1.0: int(of * r.random() * top)
    free = part(total); avail = min(total, free + part(total - free)); rest = total - free
    swap = r.choice([0, 0, part(total), int(2 ** r.uniform(3, 30))]); limit = swap + total // 2
    lines = [("MemTotal", total), ("MemFree", free), ("MemAvailable", avail), ("Buffers", part(rest, .1)), ("Cached", part(rest, .7)),
             ("SwapCached", 0), ("SwapTotal", swap), ("SwapFree", part(swap)), ("Shmem", part(rest, .1)), ("SReclaimable", part(rest, .1)),
             ("CommitLimit", limit), ("Committed_AS", part(limit))]
    return "".join("%-16s%8d kB\n" % (k + ":", v) for k, v in lines)

libc = ctypes.CDLL(None, use_errno=True)

def cover(made):
    """Puts the made-up files over the real ones, for this process alone."""
    if libc.unshare(0x20000) or libc.mount(b"none", b"/", None, 0x44000, None): os._exit(97)
    for path, text in made.items():
        name = tempfile.mktemp(); open(name, "w").write(text)
        if libc.mount(name.encode(), path.encode(), None, 0x1000, None): os._exit(97)
        os.unlink(name)

def run(path, words, env, made={}):
    """Returns output, errors and status of `path`, running as process PID."""
    out, err = tempfile.TemporaryFile(), tempfile.TemporaryFile()
    for _ in range(20):
        with open("/proc/sys/kernel/ns_last_pid", "w") as f: f.write(str(PID - 1))
        pid = os.fork()
        if pid == 0:
            try:
                if os.getpid() != PID: os._exit(99)
                if made: cover(made)
                if USER: os.initgroups(USER.pw_name, USER.pw_gid); os.setgid(USER.pw_gid); os.setuid(USER.pw_uid)
                null = os.open("/dev/null", os.O_RDONLY)
                os.dup2(null, 0); os.dup2(out.fileno(), 1); os.dup2(err.fileno(), 2)
                os.execve(path, words, env)
            finally: os._exit(98)
        _, status = os.waitpid(pid, 0)
        code = os.waitstatus_to_exitcode(status)
        if code != 99: break
    # Never a verdict without a run: two of these tests at once on one system would end here.
    else: sys.exit("process %d is never free; is another test running here?" % PID)
    if code in (97, 98): sys.exit("could not start " + path)
    out.seek(0); err.seek(0)
    return out.read(), err.read(), code

def still(text):
    """The output without the lines of this test and of what started it, whose share of
    the processor changes from call to call. The kernel's workers take the name of what they
    did last, so only their number counts."""
    text = re.sub(rb"(kworker/[^ -]*)[+-][^\]\n]*", rb"\1", text)
    mine = [str(p).encode() for p in (PID, os.getpid(), os.getppid()) if p > 1]
    return [l for l in text.split(b"\n") if not any(m in l.split()[:8] for m in mine)]

SAVE = os.environ.get("SAVE", "/tmp/bproc-differences")

def proc_now():
    """What /proc says about every process and the machine, as {file: content}."""
    out = {}
    paths = ["stat", "uptime", "meminfo", "loadavg", "net/tcp", "net/tcp6", "net/udp", "net/udp6"]
    paths += [f"{p}/{f}" for p in os.listdir("/proc") if p.isdigit() for f in ("stat", "status", "cmdline", "wchan", "cgroup")]
    for p in paths:
        try: out[p] = open("/proc/" + p, "rb").read()
        except OSError as e: out[p] = str(e).encode()
    return out

def save(verdict, words, env, made, rounds, proc):
    """Keeps a disagreement, also one that a later round didn't have."""
    place = os.path.join(SAVE, f"{verdict}-{time.time():.3f}-{os.getpid()}"); os.makedirs(place)
    json.dump({"words": words, "env": env, "made": made}, open(place + "/call.json", "w"), indent=1)
    for i, (when, who, got) in enumerate(rounds):
        name = f"{place}/{i:02}-{who}-exit{got[2]}"
        open(name + ".out", "wb").write(got[0]); open(name + ".err", "wb").write(got[1]); os.utime(name + ".out", (when, when))
    with tarfile.open(place + "/proc.tar.gz", "w:gz") as t:
        for p, d in proc.items():
            i = tarfile.TarInfo(p); i.size = len(d); t.addfile(i, io.BytesIO(d))
    return place

def compare(real, link, words, env, made):
    rounds, proc = [], None
    def go(who, *args):
        got = run(*args); rounds.append((time.time(), who, got)); return got
    for _ in range(4):
        a = go("original", real, words, env, made)
        b = go("bproc", link, words, {**env, "BPROC_WHY": "1"}, made)
        if b": to the original: " in b[1]: return "handed", "   (" + b[1].split(b"original: ")[1].split(b"\n")[0].decode() + ")"
        c = go("original", real, words, env, made)
        for x in (a, c):
            if (still(x[0]), x[1], x[2]) == (still(b[0]), b[1], b[2]):
                if proc: save("passed-later", words, env, made, rounds, proc)
                return "same", ""
        proc = proc or proc_now()
    place = save("different", words, env, made, rounds, proc)
    x, y = still(c[0]), still(b[0])
    text = f"\n   exit {c[2]} and {b[2]}" if c[2] != b[2] else ""
    if c[1] != b[1]: text += f"\n   errors {c[1][:200]!r}\n      and {b[1][:200]!r}"
    if len(x) != len(y): text += f"\n   {len(x)} and {len(y)} lines"
    text += f"\n   kept in {place}"
    n = 0
    for p, q in zip(x, y):
        if p != q:
            text += f"\n   - {p[:170]!r}\n   + {q[:170]!r}"; n += 1
            if n == 3: break
    return "different", text

MOUNT_TABLE = r"""20 1 8:1 / / rw,relatime shared:1 - ext4 /dev/no1 rw,errors=remount-ro
21 20 0:20 / /proc rw,nosuid,nodev,noexec shared:2 - proc proc rw
22 20 0:21 / /sys rw,nosuid shared:3 - sysfs sysfs rw
23 22 0:22 / /sys/fs/cgroup ro - cgroup2 cgroup2 rw,nsdelegate
24 20 8:2 / /home rw,noatime master:5 - xfs /dev/no2 rw,attr2
25 24 8:2 /maria /home/maria/my\040files rw unbindable - xfs /dev/no2 rw
26 20 0:30 / /tmp rw - tmpfs tmpfs rw,size=1024k
27 26 0:31 / /tmp rw,noexec shared:7 master:3 - tmpfs tmpfs2 rw
19 20 0:40 /sub /data rw - btrfs /dev/no3 rw,subvolid=5,subvol=/sub
29 19 0:51 / /data/fuse rw - fuse.sshfs host:/y rw,user_id=0
"""
MOUNT_LIST = r"""# comment
UUID=1234-abcd /  ext4 defaults,errors=remount-ro 0 1
/dev/no2	/home	xfs	noatime 0 2
LABEL=swap none swap sw 0 0
tmpfs /tmp tmpfs nosuid,size=5m
/dev/no3 /data/my\040dir btrfs subvol=/a,user 1 0
"""
MOUNT_FORMS = """-l|-J|-P|-r|-i -t xfs|-U|-R /home|-D -t xfs,ext4|--real|--pseudo|--shadowed|--id 24|--id x|-o +ID,PARENT|-o BAD|-o TARGET,,ID|-o FREQ,PASSNO,TARGET|-J -o TARGET,ID,FREQ,SOURCES
-o PROPAGATION,OPT-FIELDS,FSROOT,MAJ:MIN,TARGET|-y -P -o MAJ:MIN,USE%,FS-OPTIONS -t xfs|--vfs-all -o VFS-OPTIONS|-o ACTION,ID|-o ID,ACTION|-o LABEL,UUID,TARGET|-H|-H -J|/home/|/dev/no2|8:2|UUID=1234-abcd|-M /home -T /home|-S tmpfs /home
-l --raw|-J -P|--real --pseudo|--tree -r|-Q 'FSTYPE == "xfs"'|-Q 'ID > 22 and not (FSTYPE =~ "^tmp")'|-Q 'ID==24 or ID==25 and FSTYPE=="ext4"' -l|-l -Q 'LABEL == ""'|-l -Q 'LABEL != "x"'|-Q 'PASSNO > 0'|-Q 'FSTYPE == 5'|-Q 'ID =='
-Q '(ID == 5 5'|-Q 'BAD == 1'|-Q 'ID == 5 )'|-Q ''|-Q 'not ID == 25' -l|-Q 'ID < 25 < 2' -l|-Q 'target == "/"'|-Q 'ID < 1KiB' -J""".replace("\n", "|").split("|")

def controls(ours):
    """Compare commands without root. Only change a private child's priority and affinity."""
    import fcntl, subprocess
    env = dict(os.environ, LC_ALL="C", PATH="/usr/bin:/bin", BPROC_NATIVE_ONLY="1", BPROC_WHY="1")
    count = 0
    cpu = min(os.sched_getaffinity(0))
    with tempfile.TemporaryDirectory() as d, open(d + "/lock", "w") as lock:
        # Other users' short-lived sleep processes must not change the result between reads.
        name = "bp-" + os.path.basename(d)
        os.symlink("/usr/bin/sleep", d + "/" + name)
        child = subprocess.Popen([d + "/" + name, "300"], start_new_session=True, env=env)
        try:
            pid = child.pid
            os.sched_setaffinity(pid, {cpu})
            nice = os.getpriority(os.PRIO_PROCESS, pid)
            open(d + "/mounts", "w").write(MOUNT_TABLE); open(d + "/fstab", "w").write(MOUNT_LIST)
            forms = [
                "taskset", f"taskset -p {pid}", f"taskset -apc {pid}", f"taskset -pc {cpu} {pid}",
                f"taskset -p {1 << cpu:x} {pid}", f"taskset -c {cpu}-{cpu}:2 sh -c 'grep Cpus_allowed_list /proc/self/status'",
                f"taskset 0x{1 << cpu:x} sh -c 'exit 23'", "taskset -c bad true", "taskset -p nope",
                "taskset -p 99999999", "taskset -p 0", "taskset 0xyz true",
                f"taskset -c 0{cpu} true", "flock -w -1 888", "flock -E -1 888",
                "flock", "flock bad", "flock 99999", "flock -w bad 3", "flock -E 256 3",
                f"flock -x {d} true", f"flock -s {lock.name} -c 'exit 42'", f"flock -o {lock.name} false",
                f"flock -F {lock.name} sh -c 'exit 32'", f"flock {lock.name} does-not-exist-bproc",
                f"flock {d}/missing/lock true", f"flock -oF {d} true",
                "setsid", "setsid -c true", "setsid -fw sh -c 'exit 31'", "setsid -w does-not-exist-bproc",
                "setsid -f true", "setsid -w sh -c 'test $(ps -o sid= -p $$) = $$'",
                f"renice -n {nice} -p {pid}", f"renice --relative 0 -g {pid}", "renice 10 -p 99999999",
                "renice 15 -u bproc-does-not-exist", "renice xyz -p 99999999", "renice 15 -p abc",
                "ionice", f"ionice -p {pid}", f"ionice -P {pid}", f"ionice -u {os.getuid()}",
                "ionice -c idle ionice", "ionice -c2 -n3 ionice", "ionice -p 99999999", "ionice -p nope",
                f"pstree {pid}", f"pstree -p {pid}", f"pstree -ap {pid}", f"pstree -pg {pid}",
                f"pstree -sp {pid}", "pstree -s 99999999", "pstree 99999999",
                "ps -C sleep -o", "ps -C sleep -o INVALID", "ps -C sleep --sort BAD",
                "ps -C sleep --ppid foo", "ps -C sleep --ppid 0", "ps -C '' -o pid",
                "vmstat bad", "vmstat 0", "vmstat -S X", "watch -n bad true",
                "findmnt -rn -o TARGET,SOURCE,FSTYPE", "findmnt -n -o FSTYPE -T /proc/self/status",
                "findmnt -J -T /tmp -o TARGET,SOURCE,FSTYPE", "findmnt -o BAD",
                "findmnt --kernel", "findmnt -k -n -o TARGET /proc", "findmnt --kernel=nope", "findmnt -m -l", "findmnt /proc -J", "findmnt -t nosysfs,tmpfs",
                "findmnt -O nosuid -l", "findmnt -O +nosuid", "findmnt -i -t tmpfs", "findmnt -t zzz", "findmnt -t zzz -J", "findmnt -d backward -l",
                "findmnt -N 1 /proc", "findmnt -F /proc/self/mountinfo -k", "findmnt -R -l /", "findmnt -o VFS-OPTIONS,FS-OPTIONS,OPT-FIELDS",
                "vmstat -p nope", "vmstat -d 1 0", "vmstat -y 1 0", f"fuser -a {d}/{name}", "fuser -l", "fuser -a 1/tcp", f"fuser -M {lock.name}",
                f"flock --fcntl {d} true", f"flock --fcntl {lock.name} echo k", f"flock --fcntl=x {lock.name} true",
                "lsblk -rno NAME,MAJ:MIN,TYPE", "lsblk -dn -o NAME,SIZE,TYPE", "lsblk -o BAD",
                f"fuser {lock.name}", f"fuser -s {lock.name}", f"fuser -u {lock.name}",
                *[f"findmnt -F {d}/{table} {rest}" for table in ("mounts", "fstab") for rest in MOUNT_FORMS],
                f"pwdx {pid}", f"pwdx /proc/{pid} 99999999 {pid}", "pwdx nope", "pwdx 1x",
                f"pmap {pid}", f"pmap -x {pid}", f"pmap -d {pid}", f"pmap -pq {pid}", f"pmap -qd {pid} 99999999",
                f"pmap -A 400000, {pid}", f"pmap -A x {pid}", "pmap 99999999",
                f"killall -0 {name}", f"killall -v -0 {name} nosuch-bproc", f"killall -0 -r '^{name}$'", f"killall -q {name[:-1]}", "killall -NOPE nosuch-bproc",
                f"killall -e -0 {name}x", f"killall -0 {d}/{name}", "killall /no/such/bproc", "killall -u no-such-user", "killall -l",
            ]
            for select in ("-C nosuch-bproc", f"-C {name}", f"-C nosuch-bproc -C {name}", f"-C {name} --ppid {pid}"):
                for fmt in ("pid=", "pid,ppid,comm --sort=-pid", "pid=,args= --sort pid",
                            "pid= --sort size", "pid= --sort fgid"):
                    forms.append(f"ps {select} -o {fmt}")
            for form in forms:
                args = shlex.split(form)
                a, b = [subprocess.run(prefix + args, capture_output=True, env=env, timeout=5)
                        for prefix in ([], [ours])]
                assert (a.returncode, a.stdout, a.stderr) == (b.returncode, b.stdout, b.stderr), (a, b)
                count += 1
            for prefix in ([], [ours]):
                for op in ("-s", "-x"):
                    for args, status in [([op, str(lock.fileno())], 0), (["-n", "-E", "47", lock.name, "true"], 47),
                                         (["-w", ".04", "-E", "49", lock.name, "true"], 49),
                                         (["-u", str(lock.fileno())], 0), (["-n", lock.name, "true"], 0)]:
                        r = subprocess.run(prefix + ["flock"] + args, env=env, capture_output=True,
                                           pass_fds=(lock.fileno(),), timeout=3)
                        assert (r.returncode, r.stdout, r.stderr) == (status, b"", b""), r
                for flags in ([], ["-o"]):
                    # A live descendant retains the descriptor after the direct child exits unless -o closed it.
                    p = subprocess.run(prefix + ["flock"] + flags + [lock.name, "sh", "-c",
                                       "sleep 0.3 </dev/null >/dev/null 2>&1 &"], env=env, check=True)
                    try:
                        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        assert flags
                        fcntl.flock(lock, fcntl.LOCK_UN)
                    except BlockingIOError:
                        assert not flags
                    time.sleep(.4)
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    fcntl.flock(lock, fcntl.LOCK_UN)
            count += 12
            for prefix in ([], [ours]):
                with open(d + "/private", "w") as target:
                    holder = subprocess.Popen(["sleep", "60"], stdout=target, env=env)
                try:
                    r = subprocess.run(prefix + ["fuser", "-k", "-TERM", target.name],
                                       capture_output=True, env=env, timeout=10)
                    assert r.returncode == 0 and r.stdout.split() == [str(holder.pid).encode()], r
                    assert holder.wait(timeout=3) == -15
                finally:
                    holder.terminate()
                    holder.wait()
            count += 1
            # Screen control sequences differ. Compare the command's effects and the exit cause.
            for flags, command, runs, code in [
                (["-q", "1"], "echo stable", 2, 0),
                (["-g"], "wc -l < runs", 2, 0),
                (["-e"], "exit 5", 1, 8),
            ]:
                for prefix in ([], [ours]):
                    with open(d + "/runs", "w"):
                        pass
                    r = subprocess.run(prefix + ["watch", "-t", "-n", ".1"] + flags +
                                       ["echo x >> runs; " + command], cwd=d, capture_output=True,
                                       stdin=subprocess.DEVNULL, env=dict(env, TERM="dumb"), timeout=8)
                    with open(d + "/runs") as log:
                        assert (r.returncode, r.stderr, log.readlines()) == (code, b"", ["x\n"] * runs), r
                count += 1
            # Live counters change between reads. Compare headers and require all 18 sample fields.
            for flags in ([], ["-a"], ["-w"], ["-S", "M"], ["-y", "1", "1"]):
                a, b = [subprocess.run(prefix + ["vmstat"] + flags, capture_output=True, env=env,
                                      timeout=8) for prefix in ([], [ours])]
                assert a.returncode == b.returncode == 0 and a.stderr == b.stderr == b""
                assert a.stdout.splitlines()[:2] == b.stdout.splitlines()[:2]
                for result in (a, b):
                    values = list(map(int, result.stdout.splitlines()[2].split()))
                    assert len(values) == 18 and 96 <= sum(values[-6:]) <= 104, result
                count += 1
        finally:
            child.terminate()
            child.wait()
    print(count, "control comparisons passed")

if __name__ == "__main__": sys.exit(main())
