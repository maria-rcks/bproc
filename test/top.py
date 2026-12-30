#!/usr/bin/env python3
"""`top -b` beside the original, both on the same made-up /proc.

usage: unshare -Ur python3 test/top.py BPROC --partial   for ps and top on incomplete files (Python 3.12+)
       top.py BPROC [SEED SECONDS]      as root in a throwaway privileged container

Every number in it is chosen, so all columns and percentages have to be the same to the last character. For a
second frame the files change between the two.
"""
import concurrent.futures, os, random, re, shlex, shutil, subprocess, sys, tempfile, time

def write(root, procs, cpus=4, up=100000.55, mem=None, load="0.10 0.20 0.30 1/82 999", add=(0,) * 10, pid_max=4194304):
    def put(path, text):
        os.makedirs(os.path.dirname(f"{root}/{path}"), exist_ok=True); open(f"{root}/{path}", "w", encoding="latin-1").write(text)
    put("uptime", f"{up:.2f} 300000.00\n"); put("loadavg", load + "\n"); put("sys/kernel/pid_max", f"{pid_max}\n"); put("sys/kernel/osrelease", "7.0.0\n")
    base = [v + a for v, a in zip((1000, 200, 300, 90000, 50, 10, 20, 30, 0, 0), add)]
    put("stat", "cpu  " + " ".join(str(v * cpus) for v in base) + "\n" + "".join(f"cpu{c} " + " ".join(map(str, base)) + "\n" for c in range(cpus)) + "intr 1\nctxt 5\nbtime 1700000000\nprocesses 100\nprocs_running 1\nprocs_blocked 0\n")
    put("cpuinfo", "".join(f"processor\t: {c}\ncpu MHz\t\t: 2000.0\n\n" for c in range(cpus)))
    m = dict(MemTotal=16370288, MemFree=10778400, MemAvailable=15127640, Buffers=100000, Cached=4000000, SwapCached=0, Active=1, Inactive=1, SwapTotal=2097148, SwapFree=2000000, Dirty=0, Shmem=5000, Slab=600001, SReclaimable=600000, SUnreclaim=1); m.update(mem or {})
    put("meminfo", "".join(f"{k + ':':<15} {v:>9} kB\n" for k, v in m.items()))
    for p in procs:
        q = dict(pid=1, comm="x", s="S", ppid=0, pgrp=1, sid=1, ut=0, st=0, cut=0, cst=0, pr=20, ni=0, th=1, start=100, vsz=1000, rss=100, shr=50, text=1, data=10, uid=0, cpu=0, rt=0, pol=0, args=None); q.update(p); n = q["pid"]
        stat = f"{n} ({q['comm']}) {q['s']} {q['ppid']} {q['pgrp']} {q['sid']} 0 -1 4194304 0 0 0 0 {q['ut']} {q['st']} {q['cut']} {q['cst']} {q['pr']} {q['ni']} {q['th']} 0 {q['start']} {q['vsz'] * 1024} {q['rss']} 18446744073709551615 1 1 0 0 0 0 0 0 0 0 0 0 17 {q['cpu']} {q['rt']} {q['pol']} 0 0 0 0 0 0 0 0 0 0 0\n"
        status = f"Name:\tx\nState:\t{q['s']} (x)\nTgid:\t{n}\nNgid:\t0\nPid:\t{n}\nPPid:\t{q['ppid']}\nTracerPid:\t0\nUid:" + f"\t{q['uid']}" * 4 + f"\nGid:\t0\t0\t0\t0\nFDSize:\t64\nGroups:\t\nVmSize:\t{q['vsz']} kB\nVmRSS:\t{q['rss'] * 4} kB\nThreads:\t{q['th']}\nSigQ:\t0/1\nSigPnd:\t0\nShdPnd:\t0\nSigBlk:\t0\nSigIgn:\t0\nSigCgt:\t0\n"
        put(f"{n}/stat", stat); put(f"{n}/status", status); put(f"{n}/statm", f"{q['vsz'] // 4} {q['rss']} {q['shr']} {q['text']} 0 {q['data']} 0\n"); put(f"{n}/cmdline", q["comm"] + "\0-a\0" if q["args"] is None else q["args"]); os.chown(f"{root}/{n}", q["uid"], 0)
    os.path.lexists(f"{root}/self") or os.symlink("1", f"{root}/self")

# In memory a folder lists its files in the order they were made, so both programs see the same one.
BASE = "/tmp/bproc-top"

def ask(program, words, first, later=None, env={}):
    with tempfile.TemporaryDirectory(dir=BASE) as d:
        write(f"{d}/p", **first)
        p = subprocess.Popen(["unshare", "-m", "sh", "-c", f'mount --bind {d}/p /proc; exec {program} "$@"', "top", *words], stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, env={"PATH": "/usr/bin", "HOME": "/root", "BPROC_WHY": "1", **env})
        if later: time.sleep(1); write(f"{d}/p", **later)
        out, err = p.communicate(timeout=30)
    return re.sub(rb"top - \d\d:\d\d:\d\d", b"top - NOW", out), p.returncode, err

