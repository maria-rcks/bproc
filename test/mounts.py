#!/usr/bin/env python3
"""`mount` and `umount` of the original and of bproc, each in a mount space of its own.

usage: mounts.py BPROC [-v] [SEED SECONDS]      as root in a throwaway privileged container

Each case is a row of commands. After every one, output, errors, status and the mount table have to be
the same. With SEED and SECONDS, random rows are made as well.
"""
import json, os, random, re, shlex, subprocess, sys, time

CASES = """
mount -t tmpfs tmpfs /m/a; umount /m/a
mount -t proc proc /m/b; umount /m/b
mount -t tmpfs -o size=1M,mode=700,noexec,nosuid,nodev,ro x /m/a; mount -o remount,rw /m/a; mount -o remount,size=2M /m/a; umount /m/a
mount -t tmpfs -o noatime,nodiratime,sync,dirsync,lazytime,rw t /m/a; mount -o remount,ro t /m/a; mount -o remount,bind,noexec /m/a; mount -o remount,noatime /m/a
mount -t tmpfs t /m/a; mount --bind /m/a /m/b; mount -o remount,bind,ro /m/b; mount -o remount,ro,bind /m/a; umount /m/b; umount /m/a
mount --bind /m/f /m/g; umount /m/g
mount -o bind,ro /m/c /m/b; mount -o bind,noatime /m/a /m/b; mount -o bind,private /m/a /m/c; mount --bind --make-private /m/a /m/c
mount -t tmpfs t /m/a; mount -t tmpfs u /m/a/x; mkdir -p /m/a/y; mount -t tmpfs v /m/a/y; mount --rbind /m/a /m/b; umount /m/a; umount -l /m/b
mount -t tmpfs t /m/a; mount --make-shared /m/a; mount --bind /m/a /m/b; mount --make-slave /m/b; mount --make-rprivate /m/a; mount --make-unbindable /m/a; mount --bind /m/a /m/c; mount --make-rshared /m/a
mount -t tmpfs t /m/a; mount --move /m/a /m/b; mount -M /m/b /m/c; umount /m/c
mount -t tmpfs t /m/link; umount /m/link; mount -t tmpfs t /m/a/../b/; umount /m/a/../b/; umount /m/b
cd /m; mount -t tmpfs t a; mount --bind a b; umount b a; umount a; umount ./b link; umount a/../c
cd /m; mount -v --bind a b; mount -v --rbind /m/a b; mount -v --make-private /m/b; mount -v -t tmpfs none /m/c; mount -v -o remount,ro /m/c
mount -r -t tmpfs t /m/a; mount -w -t tmpfs t /m/a; mount -o ro,rw -t tmpfs t /m/a; mount -o rw,ro -t tmpfs t /m/a; mount -r -o rw -t tmpfs t /m/a
mount -t tmpfs -o defaults,size=1m tmpfs /m/a; mount -n -t tmpfs t /m/b; mount -t tmpfs --source t --target /m/c; mount tmpfs -t tmpfs /m/d
mount -t devpts -o newinstance,ptmxmode=0666,mode=620 devpts /m/d; mount -t sysfs none /m/a; mount -t cgroup2 none /m/b; mount -t mqueue mq /m/c; mount -t ramfs r /m/a
mount -o strictatime,nosymfollow -t tmpfs t /m/d; mount -o relatime,suid,dev,exec -t tmpfs t /m/d; mount -osize=1m,uid=1000 -ttmpfs t /m/a
mount -t overlay -o lowerdir=/m/a:/m/b overlay /m/d; mount -t overlay o -o lowerdir=/m/a /m/c; umount /m/d /m/c
mount -t bogusfs x /m/a; mount -t tmpfs t /m/nodir; mount -t tmpfs t /m/f; mount -o remount,ro /m/x; mount -o remount,ro /m; mount --move /m/f /m/a; mount --make-shared /m/x; mount -t tmpfs t ""
mount -t tmpfs -o bogus=1 x /m/a; mount --bind /m/no /m/a; mount --bind /m/f /m/a; mount -t proc proc /m/f; mount x y z; mount /m/a; mount /dev/nosuch /m/a; mount -t ext4 /dev/nosuch /m/a
umount /m/a /nowhere /m/a /m/zz; mount -t tmpfs t /m/a; umount /m/a /m; umount /nowhere /m; umount; umount -zz; umount ""
mount -t tmpfs t /m/a; umount -f /m/a; umount -l /m/a; mount -t tmpfs t /m/a; mount -t tmpfs u /m/a; umount /m/a; umount -fl /m/a; umount --lazy /m/a
mount -t tmpfs t /m/a; mount -t tmpfs t /m/a/deep 2>/dev/null; cd /m/a; umount /m/a; cd /; umount /m/a
mount -t tmpfs t /m/a; mount -t tmpfs u /m/a/busy 2>/dev/null; mkdir /m/a/in; mount -t tmpfs v /m/a/in; umount /m/link; umount /m/a/; umount /m/b/../a; umount /m//a; cd /m; umount link; umount ./a; umount a; umount b; umount a/in; umount link/
mount -t tmpfs -o ro t /m/a; mount -o remount t /m/a; mount -o remount,ro t /m/a; mount -o remount,nodev t /m/a; mount -o remount,ro,size=2m t /m/a; mount -o remount,size=3m t /m/a; mount -o remount,bind t /m/a
mount -t tmpfs -o ro,nosuid t /m/a; mount -o remount /m/a; mount -o remount,noexec t /m/a; mount -o remount,rw /m/a
umount /m/a /m/a /m/a; umount /m/a /m/a /m/a /m/a /m/a /m/a /m/a; umount /m/a /m/a /m/a /m/a /m/a /m/a /m/a /m/a; umount /m/a /m/a /m/a /m/a /m/a /m/a /m/a /m/a /m/a
mount -t tmpfs srv:/x /m/a; mount -t tmpfs two /m/b; mount -t tmpfs two /m/c; umount srv:/x; umount two; umount two; umount two; mount -t tmpfs //srv/x /m/a; umount //srv/x
fstab "t /m/a tmpfs nosuid,noexec 0 0"; mount -t tmpfs t /m/a; mount -o remount,ro /m/a; mount -o remount,rw /m/link; cd /m; mount -o remount,ro a; mount -o remount,rw ./link; mount -o remount,ro t a
cd /m; fstab "t a tmpfs noexec,nosuid"; mount -t tmpfs t a; mount -o remount,ro link; mount -o remount,rw /m/a; mount -o remount,ro a
mount -t ""; mount -t "" x /m/a; mount -t tmpfs t /m/a; cd /m; mount -t tmpfs cover /proc; umount link; umount a; umount /m/a; umount /proc
fstab "# /m/a"; mount -t tmpfs t /m/a; mount -o remount,ro /m/a; fstab "/dev/x /m/link tmpfs nodev 0 0"; mount -o remount,rw /m/a
mount -t tmpfs "a source" "/m/with blank"; mount -t tmpfs; mount -t proc; mount -t noproc,tmpfs; mount -t nosuch; mount; umount "/m/with blank"
mount -t tmpfs -o size=50%,nr_inodes=1k,huge=never t /m/a; mount -t proc -o hidepid=2,gid=5 p /m/b; mount -t tmpfs -o "size=1m,,mode=755," t /m/c
mount -t ext4 LOOP0 /m/a; mount -t ext4 -o noload,ro,errors=continue LOOP0 /m/b; umount /m/a; umount /m/b
mount -t ext4 -o ro LOOP0 /m/a; mount -o remount,rw /m/a; umount /m/a; mount LOOP0 /m/a; umount LOOP0
mount --bind /m/a /m/b; mount -o bind,remount,nosuid,nodev /m/b; mount -o remount,bind,suid /m/b; mount -o remount,bind,rw,noatime /m/b
mount -t tmpfs --make-private t /m/a; mount -t tmpfs -o shared t /m/b; mount --make-private --bind /m/a /m/c; mount --help; mount -V; umount -V; mount -a; mount -l
POSIXLY_CORRECT=1 mount -t tmpfs t /m/a -o ro; POSIXLY_CORRECT=1 umount /m/a -l; POSIXLY_CORRECT=1 mount --bind /m/a /m/b -r
mount --make-rslave /; mount --make-private /m/a; mount --make-rprivate /; umount -R /m; umount -q /m/a; umount -v /m
"""

