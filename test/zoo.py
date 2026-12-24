#!/usr/bin/env python3
"""A set of made-up processes that hold still, so that two programs run after each other see the same.

usage: zoo.py [EXTRA] [long]      as root in a throwaway container. Stays until it is killed.
EXTRA adds that many plain processes, `long` one with a very long command line. Prints `ready` when everything stands.
"""
import ctypes, mmap, os, pty, shutil, signal, socket, struct, sys, threading, time

libc = ctypes.CDLL(None, use_errno=True)
keep = []

def name(text):
    libc.prctl(15, text + b"\0", 0, 0, 0)

def child(setup, argv=None, exe="/bin/sleep"):
    """Forks, runs `setup`, then becomes `exe` under `argv`, or just waits."""
    r, w = os.pipe()
    pid = os.fork()
    if pid == 0:
        try:
            os.close(r)
            os.set_inheritable(w, False)
            setup()
            if argv is not None:
                os.execv(exe, argv)
            os.write(w, b"x")
            os.close(w)
            while True:
                signal.pause()
        except BaseException as e:
            sys.stderr.write("zoo: %r\n" % (e,))
            os._exit(1)
    os.close(w)
    os.read(r, 1)
    os.close(r)
    return pid

def user(uid, gid, groups=()):
    os.setgroups(list(groups))
    os.setresgid(gid, gid, gid)
    os.setresuid(uid, uid, uid)

def on_tty(fore):
    """A session with a terminal of its own, and a second process in it."""
    m, s = pty.openpty()
    keep.append(m)
    def run():
        os.setsid()
        libc.ioctl(s, 0x540E, 0)
        for fd in (0, 1, 2):
            os.dup2(s, fd)
        other = os.fork()
        if other == 0:
            os.setpgid(0, 0)
            os.execv("/bin/sleep", ["behind", "99999"])
        try: os.setpgid(other, other)
        except OSError: pass
        if fore:
            signal.signal(signal.SIGTTOU, signal.SIG_IGN)
            os.tcsetpgrp(0, other)
    return run

def threads():
    name(b"many threads")
    for _ in range(3):
        threading.Thread(target=signal.pause if False else (lambda: time.sleep(10**8)), daemon=True).start()

def locked():
    name(b"locked")
    m = mmap.mmap(-1, 65536)
    m.write(b"x" * 65536)
    libc.mlockall(1)
    keep.append(m)

def zombie():
    name(b"parent")
    if os.fork() == 0:
        name(b"gone")
        os._exit(3)
    time.sleep(0.05)

def stopped(): name(b"stopped")

def sockets():
    name(b"sockets")
    def tcp(fam, addr, port, n=5):
        s = socket.socket(fam, socket.SOCK_STREAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        if fam == socket.AF_INET6: s.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0 if addr == "::" else 1)
        s.bind((addr, port)); s.listen(n); keep.append(s); return s
    a = tcp(socket.AF_INET, "127.0.0.1", 3000, 511)
    tcp(socket.AF_INET, "0.0.0.0", 8080, 128)
    tcp(socket.AF_INET6, "::", 5173, 4096)
    b = tcp(socket.AF_INET6, "::1", 6000)
    tcp(socket.AF_INET, "127.0.0.1", 22)
    for srv, fam, to in ((a, socket.AF_INET, ("127.0.0.1", 3000)), (b, socket.AF_INET6, ("::1", 6000))):
        for k in range(2):
            c = socket.socket(fam, socket.SOCK_STREAM); c.connect(to); keep.append(c)
            s, _ = srv.accept(); keep.append(s)
            if k: s.shutdown(socket.SHUT_WR)
    c.send(b"unread")
    w = socket.create_connection(("127.0.0.1", 3000)); keep.append(w)   # waits in the queue
    m = socket.create_connection(("127.0.0.1", 5173)); keep.append(m)   # IPv4 to a socket for both
    keep.append(next(x for x in keep if x.getsockname()[1] == 5173).accept()[0])
    for fam, addr, port in ((socket.AF_INET, "0.0.0.0", 5353), (socket.AF_INET, "127.0.0.1", 53), (socket.AF_INET6, "::", 5353)):
        u = socket.socket(fam, socket.SOCK_DGRAM); 
        if fam == socket.AF_INET6: u.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
        u.bind((addr, port)); keep.append(u)
    u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); u.bind(("127.0.0.1", 4001)); u.connect(("127.0.0.1", 53)); keep.append(u)
    for kind, path in ((socket.SOCK_STREAM, "/tmp/zoo/stream.sock"), (socket.SOCK_DGRAM, "/tmp/zoo/dgram.sock"), (socket.SOCK_SEQPACKET, "\0abstract name")):
        x = socket.socket(socket.AF_UNIX, kind); x.bind(path); keep.append(x)
        if kind != socket.SOCK_DGRAM: x.listen(3)
        if kind == socket.SOCK_STREAM:
            y = socket.socket(socket.AF_UNIX, kind); y.connect(path); keep.append(y); keep.append(x.accept()[0])
    keep.extend(socket.socketpair())
    r = socket.socket(socket.AF_INET, socket.SOCK_RAW, 1); keep.append(r)
    keep.append(socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(3)))
    keep.append(socket.socket(socket.AF_NETLINK, socket.SOCK_RAW, 0))