P = [dict(pid=1, comm="init"), dict(pid=22, comm="big", vsz=9999999, rss=2499999, shr=1000000), dict(pid=23, comm="big2", vsz=10000000, rss=2500000, shr=249999), dict(pid=24, comm="big3", vsz=99999999, rss=25000000, shr=2500000), dict(pid=25, comm="vb", vsz=17179869184, rss=262144000, shr=26214400), dict(pid=26, comm="huge", vsz=1099511627776, rss=1, shr=0)]
P += [dict(pid=100 + i, comm=f"t{i}", ut=t) for i, t in enumerate([1, 99, 100, 5999, 6000, 359999, 360000, 599999, 600000, 2165999, 2166000, 5999999, 6000000, 34919999, 34920000, 60000000, 129599999, 129600000, 864000000, 8640000000])]
P += [dict(pid=200, comm="rt", pr=-51), dict(pid=201, comm="rt99", pr=-100), dict(pid=202, comm="nice", pr=0, ni=-20), dict(pid=203, comm="nice19", pr=39, ni=19), dict(pid=204, comm="rt98", pr=-99), dict(pid=300, uid=1001, comm="user"), dict(pid=301, uid=54321, comm="nouser"), dict(pid=302, uid=4294967294, comm="n"), dict(pid=4194303, comm="averyverylongna", s="R"), dict(pid=303, comm="kthr", vsz=0, rss=0, shr=0, args="", s="I"),
      dict(pid=313, comm=""), dict(pid=314, comm="  "), dict(pid=315, comm="tail  ", args="tail\0 \0"), dict(pid=304, comm="z", vsz=0, rss=0, shr=0, args="", s="Z"), dict(pid=305, comm="D", s="D"), dict(pid=306, comm="T", s="T"), dict(pid=307, comm="tr", s="t"), dict(pid=308, comm="e\x01\\\t(b) c", args="a\0b c\0\n\x1bd\0\0\0"), dict(pid=309, comm="blank", args="\0\0"), dict(pid=312, comm="\xc3\xa9\xff\x7f", args="\xe6\xbc\xa2 \x7f\t\0\xc3\0"), dict(pid=310, comm="title", args="no end"), dict(pid=311, comm="deep", args="w " * 3000 + "\0")]
USED = [dict(p, ut=p.get("ut", 0) + i * i % 777, st=i % 5, cut=i * 3) for i, p in enumerate(P[:-3])] + [dict(pid=400, comm="new", ut=33, start=9999999), dict(pid=300, comm="again", ut=7, start=10000000)]
FIRST, LATER = dict(procs=P), dict(procs=USED, up=100002.55, add=(17, 3, 9, 60, 5, 1, 2, 3, 4, 1))
OPTIONS = [[], ["-c"], ["-c", "-w"], ["-w", "512"], ["-c", "-w", "100"], ["-i"], ["-S"], ["-1"], ["-1", "-w"], ["-1w"], ["-s"], ["-p", "1"], ["-p1,22,", "-p", "300"], ["-p999"], ["-p4194303,1"], ["-u", "root"], ["-u!root"], ["-u", "averylongusername"], ["-U", "1001"], ["-U", "!0"], ["-u", "54321"], ["-ccS"], ["--pid=1"], ["--width=90"], ["--width", "90"]]
OPTIONS += [["-e", u] for u in "kmgtp"] + [["-E", u] for u in "kmgtpe"] + [["-o", s + f] for f in ("PID", "PPID", "UID", "USER", "PR", "NI", "P", "nTH", "VIRT", "RES", "SHR", "CODE", "DATA", "S", "%CPU", "%MEM", "TIME", "TIME+", "COMMAND", "PGRP", "SID") for s in ("", "+", "-")] + [["-w", str(w)] for w in [*range(3, 14), *range(20, 24), *range(26, 34), *range(37, 70), *range(70, 92)]]
BAD = [["-u", "010"], ["-U", "010"], ["-u", "!010"], ["-u", "00"], ["-u", "0x0"], ["-n0"], ["-n-1"], ["-nx"], ["-ox"], ["-o", "pid"], ["-px"], ["-p-1"], ["-p0"], ["-w2"], ["-w513"], ["-wx"], ["-d", "-1"], ["-dx"], ["-ex"], ["-Ek", "-e", "e"], ["-unosuch"], ["-p1", "-u0"], ["-u0", "-U0"], ["x"], ["-x"], ["--nosuch"], ["-h"], ["-V"], ["-O"], ["-u"], ["-n"], ["-u", ""], ["-H"]]
SYSTEMS = [dict(procs=P[:3], cpus=1), dict(procs=P[:3], cpus=3), dict(procs=P[:3], cpus=12), dict(procs=P[:3], pid_max=32768, up=59.2), dict(procs=P[:3], pid_max=99999, up=3600), dict(procs=P[:3], pid_max=100000, up=7199.99), dict(procs=P[:3], up=9000000, load="1000.10 20.20 0.30 1/82 999", mem=dict(MemTotal=2113929216, MemFree=2000000000, MemAvailable=2050000000)), dict(procs=P[:3], mem=dict(SwapTotal=0, SwapFree=0)), dict(procs=P[:1])]