# Stays open, so that it can be read when something is mounted over /proc.
TABLE = open("/proc/self/mountinfo")

def table():
    """The mount table without the numbers that differ in every space."""
    out, peers = [], {}
    TABLE.seek(0)
    for l in TABLE:
        w = l.split()
        w = [re.sub(r"(shared|master|propagate_from):(\d+)", lambda m: m[1] + ":" + str(peers.setdefault(m[2], len(peers))), x) for x in w]
        out.append(" ".join([re.sub(r"^0:\d+$", "0:N", w[2])] + w[3:]))
    return out

def inner(folder):
    """Runs the steps on standard input with the programs of `folder`."""
    steps = json.load(sys.stdin); done = []
    subprocess.run(["/usr/bin/mount", "--make-rprivate", "/"], check=True)
    subprocess.run(["/usr/bin/mount", "-t", "tmpfs", "test", "/m"], check=True)
    for d in ("a", "a/x", "b", "c", "d", "with blank"): os.makedirs("/m/" + d)
    for f in "fg": open("/m/" + f, "w").write(f)
    os.symlink("/m/a", "/m/link")
    # Its own fstab, empty at first.
    open("/m/.fstab", "w").close(); subprocess.run(["/usr/bin/mount", "--bind", "/m/.fstab", "/etc/fstab"], check=True)
    for words in steps:
        if words[0] == "cd": os.chdir(words[1]); continue
        if words[0] == "mkdir": subprocess.run(words); continue
        if words[0] == "fstab": open("/etc/fstab", "w").write(words[1] + "\n"); continue
        extra = dict([words[0].split("=")]) if "=" in words[0] else {}; words = words[len(extra):]
        quiet = "2>/dev/null" in words; words = [w for w in words if w != "2>/dev/null"]
        # The process number is part of nothing here, and the clock of nothing either.
        r = subprocess.run(words, executable=f"{folder}/{words[0]}", capture_output=True, stdin=subprocess.DEVNULL, env={"PATH": "/usr/bin"} | extra | ({"BPROC_WHY": "1"} if "bproc" in folder else {}))
        err = r.stderr.decode(errors="replace"); why = re.findall(r"^\w+: to the original: (.*)\n", err, re.M); err = re.sub(r"^\w+: to the original: .*\n", "", err, flags=re.M)
        done.append({"call": shlex.join(words), "out": r.stdout.decode(errors="replace"), "err": "" if quiet else err, "status": r.returncode, "table": table(), "why": why[0] if why else ""})
    json.dump(done, sys.stdout)

