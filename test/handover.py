#!/usr/bin/env python3
"""Every way to the original, and none that goes in circles.   usage: handover.py BPROC, as root in a throwaway container

The call is always `ps --version`, which bproc doesn't answer. What stands in the original's place changes.
"""
import ctypes, os, resource, shutil, subprocess, sys

ours = "/opt/handover/bproc"; os.makedirs("/opt/handover/bin", exist_ok=True); shutil.copy(sys.argv[1], ours); os.chmod(ours, 0o755)
for t in ("ps", "kill"):
    if os.path.lexists(f"/opt/handover/bin/{t}"): os.unlink(f"/opt/handover/bin/{t}")
    os.symlink(ours, f"/opt/handover/bin/{t}")
os.makedirs("/opt/handover/home/bin", exist_ok=True)
for t in ("ps", "bproc"): os.path.lexists(f"/opt/handover/home/bin/{t}") or os.symlink(ours, f"/opt/handover/home/bin/{t}")
PLACE = "/usr/bin/ps"; REAL = "/opt/handover/real-ps"; shutil.move(PLACE, REAL)
want = subprocess.run([REAL, "--version"], executable=REAL, capture_output=True, text=True).stdout.replace("real-ps", "ps")
bad = count = 0

def put(text=None, copy=None, mode=0o755, run=None):
    if os.path.lexists(PLACE): os.unlink(PLACE)
    if text is not None: open(PLACE, "w").write(text)
    elif copy: shutil.copy(copy, PLACE)
    if text is not None or copy: os.chmod(PLACE, mode)
    if run: subprocess.run(run, check=True)

def check(what, good, user=0, call=("/opt/handover/bin/ps", "--version"), env={}):
    """Expect the original, a missing original, or an explicit refusal to hand over."""
    global bad, count
    count += 1
    drop = (lambda: (os.setgid(user), os.setuid(user))) if user else None
    try: r = subprocess.run(call, capture_output=True, text=True, timeout=20, preexec_fn=drop, env={"PATH": "/opt/handover/bin:/usr/bin:/bin", "HOME": "/opt/handover/home", **env})
    except subprocess.TimeoutExpired: bad += 1; print("WRONG, never ends:", what); return
    if env.get("BPROC_NATIVE_ONLY") == "1":
        if r.returncode != 125 or r.stdout:
            bad += 1; print(f"WRONG: {what}: exit {r.returncode} {r.stdout[:80]!r}")
        return
    out = r.stdout.replace("real-ps", "ps")
    if (out == want and r.returncode == 0) if good else (r.returncode == 127 and "no other ps" in r.stderr): return
    bad += 1; print(f"WRONG: {what}: exit {r.returncode} {r.stdout[:80]!r} {r.stderr[:120]!r}")

for user in (0, 1234):
    put(copy=REAL); check("the original", True, user); check("bproc ps", True, user, (ours, "ps", "--version"))
    check("native only", False, user, env={"BPROC_NATIVE_ONLY": "1"})
    check("native only by subcommand", False, user, (ours, "ps", "--version"), {"BPROC_NATIVE_ONLY": "1"})
    check("native only requires exactly 1", True, user, env={"BPROC_NATIVE_ONLY": "10"})
    for mode in (0o711, 0o111): put(copy=REAL, mode=mode); check(f"an original of mode {mode:o}", True, user)
    put(); check("nothing there", False, user)
    check("native only without original", False, user, env={"BPROC_NATIVE_ONLY": "1"})
    put(copy=ours); check("a copy", False, user)
    for mode in (0o711, 0o111): put(copy=ours, mode=mode); check(f"a copy of mode {mode:o}", False, user)
    put(run=["ln", "-s", ours, PLACE]); check("a link", False, user)
    put(copy=ours, run=["objcopy", "-R", ".note.blood-tool", PLACE]); check("a copy without its note", False, user)
    put(copy=ours, run=["strip", "--remove-section=.note*", PLACE]); check("a stripped copy without its note", False, user)
    for line in ("#!/opt/handover/bproc ps", "#! /opt/handover/bproc ps", "#!/usr/bin/env bproc", "#!/opt/handover/bin/ps"): put(line + "\n"); check(f"a script that is run by bproc: {line}", False, user)
    for body in (f'exec {REAL} "$@"', f'# libproc2 and bproc are mentioned here\nexec {REAL} "$@"', f'{REAL} "$@"'):
        put("#!/bin/sh\n" + body + "\n"); check(f"a wrapper of the original: {body}", True, user)
        put("#!/bin/sh\n" + body + "\n", mode=0o755); check(f"the same through bproc ps: {body}", True, user, (ours, "ps", "--version"))
    # A wrapper that names bproc, in any of the usual ways, would only lead back to it.
    for body in ('exec /opt/handover/bin/ps "$@"', f'exec {ours} ps "$@"', '/opt/handover/bin/ps "$@"', 'exec bproc ps "$@"', 'bproc ps "$@"', 'exec sudo /opt/handover/bin/ps "$@"', 'x=/opt/handover/bin/ps; exec $x "$@"', 'exec env -i "/opt/handover/bin/ps" "$@"',
                 'exec setsid -w /opt/handover/bin/ps "$@"', '/opt/handover/bin/ps "$@"; /opt/handover/bin/ps "$@"', 'if true; then exec /opt/handover/bin/ps "$@"; fi', 'exec "$HOME/bin/bproc" ps "$@"', 'exec "$HOME/bin/ps" "$@"', 'exec ${HOME}/bin/ps "$@"', 'exec ~/bin/ps "$@"', 'D=/opt/handover; exec $D/bproc ps "$@"', 'exec ${TOOL:-/opt/handover/bproc} ps "$@"', 'exec /opt/handover/bproc $(basename $0) "$@"',
                 "# " + "x" * 3000 + "\n" + 'exec /opt/handover/bin/ps "$@"', "\n" * 20000 + f'exec {ours} ps "$@"', f'if [ -x "$HOME/bin/bproc" ]; then exec "$HOME/bin/bproc" ps "$@"; fi; exec {REAL} "$@"'):
        put("#!/bin/sh\n" + body + "\n"); check(f"a wrapper of bproc: {body}", False, user)
    for body in ('# exec bproc ps', '#exec /opt/handover/bin/ps "$@"', 'libproc2=1', 'true  # was bproc ps', 'true\t# /opt/handover/bin/ps', 'log=/var/log/bproc', 'echo bproc >/dev/null', 'cat /var/log/bproc "$@" >/dev/null 2>&1'): put("#!/bin/sh\n" + body + f'\nexec {REAL} "$@"\n'); check(f"a wrapper of the original that mentions bproc: {body}", True, user)
    put(copy=ours, run=["upx", "-qq", PLACE]); check("a packed copy", False, user)
    put(copy=ours, run=["upx", "-qq", PLACE]); os.chmod(PLACE, 0o711); check("an unreadable packed copy", False, user)
    put(copy=REAL, run=["upx", "-qq", "--force", PLACE]); check("a packed original", True, user)