def partial(binary):
    """Both programs see only the fixture, with no fallback in bproc's root."""
    from pathlib import Path
    os.unshare(os.CLONE_NEWNS)
    subprocess.run(["mount", "--make-rprivate", "/"], check=True)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        proc = root / "proc"
        write(proc, [dict(pid=1, comm="base"), dict(pid=20, comm="first", rss=203),
                     dict(pid=25, comm="testjob", ppid=1), dict(pid=30, comm="last", rss=61)])
        (proc / "25/comm").write_text("testjob\n")
        (root / "etc").mkdir()
        (root / "etc/passwd").write_text("root:x:0:0::/:/bin/sh\nlongownername:x:1234:0::/:/bin/sh\n")
        (root / "etc/nsswitch.conf").write_text("passwd: files\ngroup: files\n")
        # Give procps the same synthetic owners and hide any host name service cache.
        (root / "run").mkdir()
        for directory in ("run", "etc"):
            subprocess.run(["mount", "-n", "--bind", root / directory, "/" + directory], check=True)
        for name in ("ps", "top"):
            shutil.copy(binary, root / name)
        subprocess.run(["mount", "--bind", proc, "/proc"], check=True)
        def run(cmd, ours, native_only=True):
            # Both tools run as PID 1 so a full scan needs no extra entry for the reader.
            tool, *args = shlex.split(cmd)
            start = ["/usr/bin/unshare", "-pf"]
            start += ["-R", root, "/" + tool] if ours else ["/usr/bin/" + tool]
            p = subprocess.run([*start, *args], stdin=subprocess.DEVNULL, capture_output=True, timeout=5,
                               env=dict(LC_ALL="C", HOME="/root", BPROC_WHY="1", BPROC_NATIVE_ONLY="1" if native_only else "0"))
            return p.returncode, re.sub(rb"top - \d\d:\d\d:\d\d", b"top - NOW", p.stdout), p.stderr
        count = 0
        # Full-width fields leave only the literal space between the AIX directives.
        write(proc, [dict(pid=3456789, comm="a (b) long name here", ppid=2345678,
                          args="myapp\0--full\0" + "0123456789" * 12 + "\0"),
                     dict(pid=42, comm="kworker", args=""), dict(pid=43, comm="gone", s="Z", args="")])
        # Only the effective UID changes. The directory owner and real UID remain zero.
        for pid, uid in [(3456789, 1234), (42, 54321), (43, 1000000001)]:
            status = proc / str(pid) / "status"
            status.write_text(status.read_text().replace("Uid:\t0\t0\t", f"Uid:\t0\t{uid}\t"))
        # Match the boot time ps can compute from CLOCK_BOOTTIME when rendering START.
        boot = int(time.time() - time.clock_gettime(time.CLOCK_BOOTTIME))
        stat = proc / "stat"
        stat.write_text(re.sub(r"btime \d+", f"btime {boot}", stat.read_text()))
        for pid, locked in [(3456789, 8), (43, 0)]:
            status = proc / str(pid) / "status"
            text = status.read_text().replace("VmRSS:", f"VmLck:\t {locked} kB\nVmRSS:")
            status.write_text(text.replace("SigBlk:\t0", "SigBlk:\t0000000000004000"))
        status = proc / "42/status"
        status.write_text("".join(line for line in status.read_text().splitlines(True)
                                  if not line.startswith(("VmRSS:", "Gid:", "Sig"))))
        for cmd in ["ps aux", "ps aux --sort=pid", "ps -p 43,3456789 -o pid,stat,rss,blocked --sort=pid",
                    "ps -o %p", "ps -p 25 -o %p", "ps -p 3456789 -o %p",
                    "ps -p 20,25 -o %p", "ps -p 25,20 -o %p", "ps -q 25,20,25 -o %p",
                    "ps -p 99 -o %p", "ps -p 99 --no-headers -o %p",
                    "ps -o %p -p 25 --no-headers", "ps -eo %p", "ps -e -o %p --sort=pid",
                    "ps -o %U", "ps -eo %U --sort=user,pid", "ps -e n --sort=uid,pid -o %U",
                    "ps -p 3456789 --cols 5 -o %U", "ps -q 42,25,42 --no-headers -o %U",
                    "ps -p 43 n -o %U", "ps -p 43 -ww -o %U", "ps -u 1234 -o %U",
                    "ps -p 99 -o %U", "ps -p 99 --no-headers -o %U",
                    'ps -o "%U %c"', 'ps -eo "%U %c" --sort=user,pid',
                    'ps -p 3456789 --cols 5 -o "%U %c"', 'ps -q 42,25,42 --no-headers -o "%U %c"',
                    'ps -p 43 n -o "%U %c"', 'ps -p 99 -o "%U %c"',
                    'ps -o "%U %a"', 'ps -eo "%U %a" --sort=user,pid',
                    'ps -p 3456789 --cols 5 -o "%U %a"', 'ps -q 42,25,42 --no-headers -o "%U %a"',
                    'ps -p 43 n -o "%U %a"', 'ps -p 99 -o "%U %a"',
                    'ps -o "%p %U"', 'ps -eo "%p %U" --sort=user,pid', 'ps -e n --sort=uid,pid -o "%p %U"',
                    'ps -p 3456789 --cols 5 -o "%p %U"', 'ps -q 42,25,42 --no-headers -o "%p %U"',
                    'ps -p 43 n --no-headers -o "%p %U"', 'ps -p 43 -ww -o "%p %U"', 'ps -u 1234 -o "%p %U"',
                    'ps -p 99 -o "%p %U"', 'ps -p 99 --no-headers -o "%p %U"',
                    'ps -o "%p %U %c"', 'ps -eo "%p %U %c" --sort=user,pid',
                    'ps -eo "%p %U %c"', 'ps -eo "%p %U %a" --sort=pid',
                    'ps -p 3456789 --cols 5 -o "%p %U %c"', 'ps -p 3456789 -ww -o "%p %U %a"',
                    'ps -q 42,25,42 --no-headers -o "%p %U %a"', 'ps -p 99 -o "%p %U %c"',
                    'ps -p 43 n -o "%p %U %c"', 'ps -p 25 n -o "%p %U %a"',
                    'ps -o "%p %P"', 'ps -p 25 -o "%p %P"', 'ps -p 3456789 -o "%p %P"',
                    'ps -p 20,25 -o "%p %P"', 'ps -q 25,20,25 -o "%p %P"',
                    'ps -p 99 -o "%p %P"', 'ps --no-headers -p 25 -o "%p %P"',
                    'ps -eo "%p %P" --sort=pid', "ps -p 25 -o %cpu",
                    "ps -o %c", "ps -p 25 -o %c --no-headers", "ps -p 3456789 -o %c --cols 5",
                    "ps -p 3456789 -ww -o %c", "ps -p 99 -o %c", 'ps -o "%p %c"',
                    'ps -p 3456789 --cols 12 -o "%p %c"', 'ps -p 25 --no-headers -o "%p %c"',
                    'ps -p 20,25 -o "%p %c"', 'ps -q 25,20,25 -o "%p %c"',
                    'ps -eo "%p %c" --sort=pid', 'ps -p 99 -o "%p %c"',
                    "ps -eo %a --sort=pid", "ps -p 3456789 -ww -o %a", "ps -p 3456789 --cols 5 -o %a",
                    "ps -p 99 -o %a", "ps -p 25 --no-headers -o %a",
                    'ps -eo "%p %a"', 'ps -eo "%p %a" --sort=pid', 'ps -p 3456789 -ww -o "%p %a"',
                    'ps -p 3456789 --cols 5 -o "%p %a"', 'ps -p 99 -o "%p %a"',
                    'ps -p 25 --no-headers -o "%p %a"',
                    'ps -eo "%P %a"', 'ps -eo "%P %a" --sort=ppid,pid',
                    'ps --ppid 2345678 -ww -o "%P %a"', 'ps -p 99 -o "%P %a"',
                    'ps -p 43 --no-headers --cols 5 -o "%P %a"',
                    'ps -eo "%p %P %a"', 'ps -eo "%p %P %a" --sort=ppid,pid',
                    'ps --ppid 2345678 -ww -o "%p %P %a"', 'ps -p 99 -o "%p %P %a"',
                    'ps -p 43 --no-headers --cols 5 -o "%p %P %a"',
                    'ps -eo "%P %c"', 'ps -eo "%P %c" --sort=ppid,pid',
                    'ps --ppid 2345678 --no-headers --cols 5 -o "%P %c"',
                    'ps --ppid 1 -o "%P %c"', 'ps --ppid 99 -o "%P %c"',
                    'ps -eo "%p %P %c"', 'ps -eo "%p %P %c" --sort=pid',
                    'ps --no-headers -p 3456789 --cols 10 -o "%p %P %c"',
                    'ps --ppid 1 -o "%p %P %c"', 'ps -p 20,25 -o "%p %P %c"',
                    'ps -q 25,20,25 -o "%p %P %c"', 'ps -p 99 -o "%p %P %c"']:
            expected, actual = run(cmd, False), run(cmd, True)
            if expected != actual or actual[2]:
                raise AssertionError((cmd, expected, actual))
            count += 1
        for fmt in ["%U=OWNER", "%U -o pid", "pid -o %U", "%p,%c", "%p=ID", "%p -o comm", "comm -o %p", "%p -o %p",
                    '"%U  %c"', '"%U%c"', '"%U,%a"', '"%U  %a"', '"%U %c" -o pid', 'pid -o "%U %a"',
                    '"%p  %U"', '"%p%U"', '"%p,%U"', '"%p %U" -o comm', 'pid -o "%p %U"',
                    '"%p  %U %c"', '"%p,%U,%a"', '"%p %U%a"', '"%p %U %c" -o pid', 'pid -o "%p %U %a"',
                    "%P=ID", "%P,%p", "%P -o %p", "comm -o %P", "%p -o %P",
                    '"%p %P" -o comm', 'comm -o "%p %P"', '"%p  %P"', '"%p%P"',
                    '"%p  %c"', '"%p%c"', '"%p:%c"', '%p -o %c', 'pid -o %c',
                    '%c -o pid', '"%p %c" -o comm', 'comm -o "%p %c"',
                    '"%p  %a"', '"%p%a"', '%p,%a', '%p -o %a', '%a -o pid',
                    '"%p %a" -o comm', 'pid -o "%p %a"', '%a=ARGS',
                    '"%P  %a"', '"%P%a"', '"%P %a" -o pid', 'pid -o "%P %a"',
                    '"%p %P  %a"', '"%p,%P,%a"', '"%p %P %a" -o comm', 'pid -o "%p %P %a"',
                    '"%P  %c"', '"%P%c"', '"%P:%c"', '%P -o %c', '"%P %c" -o pid',
                    '"%p %P  %c"', '"%p,%P,%c"', '"%p %P%c"', '"%p %P %c" -o pid',
                    'comm -o "%p %P %c"', '%t=AGE', '%t -o args', 'pid -o %t',
                    '"%t  %c"', '"%t%c"', '"%t,%a"', '"%t  %a"', 'pid -o "%t %c"', '"%t %a" -o pid',
                    '"%p  %t"', '"%p%t"', '"%p %t" -o comm', '"%p %t%c"', '"%p %t  %c"',
                    'pid -o "%p %t %c"', '"%p %t %c" -o args',
                    '"%P  %t"', '"%P%t"', '"%P,%t"', '"%P %t%c"', '"%P %t  %a"',
                    '"%P %t" -o comm', 'pid -o "%P %t %c"', '"%P %t %a" -o pid',
                    '"%p,%P %t"', '"%p %P  %t"', '"%p %P%t"', '"%p %P %t=AGE"',
                    '"%p %P %t" -o comm', 'pid -o "%p %P %t"',
                    '"%p %P  %t %a"', '"%p %P %t%c"', '"%p %P %t %c" -o args', 'pid -o "%p %P %t %a"',
                    '"%p  %t %a"', '"%p %t%a"', '"%p %t %a" -o comm', 'pid -o "%p %t %a"']:
            code, out, err = run("ps -p 25 -o " + fmt, True, native_only=False)
            if code != 127 or out or b"to the original" not in err:
                raise AssertionError((fmt, code, out, err))
        # An uncertain owner must hand off before even the header reaches stdout.
        nss = root / "etc/nsswitch.conf"
        saved = nss.read_bytes()
        nss.write_text("passwd: external files\n")
        for cmd in ["ps -eo %U", 'ps -eo "%p %U"']:
            code, out, err = run(cmd, True, native_only=False)
            if code != 127 or out or b"to the original" not in err:
                raise AssertionError(("uncertain owner", cmd, code, out, err))
        nss.write_bytes(saved)
        # Both tools read CLOCK_BOOTTIME, independent of the fixture's uptime file.
        # Give one job a later start so --sort=etime has distinct values to order.
        recent = max(2, int(time.clock_gettime(time.CLOCK_BOOTTIME)) - 20)
        write(proc, [dict(pid=42, ppid=41, comm="kworker", args="", start=recent * 100)])
        (proc / "42/cmdline").unlink()
        for cmd in ["ps -p 25 -o %t", "ps -p 42 --no-headers --cols 5 -o %t", "ps -p 99 -o %t",
                    'ps -eo "%t %c"', 'ps -eo "%t %c" --sort=etime,pid',
                    'ps -p 3456789 --cols 5 -o "%t %c"', 'ps -p 99 -o "%t %c"',
                    'ps -q 42,25,42 --no-headers -o "%t %c"',
                    'ps -eo "%t %a"', 'ps -eo "%t %a" --sort=etime,pid',
                    'ps -p 3456789 --cols 5 -o "%t %a"', 'ps -p 99 -o "%t %a"',
                    'ps -q 42,25,42 --no-headers -o "%t %a"',
                    'ps -eo "%p %t"', 'ps -eo "%p %t" --sort=etime,pid',
                    'ps -p 3456789 --cols 5 -o "%p %t"', 'ps -p 99 -o "%p %t"',
                    'ps -q 42,25,42 --no-headers -o "%p %t"',
                    'ps -eo "%p %t %c"', 'ps -eo "%p %t %c" --sort=etime,pid',
                    'ps -p 3456789 --cols 5 -o "%p %t %c"', 'ps -p 99 -o "%p %t %c"',
                    'ps -q 42,25,42 --no-headers -o "%p %t %c"',
                    'ps -eo "%p %t %a"', 'ps -eo "%p %t %a" --sort=etime,pid',
                    'ps -p 3456789 --cols 5 -o "%p %t %a"', 'ps -p 43 --no-headers -o "%p %t %a"',
                    'ps -p 99 -o "%p %t %a"',
                    'ps -eo "%P %t"', 'ps -eo "%P %t" --sort=etime,ppid,pid',
                    'ps -p 3456789 --cols 5 -o "%P %t"', 'ps -p 99 -o "%P %t"',
                    'ps -q 42,25,42 --no-headers -o "%P %t"',
                    'ps -eo "%P %t %c"', 'ps -eo "%P %t %c" --sort=etime,ppid,pid',
                    'ps -p 3456789 --cols 5 -o "%P %t %c"', 'ps -p 99 -o "%P %t %c"',
                    'ps -q 42,25,42 --no-headers -o "%P %t %c"',
                    'ps -eo "%P %t %a"', 'ps -eo "%P %t %a" --sort=etime,ppid,pid',
                    'ps -p 3456789 --cols 5 -o "%P %t %a"', 'ps -p 99 -o "%P %t %a"',
                    'ps -q 42,25,42 --no-headers -o "%P %t %a"',
                    'ps -eo "%p %P %t"', 'ps -eo "%p %P %t" --sort=etime,ppid,pid',
                    'ps -p 3456789 --cols 5 -o "%p %P %t"', 'ps -p 99 -o "%p %P %t"',
                    'ps -q 42,25,42 --no-headers -o "%p %P %t"',
                    'ps -eo "%p %P %t %c"', 'ps -eo "%p %P %t %c" --sort=etime,ppid,pid',
                    'ps -p 3456789 --cols 5 -o "%p %P %t %c"', 'ps -p 99 -o "%p %P %t %c"',
                    'ps -q 42,25,42 --no-headers -o "%p %P %t %c"',
                    'ps -eo "%p %P %t %a"', 'ps -eo "%p %P %t %a" --sort=etime,ppid,pid',
                    'ps -p 3456789 --cols 5 -o "%p %P %t %a"', 'ps -p 99 -o "%p %P %t %a"',
                    'ps -q 42,25,42 --no-headers -o "%p %P %t %a"']:
            recent_id = b"42" if "%p" in cmd else b"41"
            results = []
            for ours in (False, True):
                before = int(time.clock_gettime(time.CLOCK_BOOTTIME))
                code, out, err = run(cmd, ours)
                after = int(time.clock_gettime(time.CLOCK_BOOTTIME))
                # Check the exact padded field before comparing the rest across clock ticks.
                offset = 8 * (cmd.count("%p") + cmd.count("%P"))
                lines = out.splitlines(keepends=True)
                for i in range(int("--no-headers" not in cmd), len(lines)):
                    line = lines[i]
                    is_recent = line[:7].strip() == recent_id if offset else b"kworker" in line or "-p 42" in cmd
                    start = recent if is_recent else 1
                    for now in range(before, after + 1):
                        days, rem = divmod(max(0, now - start), 86400)
                        hours, rem = divmod(rem, 3600)
                        stamp = (f"{days}-" if days else "") + (f"{hours:02}:" if days or hours else "")
                        field = (stamp + f"{rem // 60:02}:{rem % 60:02}").rjust(11).encode()
                        if line.startswith(field, offset):
                            lines[i] = line[:offset] + line[offset + len(field):]
                            break
                    else:
                        raise AssertionError((cmd, line, before, after))
                results.append((code, lines, err))
            if results[0] != results[1] or results[1][2]:
                raise AssertionError((cmd, results))
            count += 1
        for pid in (3456789, 42, 43):
            shutil.rmtree(proc / str(pid))
        # The recorded parent can outlive its directory. Then reparent the same task.
        for parent in (3456789, 20, 0, 1):
            write(proc, [dict(pid=25, comm="testjob", ppid=parent)])
            cmds = ["ps -p 25 -o %P"]
            if parent == 3456789:
                cmds += ["ps -o %P", "ps -p 20,25 -o %P", "ps -q 25,20,25 -o %P",
                         "ps -eo %P --sort=pid", "ps -o %P -p 25 --no-headers",
                         "ps -p 99 -o %P", "ps -p 99 --no-headers -o %P"]
            for cmd in cmds:
                expected, actual = run(cmd, False), run(cmd, True)
                if expected != actual or actual[2]:
                    raise AssertionError((parent, cmd, expected, actual))
                count += 1
        stat = proc / "stat"
        stat.write_text(re.sub(r"btime \d+", f"btime {boot}", stat.read_text()))
        # Keep directory and status owners consistent. A readable stat still supplies DRS
        # and the command name after status and then cmdline disappear.
        status = proc / "25/status"
        cmdline = proc / "25/cmdline"
        saved_status, saved_args = status.read_bytes(), cmdline.read_bytes()
        for change in ["intact", "empty status", "missing status", "missing status and cmdline"]:
            if change == "empty status":
                status.write_bytes(b"")
            elif change == "missing status":
                status.unlink()
            elif change == "missing status and cmdline":
                cmdline.unlink()
            for cmd in ["ps aux", "ps aux --sort=pid", "ps -ef", "ps -q 25 -o pid,vsz",
                        "ps -p 25 -o pid,user,uid,ppid,stat,vsz,rss,sz,drs,comm,args",
                        "ps -e -o pid,vsz", "ps -e -o pid,sz --sort=sz", "ps aux --sort=vsz"]:
                expected, actual = run(cmd, False), run(cmd, True)
                if expected != actual or actual[2]:
                    raise AssertionError((change, cmd, expected, actual))
                count += 1
        status.write_bytes(saved_status)
        cmdline.write_bytes(saved_args)
        # Give the surrounding rows distinct values so reusing status would be visible.
        for pid in (1, 20, 25, 30):
            status = proc / str(pid) / "status"
            text = status.read_text()
            if pid == 20:
                text = text.replace("Uid:" + "\t0" * 4, "Uid:" + "\t44" * 4)
                text = text.replace("SigBlk:\t0", "SigBlk:\t1")
            if pid == 30:
                text = text.replace("SigIgn:\t0", "SigIgn:\t1")
            status.write_text(re.sub(r"(SigPnd|ShdPnd|SigBlk|SigIgn|SigCgt):\t([01])\n",
                                     lambda m: m[1] + ":\t" + m[2].zfill(16) + "\n", text))
        status = proc / "25/status"
        saved = status.read_bytes()
        for change in ["intact", "empty status", "missing status"]:
            if change == "empty status":
                status.write_bytes(b"")
            elif change == "missing status":
                status.unlink()
            for cmd in ["ps -p 25 -o pid,args", "ps -q 25 -o pid,comm",
                        "ps -q 20,25 -o pid,ppid,stat,uid,ruid,rss,blocked,pending,ignored,caught,comm,args",
                        "ps -p 20,25 -o pid,stat,comm,rss,args --sort=pid",
                        "ps -e -o pid,stat,comm", "ps -e -o pid,blocked,pending,ignored,caught",
                        "ps -e -o pid,stat,comm,rss,blocked,pending,ignored,caught --sort=pid"]:
                expected, actual = run(cmd, False), run(cmd, True)
                if expected != actual or actual[2]:
                    raise AssertionError((change, cmd, expected, actual))
                count += 1
        # With neither status nor stat left, a directory alone must not produce a row.
        stat = proc / "25/stat"
        stat.rename(proc / "saved-stat")
        cmd = "ps -e -o pid,blocked"
        expected, actual = run(cmd, False), run(cmd, True)
        if expected != actual or actual[2] or b" 25 " in actual[1]:
            raise AssertionError(("missing stat and status", cmd, expected, actual))
        count += 1
        (proc / "saved-stat").rename(stat)
        status.write_bytes(saved)
        for change in ["intact", "statm", "cmdline", "comm", "empty stat", "stat", "gone"]:
            path = proc / "25" / change.removeprefix("empty ")
            if change not in ("intact", "gone"):
                saved = path.read_bytes()
            if change == "gone":
                shutil.rmtree(path.parent)
            elif change == "empty stat":
                path.write_bytes(b"")
            elif change != "intact":
                path.unlink()
            for cmd in ["ps -p 25 -o pid,args", "ps -q 25 -o pid,comm", "top -bn1 -p 25 -c"]:
                expected, actual = run(cmd, False), run(cmd, True)
                if expected != actual or actual[2]:
                    raise AssertionError((change, cmd, expected, actual))
                count += 1
            if change not in ("intact", "gone"):
                path.write_bytes(saved)
        # stat and status can sample different sizes. Reverse their order and omit
        # VmSize on an exiting task whose status still supplies its other fields.
        write(proc, [dict(pid=20, comm="first", vsz=2048, rss=203),
                     dict(pid=25, comm="testjob", vsz=4096, ppid=1),
                     dict(pid=30, comm="last", vsz=8192, rss=61)])
        stat = proc / "stat"
        stat.write_text(re.sub(r"btime \d+", f"btime {boot}", stat.read_text()))
        for pid, size in [(20, 8192), (25, 2048), (30, None)]:
            status = proc / str(pid) / "status"
            value = f"VmSize:\t{size} kB\n" if size else ""
            text = re.sub(r"VmSize:.*\n", value, status.read_text())
            status.write_text(text.replace("VmRSS:", "VmLck:\t8 kB\nVmRSS:"))
        for cmd in ["ps aux", "ps aux --sort=vsz", "ps -eo pid,vsz,sz,rss,drs --sort=sz",
                    "ps -eo pid,drs,vsz,sz --sort=pid", "ps -p 25 -o pid,vsz,sz,drs,rss,args",
                    "ps -p 30 -o pid,vsz,sz,drs,rss,args", "ps -eo pid,drs",
                    "ps -q 30,20 -o pid,sz,vsz", "ps -eo pid,vsz --sort=-vsz", "ps -ef"]:
            expected, actual = run(cmd, False), run(cmd, True)
            if expected != actual or actual[2]:
                raise AssertionError((cmd, expected, actual))
            count += 1
        # Both aliases sort by raw stat vsize, even when the printed sizes disagree.
        # pid, stat size in KiB, code bytes, VmSize, VmData, VmStk, statm data pages
        samples = [(1, 1000, 0, 1000, 88, 8, 32),
                   (20, 2048, 1048576, 8192, 40, 16, 13),
                   (25, 4096, 3670016, 2048, 20, 128, 11),
                   (30, 8192, 8388609, 4096, 20, 8, 14),
                   (35, 1024, 1, 16384, 40, 16, 12),
                   (40, 1024, 1023, 1024, 60, 4, 10),
                   (45, 1024, -1024, 512, 40, 16, 10)]
        write(proc, [dict(pid=pid, comm=f"job{pid}", vsz=vsz, data=data)
                     for pid, vsz, _, _, _, _, data in samples])
        for pid, _, code, vm, data, stack, _ in samples:
            statm = proc / str(pid) / "statm"
            statm.write_text(str(2000 - pid) + " " + statm.read_text().split(" ", 1)[1])
            stat = proc / str(pid) / "stat"
            fields = stat.read_text().split()
            # Separate one byte from a tie, with no change to the whole KiB.
            if pid == 35:
                fields[22] = str(int(fields[22]) + 1)
            fields[25:27] = ["4096", str(4096 + code)]
            stat.write_text(" ".join(fields) + "\n")
            status = proc / str(pid) / "status"
            memory = f"VmSize:\t{vm} kB\nVmData:\t{data} kB\nVmStk:\t{stack} kB\n"
            status.write_text(re.sub(r"VmSize:.*\n", memory, status.read_text()))
        for cmd in ["ps -eo pid --sort=drs", "ps -eo pid,comm --sort=-dsiz",
                    "ps -eo pid,vsz,drs,dsiz,trs,size --sort=drs,pid",
                    "ps -eo pid,dsiz --sort=-drs,-pid", "ps -eo pid,drs --sort=dsiz,-pid",
                    "ps -p 20,25,30,35,40,45 -o pid,drs --sort=-dsiz,pid",
                    "ps -eo pid,dsiz,drs --sort=drs,vsz", "ps -eo pid,drs --sort=pid"]:
            expected, actual = run(cmd, False), run(cmd, True)
            if expected != actual or actual[2]:
                raise AssertionError((cmd, expected, actual))
            count += 1
        # Vary the code addresses independently of the span and the total size.
        for pid, start, end in [(1, 8192, 9215), (20, 4096, 8192), (25, 2048, 8192),
                                (30, 12288, 11264), (35, 4096, 4097), (40, 8192, 8192),
                                (45, 16384, 18432)]:
            stat = proc / str(pid) / "stat"
            fields = stat.read_text().split()
            fields[25:27] = [str(start), str(end)]
            stat.write_text(" ".join(fields) + "\n")
            status = proc / str(pid) / "status"
            status.write_text(status.read_text().replace("VmStk:", f"VmExe:\t{pid * 4} kB\nVmStk:"))
            statm = proc / str(pid) / "statm"
            fields = statm.read_text().split()
            fields[3] = str(50 - pid)
            statm.write_text(" ".join(fields) + "\n")
        commands = ["ps -eo pid,trs,trss,tsiz,drs,vsz --sort=pid"]
        for alias in ("trs", "trss", "tsiz"):
            commands.extend([f"ps -eo pid --sort={alias}", f"ps -eo pid,{alias} --sort=-{alias}",
                             f"ps -eo pid,trs,trss,tsiz --sort=+{alias},pid",
                             f"ps -p 20,25,30,35,40,45 -o pid,{alias},vsz --sort=-{alias},-pid"])
        for cmd in commands:
            expected, actual = run(cmd, False), run(cmd, True)
            if expected != actual or actual[2]:
                raise AssertionError((cmd, expected, actual))
            count += 1
        # The command input and the formatted row have separate 128 KiB limits.
        # Put a separator on either side of the output boundary as well as at EOF.
        limit = 131072
        tails = [b"", b"\0", b"\0\0", b"\0job\0", b"job\0\0end\0\0",
                 b"x" * 130900, b"x" * (limit - 2) + b"\0tail",
                 b"x" * (limit - 1) + b"\0", b"x" * limit + b"tail",
                 b"\0" * limit + b"hidden"]
        tails += [b"job\0" + b"x" * (limit - prefix - 4 + offset) + b"\0end\0"
                  for prefix in (8, 52, 67) for offset in (-1, 0, 1)]
        write(proc, [dict(pid=100 + i, comm="job", args=data.decode("ascii"))
                     for i, data in enumerate(tails)])
        stat = proc / "stat"
        stat.write_text(re.sub(r"btime \d+", f"btime {boot}", stat.read_text()))
        # An open failure and a read failure both leave the task name available.
        (proc / "20/cmdline").unlink()
        (proc / "25/cmdline").unlink()
        (proc / "25/cmdline").mkdir()
        for cmd in ["ps -ef", "ps aux", "ps -ef --cols 88", "ps -eo pid,args --sort=pid",
                    "ps -eo args=", "ps -p 106 -o args=", "ps -p 25 -o pid,args"]:
            expected, actual = run(cmd, False), run(cmd, True)
            if expected != actual or actual[2]:
                raise AssertionError((cmd, expected[0], actual[0], expected[2], actual[2],
                                      [(len(a), a[-16:], len(b), b[-16:]) for a, b in
                                       zip(expected[1].splitlines(), actual[1].splitlines()) if a != b]))
            count += 1
        print(f"{count} partial /proc comparisons matched without handover")