def shared():
    """A server whose workers share its sockets, as nginx does."""
    name(b'pre"fork) x')
    s = socket.socket(); s.bind(("127.0.0.1", 4100)); s.listen(9); keep.append(s); keep.append(os.dup(s.fileno()))
    t = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); t.setsockopt(socket.SOL_SOCKET, 25, b"lo\0"); t.bind(("127.0.0.53", 53)); keep.append(t)
    c = socket.create_connection(("127.0.0.1", 5173)); keep.append(c)
    for k in range(3): child(lambda: name(b"worker%d" % k))

def files():
    name(b"files")
    keep.append(open("/tmp/zoo/plain file", "w+")); keep[-1].write("x" * 5000); keep[-1].flush()
    keep.append(open("/tmp/zoo/read", "r")); keep.append(open("/tmp/zoo/append", "a"))
    g = open("/tmp/zoo/gone", "w"); keep.append(g); os.unlink("/tmp/zoo/gone")
    keep.append(open(b"/tmp/zoo/odd\n\xff\x01name", "w"))
    keep.extend(os.pipe()); keep.append(os.open("/tmp/zoo/fifo", os.O_RDWR))
    keep.append(os.eventfd(0)); keep.append(os.memfd_create("a memfd")); keep.append(os.open("/tmp", os.O_RDONLY))
    import select
    keep.append(select.epoll()); keep.append(open("/dev/null")); keep.append(open("/dev/urandom", "rb"))
    keep.append(open("/proc/self/stat"))
    os.chdir("/tmp/zoo")