# Two copies in two folders that hide what they are. /bin is a folder of its own here.
subprocess.run(["sh", "-c", "mv /usr/bin/ps /tmp/keep-ps 2>/dev/null; rm /bin; cp -a /usr/bin /bin; mv /tmp/keep-ps /usr/bin/ps"], check=False, env={"PATH": "/usr/bin"}) if os.path.islink("/bin") else None
for hide in (["upx", "-qq"], None):
    for place in ("/usr/bin/ps", "/bin/ps"):
        if os.path.lexists(place): os.unlink(place)
        shutil.copy(ours, place); hide and subprocess.run([*hide, place], check=True); os.chmod(place, 0o755 if hide else 0o711)
    for link in ("/usr/sbin/ps",):
        if os.path.lexists(link): os.unlink(link)
        os.symlink("../bin/ps", link)
    for start in ("/opt/handover/bin/ps", "/usr/bin/ps", "/bin/ps", "/usr/sbin/ps"): check(f"two hidden copies ({'packed' if hide else 'unreadable'}), from {start}", False, 1234, (start, "--version"))
os.unlink("/bin/ps"); os.symlink(ours, "/bin/ps"); shutil.copy(REAL, PLACE); os.chmod(PLACE, 0o755); os.unlink("/usr/sbin/ps"); os.unlink("/bin/ps"); put(copy=REAL, mode=0o711); shutil.copy(ours, "/usr/sbin/ps"); os.chmod("/usr/sbin/ps", 0o755)
for user in (0, 1234): check("bproc in /usr/sbin, an unreadable original in /usr/bin", True, user, ("/usr/sbin/ps", "--version"))
put(copy=ours, mode=0o711); check("bproc in /usr/sbin, an unreadable copy in /usr/bin", False, 1234, ("/usr/sbin/ps", "--version")); os.unlink("/usr/sbin/ps"); os.symlink(ours, "/bin/ps"); put(copy=REAL); check("bproc as /bin/ps, the original in /usr/bin", True, 0, ("/bin/ps", "--version")); os.unlink("/bin/ps")

