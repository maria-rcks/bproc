#!/usr/bin/env python3
"""Compare batch tables on a pipe and a PTY. Run as an ordinary user with a stock top configuration."""
import os
import pty
import subprocess
import sys
import tempfile
import termios
import tty
from contextlib import ExitStack


def table(program, size, options, settings):
    with ExitStack() as files:
        output = subprocess.PIPE
        if size is not None:
            master, output = pty.openpty()
            files.callback(os.close, master)
            files.callback(os.close, output)
            tty.setraw(output)
            termios.tcsetwinsize(output, size)
        result = subprocess.run(
            [program, "-b", "-n", "1", "-p", ids, *options.split()],
            stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.PIPE, timeout=5,
            env=dict(HOME=home, LC_ALL="C", BPROC_WHY="1", **settings),
        )
        if result.returncode or result.stderr:
            raise AssertionError(f"{program} failed or handed over for {size}, {options}, {settings}")
        # Three tasks and a single summary fit in the PTY buffer even at 512 columns.
        data = result.stdout
        if size is not None:
            os.set_blocking(master, False)
            data = b""
            try:
                while chunk := os.read(master, 4096):
                    data += chunk
            except BlockingIOError:
                pass
        lines = data.splitlines()
        if len(lines) < 7:
            raise AssertionError("missing table")
        # The clock and machine statistics change between calls.
        return lines[6:]


with tempfile.TemporaryDirectory() as home, ExitStack() as stack:
    ours = home + "/top"
    os.symlink(os.path.abspath(sys.argv[1]), ours)
    tasks = []
    for _ in range(3):
        task = stack.enter_context(subprocess.Popen(["/bin/sleep", "0" * 520 + "60"]))
        stack.callback(task.terminate)
        tasks.append(task)
    ids = ",".join(str(task.pid) for task in tasks)
    cases = [
        (None, "", {}), ((8, 120), "", {}), ((8, 40), "-c", {}),
        ((8, 120), "-c", dict(COLUMNS="90", LINES="8")),
        (None, "-c", dict(COLUMNS="90", LINES="8")),
        ((8, 3), "-c", {}), ((8, 81), "-c", {}),
        ((0, 0), "-c", {}), ((8, 600), "-c", {}),
        ((8, 40), "-c -w", {}), ((8, 40), "-c -w", dict(COLUMNS="90", LINES="8")),
        ((8, 40), "-c -w 100", dict(COLUMNS="90", LINES="8")),
    ]
    for case in cases:
        if table("/bin/top", *case) != table(ours, *case):
            raise AssertionError(f"different batch table for {case}")
    print(f"{len(cases)} batch tables matched without handover")
