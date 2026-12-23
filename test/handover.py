#!/usr/bin/env python3
"""Every way to the original, and none that goes in circles.   usage: handover.py BPROC, as root in a throwaway container

The call is always `ps --version`, which bproc doesn't answer. What stands in the original's place changes.
"""
import os, shutil, stat, subprocess, sys

ours = "/opt/handover/bproc"; os.makedirs("/opt/handover/bin", exist_ok=True); shutil.copy(sys.argv[1], ours); os.chmod(ours, 0o755)
for t in ("ps", "kill"):
    if os.path.lexists(f"/opt/handover/bin/{t}"): os.unlink(f"/opt/handover/bin/{t}")
    os.symlink(ours, f"/opt/handover/bin/{t}")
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
    """`good`: the original has to answer. Else the call ends soon, with 127 and a message."""
    global bad, count
    count += 1
    drop = (lambda: (os.setgid(user), os.setuid(user))) if user else None
    try: r = subprocess.run(call, capture_output=True, text=True, timeout=5, preexec_fn=drop, env={"PATH": "/opt/handover/bin:/usr/bin:/bin", **env})
    except subprocess.TimeoutExpired: bad += 1; print("WRONG, never ends:", what); return
    out = r.stdout.replace("real-ps", "ps")
    if (out == want and r.returncode == 0) if good else (r.returncode == 127 and "no other ps" in r.stderr): return
    bad += 1; print(f"WRONG: {what}: exit {r.returncode} {r.stdout[:80]!r} {r.stderr[:120]!r}")

for user in (0, 1234):
    put(copy=REAL); check("the original", True, user); check("bproc ps", True, user, (ours, "ps", "--version"))
    for mode in (0o711, 0o111): put(copy=REAL, mode=mode); check(f"an original of mode {mode:o}", True, user)
    put(); check("nothing there", False, user)
    put(copy=ours); check("a copy", False, user)
    for mode in (0o711, 0o111): put(copy=ours, mode=mode); check(f"a copy of mode {mode:o}", False, user)
    put(run=["ln", "-s", ours, PLACE]); check("a link", False, user)
    put(copy=ours, run=["objcopy", "-R", ".note.blood-tool", PLACE]); check("a copy without its note", False, user)
    put(copy=ours, run=["strip", "--remove-section=.note*", PLACE]); check("a stripped copy without its note", False, user)
    for line in ("#!/opt/handover/bproc ps", "#! /opt/handover/bproc ps", "#!/usr/bin/env bproc", "#!/opt/handover/bin/ps"): put(line + "\n"); check(f"a script that is run by bproc: {line}", False, user)
    for body in (f'exec {REAL} "$@"', f'# libproc2 and bproc are mentioned here\nexec {REAL} "$@"', f'{REAL} "$@"'):
        put("#!/bin/sh\n" + body + "\n"); check(f"a wrapper of the original: {body}", True, user)
        put("#!/bin/sh\n" + body + "\n", mode=0o755); check(f"the same through bproc ps: {body}", True, user, (ours, "ps", "--version"))
    for body in ('exec ps "$@"', 'ps "$@"', 'exec env ps "$@"', 'exec /opt/handover/bin/ps "$@"', f'exec {ours} ps "$@"', 'ps "$@" extra', 'x=$(ps "$@"); r=$?; echo "$x"; exit $r'):
        put("#!/bin/sh\n" + body + "\n"); check(f"a wrapper that leads back: {body}", False, user)
# Calls inside each other aren't circles.
put(f"#!/bin/sh\nexec {REAL} \"$@\"\n")
check("a call from a program that was started this way", True, 0, ("sh", "-c", "ps --version"), {"BLOOD_TOOLS_ASKED": "ps 1 3"})
check("another tool asked before", True, 0, env={"BLOOD_TOOLS_ASKED": "watch 1 99"})
put(copy=REAL); check("the plain original after eight calls in a row", True, 0, env={"BLOOD_TOOLS_ASKED": "ps 1 99"})
put("#!/bin/sh\necho \"[$BLOOD_TOOLS_ASKED]\" >&2; env | grep -c BLOOD_TOOLS_ASKED\n"); r = subprocess.run(["/opt/handover/bin/ps", "--version"], capture_output=True, text=True); count += 1
if not r.stderr.startswith("[ps "): bad += 1; print("WRONG: a script gets no note", r)
shutil.copy("/usr/bin/env", PLACE); r = subprocess.run(["/opt/handover/bin/ps", "-0", "--version"], capture_output=True, text=True, env={"BLOOD_TOOLS_ASKED": "ps 1 2"}); r = subprocess.run(["/opt/handover/bin/ps", "--"], capture_output=True, text=True, env={"BLOOD_TOOLS_ASKED": "ps 1 2", "A": "b"}); count += 1
if "BLOOD" in r.stdout or "A=b" not in r.stdout: bad += 1; print("WRONG: the note stays for the original", r)
shutil.copy(REAL, PLACE); os.chmod(PLACE, 0o755)
print(f"{count - bad} of {count} right"); sys.exit(bad > 0)