# A wrapper that calls the tool by its name calls itself, with or without bproc. It has to do the same with it.
def alone(path, tries=1):
    limit = lambda: (os.setsid(), resource.setrlimit(resource.RLIMIT_NPROC, (60, 60)), os.setgid(4321), os.setuid(4321))
    p = subprocess.Popen(["ps", "--version"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, preexec_fn=limit, env={"PATH": path})
    try: out = p.communicate(timeout=1.5)[0]; how = ("ends", p.returncode, out.replace("real-ps", "ps"))
    # Ending because nothing more can be started is no end either, only sooner.
    except subprocess.TimeoutExpired: how = ("never ends",)
    if how == ("ends", 2, ""): how = ("never ends",)
    for q in os.listdir("/proc"):
        try: q.isdigit() and os.stat(f"/proc/{q}").st_uid == 4321 and os.kill(int(q), 9)
        except OSError: pass
    p.stdout.close(); p.stderr.close(); p.wait(); return how
for body in ('exec ps "$@"', 'exec env ps "$@"', 'exec env -i PATH=$PATH ps "$@"', 'ps "$@" extra', 'ps "$@"; ps "$@"', 'if [ "$1" = -w ]; then shift; exec ps "$@"; else exec ps -w "$@"; fi', 'if [ $# -gt 3 ]; then exec ps --version; else exec ps "$@" more; fi', f'if [ "$1" = -w ]; then shift; exec {REAL} "$@"; else exec ps -w "$@"; fi',
             f'if [ $# -gt 250 ]; then exec {REAL} --version; else exec ps "$@" more; fi', f'[ -n "$DEEP" ] && exec {REAL} "$@"; DEEP=1 exec ps "$@"', f'x=$({REAL} "$@"); echo "$x"'):
    put("#!/bin/sh\n" + body + "\n"); a, b = alone("/usr/bin:/bin"), alone("/opt/handover/bin:/usr/bin:/bin"); count += 1
    if a != b: bad += 1; print("WRONG: not as without bproc:", body, a, b)

# The original finds everything as the caller left it: the environment, and the timer slack.
put(copy=REAL); shutil.copy("/usr/bin/env", PLACE); r = subprocess.run(["/opt/handover/bin/ps", "--"], capture_output=True, text=True, env={"A": "b", "C": "d"}); count += 1
if r.stdout != "A=b\nC=d\n": bad += 1; print("WRONG: the original's environment", r)
shutil.copy("/usr/bin/cat", PLACE)
for slack in (1, 4000, 50000, 50001, 53300, 1003500, 1005000, 123456789):
    r = subprocess.run(["/opt/handover/bin/ps", "--", "/proc/self/timerslack_ns"], capture_output=True, text=True, preexec_fn=lambda: ctypes.CDLL(None).prctl(29, slack)); count += 1
    if r.stdout.strip() != str(slack): bad += 1; print("WRONG: timer slack", slack, r)
put(copy=REAL)
# One of our names hands over, and its original starts our `ps`, which hands over in turn. The original of the
# first is the program itself, a wrapper of it, or can't be read; so is that of `ps`.
FIRST = "/usr/bin/setsid"; KEPT = "/opt/handover/real-setsid"; shutil.move(FIRST, KEPT)
if not os.path.lexists("/opt/handover/bin/setsid"): os.symlink(ours, "/opt/handover/bin/setsid")
def stand(path, real, kind):
    if os.path.lexists(path): os.unlink(path)
    if kind == "wrapper": open(path, "w").write(f'#!/bin/sh\nexec {real} "$@"\n')
    elif kind == "forking wrapper": open(path, "w").write(f'#!/bin/sh\n{real} "$@"\n')
    else: shutil.copy(real, path)
    os.chmod(path, 0o711 if kind == "unreadable" else 0o755)
SHOW = "/opt/handover/bin/setsid", "-w", "sh", "-c", "env | grep -c BLOOD_TOOLS_ASKED"
for user in (0, 1234):
    drop = (lambda: (os.setgid(user), os.setuid(user))) if user else None
    for first in ("program", "wrapper", "forking wrapper", "unreadable"):
        stand(FIRST, KEPT, first)
        for second in ("program", "wrapper", "forking wrapper", "unreadable"):
            stand(PLACE, REAL, second)
            for deep in (1, 2, 20, 260): check(f"{deep} times setsid ({first}), then ps ({second})", True, user, ("/opt/handover/bin/setsid", "-w") * deep + ("ps", "--version"))
        r = subprocess.run(SHOW, capture_output=True, text=True, preexec_fn=drop, env={"PATH": "/opt/handover/bin:/usr/bin:/bin"}); count += 1
        if r.stdout.strip() != "0": bad += 1; print("WRONG: a note in the environment", first, r)
        # A script that starts itself again and again is no circle, neither in haste nor in a process of its own.
        open("/tmp/again", "w").write('[ $1 -ge $2 ] && { echo end $1; exit 0; }\n$3 setsid $4 sh $0 $(($1+1)) $2 "$3" "$4"\n'); os.chmod("/tmp/again", 0o755)
        for how, wait in (("exec", ""), ("", "-w"), ("exec", "-w")):
            r = subprocess.run(["sh", "/tmp/again", "0", "300", how, wait], capture_output=True, text=True, preexec_fn=drop, timeout=60, env={"PATH": "/opt/handover/bin:/usr/bin:/bin"}); count += 1
            if r.stdout != "end 300\n": bad += 1; print("WRONG: 300 generations", first, how, wait, r.stdout[-60:], r.stderr[-90:])
shutil.copy(KEPT, FIRST); os.chmod(FIRST, 0o755)
shutil.copy(REAL, PLACE); os.chmod(PLACE, 0o755)
print(f"{count - bad} of {count} right"); sys.exit(bad > 0)
