#!/usr/bin/env python3
"""Which sessions of systemd does `uptime` count?   usage: logins.py BPROC, as root in a throwaway container"""
import os, shutil, subprocess, sys

PLACE = "/run/systemd/sessions"
TEXT = "UID=1000\nUSER=dev\nACTIVE=1\nSTATE=active\nTYPE=tty\nCLASS=%s\n"
CASES = [{"1": TEXT % c} for c in ("user", "user-early", "user-incomplete", "user-light", "userx", "manager", "manager-early", "greeter", "lock-screen", "background", "none", "", "USER", "user ", " user", '"user"', "'user'")]
CASES += [{"1": "UID=1000\n"}, {"1": ""}, {"1": TEXT % "user" + "CLASS=manager\n"}, {"1": TEXT % "manager" + "CLASS=user\n"}, {"1": "  CLASS=user"}, {"1": "#CLASS=user\n"}, {"1": "XCLASS=user\n"}, {"1": "CLASS =user\n"}, {"1": (TEXT % "user").replace("\n", "\r\n")},
          {"1": TEXT % "user", "c2": TEXT % "user", "3.ref": TEXT % "user", ".#x": TEXT % "user"}, {n: TEXT % "user" for n in ("a-b", "a_b", "a b", "\u00e9", "5~", "Z9")}, {"1": TEXT % "user", "2": TEXT % "manager", "c3": TEXT % "user"}, {}]

# More than one 4 KiB directory read, with both login and manager records.
CASES.append({str(i): TEXT % ("user" if i % 2 else "manager") for i in range(182)})

os.makedirs("/run/systemd/system", exist_ok=True); link = "/tmp/logins-uptime"
if os.path.lexists(link): os.unlink(link)
os.symlink(os.path.abspath(sys.argv[1]), link)
users = lambda p: subprocess.run([p], executable=p, capture_output=True, text=True).stdout.split(" user")[0].split(",")[-1].strip()
os.symlink(link, "/tmp/uptime") if not os.path.lexists("/tmp/uptime") else None
bad = 0
for files in CASES:
    shutil.rmtree(PLACE, ignore_errors=True); os.makedirs(PLACE)
    for f, t in files.items(): open(f"{PLACE}/{f}", "w", newline="").write(t)
    a, b = users("/usr/bin/uptime"), users("/tmp/uptime")
    if a != b or not a: bad += 1; print("different:", files, "original", a, "bproc", b)
print(f"{len(CASES) - bad} of {len(CASES)} counted the same")
sys.exit(bad > 0)
