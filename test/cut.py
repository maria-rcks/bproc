#!/usr/bin/env python3
"""Where a very long command line is cut, 128 KiB in, with every kind of gap at every place around the cut.

usage: cut.py BPROC, as root in a throwaway container with /tmp/zoo-wait
"""
import os, subprocess, sys, time

ours = "/tmp/cut-pgrep/pgrep"; os.makedirs("/tmp/cut-pgrep", exist_ok=True)
if os.path.lexists(ours): os.unlink(ours)
os.symlink(os.path.abspath(sys.argv[1]), ours)
count = bad = 0
for gap in ("\0", " ", "\n", "\t", "  ", "\n\n", " \0", "\0\0"):
    for end in range(131060, 131076):   # where the word NEEDLE ends
        words = ("app\0" + "y" * 70000 + "\0" + "z" * (end - 70011) + "NEEDLE" + gap + "more and more").split("\0")
        p = subprocess.Popen(words, executable="/tmp/zoo-wait"); time.sleep(.004)
        for how in (["-f", "NEEDLE$"], ["-f", "NEEDLE $"], ["-xf", "app .*NEEDLE"], ["-f", "m$"], ["-f", "NEEDLE  $"]):
            a, b = (subprocess.run([t, *how], capture_output=True) for t in ("/usr/bin/pgrep", ours)); count += 1
            if (a.stdout, a.returncode) != (b.stdout, b.returncode): bad += 1; print("different:", repr(gap), end, how, bool(a.stdout), bool(b.stdout))
        p.kill(); p.wait()
print(f"{count - bad} of {count} the same"); sys.exit(bad > 0)