def main():
    if sys.argv[2:] == ["--partial"]:
        return partial(sys.argv[1])
    if not os.path.ismount(BASE): os.makedirs(BASE, exist_ok=True); subprocess.run(["mount", "-t", "tmpfs", "top", BASE], check=True)
    ours = tempfile.mkdtemp() + "/top"; os.symlink(os.path.abspath(sys.argv[1]), ours); count = dict(same=0, handed=0, different=0)
    def one(case):
        words, first, later, env = case; words = ["-b", *([] if words[:1] and re.match("-(n|h$|V$|O$)", words[0]) else ["-n2", "-d2"] if later else ["-n1"]), *words]
        for _ in range(3 if later else 1):
            a, b = ask("/usr/bin/top", words, first, later, env), ask(ours, words, first, later, env)
            if a[:2] == b[:2]: break
        return words, env, a, b
    def tell(results):
        for words, env, a, b in results:
            kind = "handed" if b"to the original" in b[2] else "same" if a[:2] == b[:2] else "different"; count[kind] += 1
            if kind == "different" and count[kind] <= 12:
                print("different: top", *words, env or "", "  exit", a[1], b[1], b[2][-200:].decode(errors="replace"))
                x, y = a[0].decode(errors="replace").split("\n"), b[0].decode(errors="replace").split("\n")
                if len(x) == len(y) and sorted(x) == sorted(y): print("   only the order:", [l.split()[0] for l in x if l][:60], "\n   ", [l.split()[0] for l in y if l][:60], "\n   ", [l.split()[8] for l in x if len(l.split()) > 10][:60])
                for l, m in [(l, m) for l, m in zip(x + [""] * len(y), y + [""] * len(x)) if l != m][:4]: print(f"   {l[:150]!r}\n   {m[:150]!r}")
    plain = lambda d: dict(d, procs=[p for p in d["procs"] if p["pid"] != 312]); C8 = dict(LC_ALL="C.UTF-8")
    ties = [([], dict(procs=[dict(pid=i, th=9) for i in range(1, 60)], cpus=9, up=up), dict(procs=[dict(pid=i, th=9, ut=k) for i, k in enumerate([0] + [k for k in range(1, 9000) if k * 1000 % s * 2 == s][:58], 1)], cpus=9, up=up + s / 100), {}) for up in (3, 777, 100000.55) for s in (160, 240, 360, 560)]
    cases = ties + [(o, plain(s), l and plain(l), e) for e in (C8, dict(LANG="en_US.UTF-8")) for o in ([], ["-c", "-w"], ["-o", "COMMAND"], ["-o", "USER"], ["-p1"]) for s, l in ((FIRST, None), (FIRST, LATER))] + [(o, FIRST, None, C8) for o in ([], ["-c"])] + [([], dict(procs=[dict(pid=i, comm=f"p{i}", ut=i) for i in range(1, 700)]), dict(procs=[dict(pid=i, comm=f"p{i}", ut=i + i % 9) for i in range(1, 700)], up=100003.55), {})] + [([], dict(FIRST, cpus=n), dict(LATER, cpus=n), {}) for n in (1, 2, 3)] + [(o, FIRST, None, {}) for o in OPTIONS + BAD] + [(o, FIRST, LATER, {}) for o in OPTIONS[:-90]] + [(o, s, None, {}) for s in SYSTEMS for o in ([], ["-1"], ["-1", "-w"], ["-Ek"], ["-w200"])] + [([], FIRST, None, dict(COLUMNS="70", LINES="12")), (["-w"], FIRST, None, dict(COLUMNS="70")), (["-w", "90"], FIRST, None, dict(COLUMNS="70")), ([], FIRST, None, dict(LIBPROC_HIDE_KERNEL="1"))]
    with concurrent.futures.ThreadPoolExecutor(12) as pool:
        tell(pool.map(one, cases))
        if len(sys.argv) > 3:
            r = random.Random(int(sys.argv[2])); end = time.time() + float(sys.argv[3]); size = lambda top: int(10 ** r.uniform(0, top))
            def chance():
                procs = [dict(pid=pid, comm=r.choice(["a", "bb", "Zed", "", "q ", "_u", "long name here", "x" * 15]), s=r.choice("SSSSRDITtZ"), ut=size(8), st=size(5), cut=size(6), pr=r.choice([20, 20, 0, 39, -2, -51, -100]), ni=r.randint(-20, 19), vsz=size(11), rss=size(8), shr=size(7), uid=r.choice([0, 0, 1, 33, 1001, 7777]), th=r.randint(1, 99), cpu=r.randint(0, 63), start=size(6)) for pid in [1] + sorted(r.sample(range(2, 40000), r.randint(0, 60)))]
                total = size(9) + 5000; free = r.randint(0, total); avail = r.randint(free, total); swap = size(8); first = dict(procs=procs, cpus=r.choice([1, 2, 4, 7]), up=size(7) + r.randint(0, 99) / 100, mem=dict(MemTotal=total, MemFree=free, MemAvailable=avail, Buffers=size(6), Cached=size(7), SReclaimable=size(6), SwapTotal=swap, SwapFree=r.randint(0, swap)))
                later = r.random() < .6 and dict(first, procs=[dict(p, ut=p["ut"] + r.choice([0, 0, 1, size(3)]), st=p["st"] + r.choice([0, 1, 5])) for p in procs], up=first["up"] + r.uniform(1, 9), add=[r.choice([0, size(3)]) for _ in range(10)])
                return sum(r.sample(OPTIONS[:-90] + [[]] * 40, 1), []), first, later or None, {}
            while time.time() < end: tell(pool.map(one, [chance() for _ in range(48)]))
    print(f"{count['same']} same, {count['handed']} handed, {count['different']} different"); return count["different"] > 0

if __name__ == "__main__": sys.exit(main())