def run(folder, steps):
    r = subprocess.run(["unshare", "-m", sys.executable, "-B", os.path.abspath(__file__), "--inner", folder], input=json.dumps(steps), capture_output=True, text=True)
    if r.returncode: sys.exit("the test itself failed: " + r.stderr[-600:])
    return json.loads(r.stdout)

SAVE = os.environ.get("SAVE", "/tmp/bproc-differences")

def main():
    verbose = "-v" in sys.argv; args = [a for a in sys.argv[1:] if a != "-v"]
    os.makedirs("/m", exist_ok=True); folder = "/tmp/bproc-mounts"; os.makedirs(folder, exist_ok=True)
    for t in ("mount", "umount"):
        if os.path.lexists(f"{folder}/{t}"): os.unlink(f"{folder}/{t}")
        os.symlink(os.path.abspath(args[0]), f"{folder}/{t}")
    rows = [[shlex.split(s) for s in l.split(";")] for l in CASES.strip().split("\n")]
    image = "/tmp/bproc-ext4"
    subprocess.run(f"truncate -s 8M {image}; mkfs.ext4 -qF {image}", shell=True, check=True)
    loop = subprocess.run(["losetup", "-f", "--show", image], capture_output=True, text=True).stdout.strip()
    if loop:
        # Loop devices are special to the original, so the test sees them under a plain name.
        st = os.stat(loop); os.path.exists("/dev/zz") or os.mknod("/dev/zz", 0o60600, st.st_rdev)
    count = {"same": 0, "handed": 0, "different": 0}; end = time.time() + (float(args[2]) if len(args) > 2 else 0); r = random.Random(int(args[1]) if len(args) > 1 else 0)
    def one(steps):
        steps = [[w.replace("LOOP0", "/dev/zz") for w in s] for s in steps]
        a, b = run("/usr/bin", steps), run(folder, steps)
        for x, y in zip(a, b):
            handed = y.pop("why"); x.pop("why")
            if x != y:
                count["different"] += 1; os.makedirs(SAVE, exist_ok=True)
                json.dump({"steps": steps, "original": a, "bproc": b}, open(f"{SAVE}/mounts-{time.time():.3f}.json", "w"), indent=1)
                print("different:", x["call"], f"   (after {[z['call'] for z in a[:a.index(x)]][-3:]}){'  handed over' if handed else ''}")
                for k in ("status", "out", "err"):
                    if x[k] != y[k]: print(f"   {k}: {x[k]!r:.170}\n    and {y[k]!r:.170}")
                for l in [l for l in x["table"] if l not in y["table"]][:2]: print("   only original:", l[:150])
                for l in [l for l in y["table"] if l not in x["table"]][:2]: print("   only bproc:   ", l[:150])
                return
            count["handed" if handed else "same"] += 1
            if handed and verbose: print(f"handed: {x['call']}   ({handed})")
    for steps in rows: one(steps)
    P = ["/m/a", "/m/b", "/m/c", "/m/d", "/m/a/x", "/m/link", "/m/f", "/m/nodir"]
    O = ["ro", "rw", "nosuid", "suid", "nodev", "dev", "noexec", "exec", "noatime", "relatime", "strictatime", "nodiratime", "size=1m", "mode=700", "nosymfollow", "defaults", "sync", "lazytime", "private", "shared"]
    opts = lambda: ",".join(r.sample(O, r.randint(1, 3)))
    while time.time() < end:
        steps = []
        for _ in range(r.randint(2, 9)):
            p, q = r.choice(P), r.choice(P)
            steps.append(r.choice([lambda: ["mount", "-t", r.choice(["tmpfs", "tmpfs", "proc", "ramfs"]), "s%d" % r.randint(0, 9), p], lambda: ["mount", "-t", "tmpfs", "-o", opts(), "t", p], lambda: ["mount", "--bind", p, q], lambda: ["mount", "--rbind", p, q], lambda: ["mount", "-o", "bind," + opts(), p, q],
                lambda: ["mount", "-o", "remount," + opts(), p], lambda: ["mount", "-o", "remount,bind," + opts(), p], lambda: ["mount", "--move", p, q], lambda: ["mount", "--make-" + r.choice(["", "r"]) + r.choice(["private", "shared", "slave", "unbindable"]), p],
                lambda: ["umount", p], lambda: ["umount", p, q], lambda: ["umount", "-l", p], lambda: ["mount"], lambda: ["mount", "-t", "ext4", "-o", r.choice(["ro", "rw", "noatime"]), "LOOP0", p]])())
        one(steps)
    if loop: subprocess.run(["losetup", "-d", loop])
    print(", ".join(f"{v} {k}" for k, v in count.items()))
    return 1 if count["different"] else 0

if __name__ == "__main__": inner(sys.argv[2]) if sys.argv[1:2] == ["--inner"] else sys.exit(main())