def main():
    # The same process numbers on every run: 100 for this one, its children from 101 on, and all of them higher by $BASE.
    with open("/proc/sys/kernel/ns_last_pid", "w") as f: f.write(str(99 + int(os.environ.get("BASE", 0))))
    if os.fork(): os._exit(0)
    os.setsid()
    extra = int(sys.argv[1]) if sys.argv[1:2] and sys.argv[1].isdigit() else 0
    signal.signal(signal.SIGCHLD, signal.SIG_DFL)
    os.makedirs("/tmp/zoo", exist_ok=True)
    for n in os.listdir(b"/tmp/zoo"): os.unlink(b"/tmp/zoo/" + n)
    open("/tmp/zoo/read", "w").write("hello\n"); os.mkfifo("/tmp/zoo/fifo")
    sleep = lambda *w: [x if isinstance(x, bytes) else x.encode() for x in w]
    none = lambda: None
    child(none, sleep("sleep", "99999"))
    child(none, sleep("node", "/srv/app/server.js", "--port", "3000"), "/tmp/zoo-wait")
    child(none, sleep("/usr/bin/python3", "-m", "http.server", "a b", "", "last"), "/tmp/zoo-wait")
    child(none, sleep("wiped", "its", "words"), "/tmp/zoo-wait")
    child(none, sleep("long", "x" * 3000, "y" * 200, "end"), "/tmp/zoo-wait")
    child(none, sleep(b"odd\n\t\x01\x7f\xff", "é ü 漢字 🙂".encode(), b"\xc3\x28", b"\x1b[31mred"), "/tmp/zoo-wait")
    child(lambda: name(b"we ird)( R 1\n"))
    child(lambda: name("é漢字".encode()))
    child(lambda: name(b""))
    child(lambda: name(b"0digit"))
    child(lambda: name(b"exactly15chars!"))
    child(lambda: user(1000, 1000, (4, 24, 1000)), sleep("vite", "dev"), "/tmp/zoo-wait")
    child(lambda: user(33, 33), sleep("web server", "--quiet"), "/tmp/zoo-wait")
    child(lambda: user(1001, 1001), sleep("long-user", "1"), "/tmp/zoo-wait")
    child(lambda: user(54321, 54321), sleep("nobody-knows", "1"), "/tmp/zoo-wait")
    child(lambda: (os.setresgid(33, 1000, 4), os.setresuid(33, 1000, 0)))
    child(lambda: os.nice(7), sleep("sleep", "1000001"))
    child(lambda: os.nice(-5), sleep("sleep", "1000002"))
    child(os.setsid, sleep("sleep", "1000003"))
    for p, prio in ((1, 10), (2, 20), (3, 0), (5, 0)):
        child(lambda: os.sched_setscheduler(0, p, os.sched_param(prio)), sleep("sleep", "100001%d" % p))
    child(threads); child(locked); child(zombie); child(sockets); child(files)
    child(on_tty(True), sleep("front", "99999")); child(on_tty(False), sleep("front2", "99999"))
    p = child(stopped); os.kill(p, signal.SIGSTOP)
    # Processes whose parent is gone: one leads a session, two don't.
    def orphan(lead):
        def run():
            name(b"go-between")
            os.closerange(3, 1024)
            if os.fork() == 0:
                if lead: os.setsid()
                name(b"orphan-lead" if lead else b"orphan")
                if os.fork() == 0: name(b"its child")
                signal.pause()
            os._exit(0)
        return run
    for lead in (True, False, True): os.waitpid(child(orphan(lead)), 0)
    # A few levels of children.
    def tree(depth):
        def run():
            name(b"level%d" % depth)
            if depth < 4:
                for _ in range(2): child(tree(depth + 1) if _ == 0 else (lambda: name(b"leaf")))
        return run
    child(tree(1))
    child(shared)
    for n in (b"samename-b", b"samename-a", b"samename-c"): child(lambda: name(n))
    def high():
        """Sockets with large numbers."""
        name(b"high")
        s = socket.socket(); s.bind(("127.0.0.1", 4200)); s.listen(1); keep.append(s)
        for fd in (321, 1999, 10001, 23456): os.dup2(s.fileno(), fd)
    child(high)
    def anons():
        """Descriptors that are no files, locks, offsets and a program that is gone."""
        import fcntl, select
        name(b"anons"); e = select.epoll(); keep.append(e); p = os.pipe(); e.register(p[0])
        for _ in range(3): e.register(os.eventfd(0))
        keep.append(select.epoll()); os.pidfd_open(1); libc.inotify_init(); libc.timerfd_create(1, 0)
        for n, how, part in (("a", fcntl.LOCK_EX, 0), ("b", fcntl.LOCK_SH, 0), ("c", fcntl.LOCK_EX, 5), ("d", fcntl.LOCK_SH, 5)):
            f = open("/tmp/zoo/lock" + n, "w+"); keep.append(f)
            fcntl.lockf(f, how, part) if part else fcntl.flock(f, how)
        f = open("/tmp/zoo/big", "w"); os.ftruncate(f.fileno(), 10**10); os.lseek(f.fileno(), 12345678901, 0); keep.append(f)
        z = open("/dev/zero", "rb", 0); keep.append(z); os.lseek(z.fileno(), 0, 0); keep.append(pty.openpty())
    child(anons)
    for n in ("containerd-shim-runc-v2", "containerd-shim", "containerd-shi", "fifteen-letters"):
        shutil.copy("/tmp/zoo-wait", "/tmp/zoo/" + n); child(none, sleep("/tmp/zoo/" + n), "/tmp/zoo/" + n)
    def bound():
        """TCP sockets that are bound, and no more than that."""
        name(b"bound")
        for f, a in ((socket.AF_INET, "127.0.0.1"), (socket.AF_INET, "0.0.0.0"), (socket.AF_INET6, "::1"), (socket.AF_INET6, "::")):
            s = socket.socket(f); f == socket.AF_INET6 and s.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1); s.bind((a, 3900 + len(keep) % 50 if a in ("127.0.0.1", "::1") else 3990)); keep.append(s)
        keep.append(socket.socket())
    child(bound)
    # Too long for `ps`, which hands over then, so most labs do without it.
    # Lines that no C library takes for a user or a group, or that name one in a way of their own.
    if "zed:" not in open("/etc/passwd").read():
        open("/etc/passwd", "a").write("zed:x:1000\nzep:x:1000:\n zid:x:1000:1000::/:/bin/sh\nzog:x:1000:1000::/:/bin/sh:more\nzag:x: 1000:1000::/:/bin/sh\nzug:x:01000:1000::/:/bin/sh\n+zap:x:1000:1000::/:/bin/sh\nzen:x::\nzol:x:1000:1000::/:/bin/sh\nzol:x:33:33::/:/bin/sh\n")
        open("/etc/group", "a").write("zed:x\nzep:x:1000\nzog:x:1000::\n+zap:x:1000:\nzol:x:1000:\n zid:x:1000:\n")
    if "long" in sys.argv: child(none, sleep("x" * 100000, "y" * 31069 + " tail"), "/tmp/zoo-wait")
    if "long" in sys.argv: child(none, sleep("app", "y" * 70000, "z" * 70000, "NEEDLE"), "/tmp/zoo-wait")
    for n in ("(sd-pam)", "a(b)c", "a)b", "((x))"): child(lambda n=n: name(n.encode()))
    def rare():
        """Descriptors that only some programs have."""
        import select
        name(b"rare"); keep.append(os.open("/etc/passwd", os.O_PATH)); keep.append(os.open("/etc", os.O_PATH)); keep.append(open("/proc/self/ns/net"))
        for many in (31, 32, 40):
            e = select.epoll(); keep.append(e)
            for _ in range(many): e.register(os.eventfd(0))
    child(rare)
    def netlinks():
        name(b"netlinks")
        for kind, bound in ((15, True), (0, True), (0, False)):
            s = socket.socket(16, 3, kind); keep.append(s); bound and s.bind((0, 1))
    child(netlinks)
    def elsewhere(own):
        """The same path and number, another file: a program from a file system of its own at the same place."""
        libc.unshare(0x20000) if own else None
        os.makedirs("/tmp/zoo-own", exist_ok=True)
        libc.mount(b"none", b"/", None, 0x44000, None) if own else None
        libc.mount(b"own", b"/tmp/zoo-own", b"tmpfs", 0, None)
        shutil.copy("/tmp/zoo-wait", "/tmp/zoo-own/lib"); f = open("/tmp/zoo-own/lib", "rb"); keep.append(mmap.mmap(f.fileno(), 0, prot=mmap.PROT_READ))
        name(b"elsewhere" if own else b"here")
    child(lambda: elsewhere(False)); child(lambda: elsewhere(True))
    def covered():
        """A mapped file, and then another file system over its place, with a file of the same number."""
        os.makedirs("/tmp/zoo-cover", exist_ok=True)
        for turn in (1, 2):
            libc.mount(b"cover", b"/tmp/zoo-cover", b"tmpfs", 0, None)
            shutil.copy("/tmp/zoo-wait", "/tmp/zoo-cover/lib")
            if turn == 1:
                with open("/tmp/zoo-cover/lib", "rb") as f: keep.append(mmap.mmap(f.fileno(), 0, prot=mmap.PROT_READ))
        name(b"covered")
    child(covered)
    shutil.copy("/tmp/zoo-wait", "/tmp/zoo/short-lived"); child(none, sleep("short-lived"), "/tmp/zoo/short-lived"); os.unlink("/tmp/zoo/short-lived")
    # Characters past ASCII: plain, wide, unprintable, unassigned, controls, and bytes that are none.
    for n, w in enumerate(("app h\xe9llo", "app \u2028\u6f22 \u0378", "app \x85\x9f\x01\x7f\tx", b"app \xff\xc3 \xe2\x80 \xed\xa0\x80 \xc0\xaf \xf4\x90\x80\x80 end", "app e\u0301 \u200b\U0001f600")):
        child(none, sleep(w), "/tmp/zoo-wait")
    def locks():
        """Locks that others wait for, several on one file, and locks on what is no plain descriptor."""
        import fcntl
        EX, SH = fcntl.LOCK_EX, fcntl.LOCK_SH
        file = lambda n: (keep.append(open("/tmp/zoo/" + n, "a+")), keep[-1].truncate(8192), keep[-1])[2]
        def waits(n, call, how):
            if os.fork() == 0: name(b"waits"); call(file(n), how); signal.pause()
            time.sleep(0.05)
        def ranges(*hows):
            for k, how in enumerate(hows): fcntl.lockf(keep[-1], how, 1, k * 100)
        name(b"holds")
        # The second one that waits stands behind the first, and the list of the kernel moves it further in.
        for n, call in (("flocked", fcntl.flock), ("ranged", fcntl.lockf)):
            call(file(n), EX)
            for _ in range(2): waits(n, call, EX)
        for n, hows in (("rw", (SH, EX)), ("wr", (EX, SH)), ("rwr", (SH, EX, SH)), ("wrw", (EX, SH, EX))): file("two-" + n); ranges(*hows)
        file("two-kinds"); fcntl.flock(keep[-1], EX); ranges(SH)
        # Held and waited for by one process.
        fcntl.flock(file("itself"), EX); f = file("itself"); threading.Thread(target=lambda: fcntl.flock(f, EX), daemon=True).start()
        for n, how in (("lease-r", fcntl.F_RDLCK), ("lease-w", fcntl.F_WRLCK)):
            file(n); keep.pop().close(); keep.append(open("/tmp/zoo/" + n)); fcntl.fcntl(keep[-1], fcntl.F_SETLEASE, how)
        keep.extend(os.pipe()); fcntl.flock(keep[-1], EX)
        keep.append(os.open("/tmp/zoo/fifo", os.O_RDWR)); fcntl.flock(keep[-1], SH)
        keep.append(os.eventfd(0)); fcntl.flock(keep[-1], SH)
        keep.append(pty.openpty()); fcntl.flock(keep[-1][0], EX)
        s = socket.socket(socket.AF_UNIX); keep.append(s); fcntl.flock(s, EX)
    child(locks)
    def places():
        """Locks on the folder it stands in, its root, its program and what it has mapped."""
        import fcntl
        name(b"places"); locked = lambda path, how: (keep.append(os.open(path, os.O_RDONLY)), fcntl.flock(keep[-1], how))
        for n, how, part, close in (("whole", fcntl.LOCK_SH, 0, False), ("part", fcntl.LOCK_EX, 5, False), ("closed", None, 0, True)):
            f = open("/tmp/zoo/map-" + n, "w+"); f.truncate(8192); keep.append(mmap.mmap(f.fileno(), 8192))
            fcntl.lockf(f, how, part) if how is not None else fcntl.flock(f, fcntl.LOCK_EX)
            f.close() if close else keep.append(f)
        locked("/proc/self/exe", fcntl.LOCK_SH); locked("/", fcntl.LOCK_SH)
        os.makedirs("/tmp/zoo-here", exist_ok=True); os.chdir("/tmp/zoo-here"); locked(".", fcntl.LOCK_EX)
    child(places)
    for k in range(extra):
        if os.fork() == 0:
            os.execv("/tmp/zoo-wait", ["worker", "--id", str(k), "--config", "/etc/app/worker.toml", "--queue", "q%d" % (k % 7)])
    time.sleep(0.3)
    print("ready", flush=True)
    while True:
        signal.pause()

main()
