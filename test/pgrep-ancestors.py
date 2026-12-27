#!/usr/bin/env python3
"""Compare pgrep with procps in a private root. Usage: python3 test/pgrep-ancestors.py ./bproc"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def snapshot(pid):
    dest = proc / str(pid)
    dest.mkdir()
    for name in ('stat', 'status', 'cmdline', 'comm'):
        shutil.copyfile(Path('/proc') / str(pid) / name, dest / name)


def enter():
    # The child keeps this PID across exec. Each invocation gets its own /proc/self.
    snapshot(os.getpid())
    (proc / 'self').symlink_to(str(os.getpid()))
    os.chroot(root)
    os.chdir('/')


def run(tool, args):
    with subprocess.Popen([tool, *args], preexec_fn=enter, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, env=dict(PATH='/bin', LC_ALL='C', BPROC_WHY='1')) as p:
        out, err = p.communicate(timeout=5)
        (proc / 'self').unlink()
        shutil.rmtree(proc / str(p.pid))
        return p.returncode, out, err


if len(sys.argv) == 2:
    # Keep both a shell and its child in the chain with the same tag as the peer.
    tag = f'bpAnc{os.getpid()}'
    os.execvp('unshare', ['unshare', '-Ur', '/bin/sh', '-c', '"$@"; exit $?', tag,
                          sys.executable, __file__, sys.argv[1], tag])

tag = sys.argv[2]
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    proc = root / 'proc'
    proc.mkdir()
    # Keep the reference outside every directory bproc searches for a fallback.
    (root / 'ref').mkdir()
    shutil.copy('/usr/bin/pgrep', root / 'ref/pgrep')
    shutil.copy(sys.argv[1], root / 'pgrep')
    libs = subprocess.check_output(['/usr/bin/ldd', '/usr/bin/pgrep'], text=True)
    for lib in re.findall(r'(/[^ ]+) \(', libs):
        dest = root / lib[1:]
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(lib, dest)
    snapshot(os.getppid())
    snapshot(os.getpid())
    with subprocess.Popen([tag], executable='/bin/cat', stdin=subprocess.PIPE) as peer:
        snapshot(peer.pid)
        cases = [
            ['-f', tag], ['-Af', tag], ['--ignore-ancestors', '--full', tag],
            ['-Afx', tag], ['-Afx', '.*' + tag + '.*'], ['-Afc', tag],
            ['-Aof', tag], ['-Avf', tag], ['-Avf', tag + 'missing'],
            ['-A', '-P', str(os.getpid())], ['-A'], ['--ignore-ancestors'],
            ['--runstates=S'], ['--runstates', 'S'], ['--runstates=R,S'],
            ['--runstates', 'R,S', '-A', '-P', str(os.getpid())],
            ['-A', '--runstates=R,S', '-fx', tag], ['--runstates=Z', '-c'],
            ['--runstates=RS'], ['--runstates=R,,S'], ['--runstates=S,S'],
            ['--runstates=Q'], ['--runstates=Sleeping'], ['--runstates='],
            ['--runstates', ''], ['--runstates=', '-f', tag], ['--runstates', '-A'],
            ['--runstates=S', '--runstates', 'R'], ['--runstates=S', '-rR'],
            ['-rR', '--runstates=S'], ['--runstates=S', '--runstates='],
            ['-r', 'S', '-r', 'R'], ['-r', 'R,S'],
        ]
        for args in cases:
            expected = run('/ref/pgrep', args)
            actual = run('/pgrep', args)
            if actual != expected or b'to the original' in actual[2]:
                raise AssertionError((args, expected, actual))
            if args[0] == '-f' and set(actual[1].split()) != {str(p).encode() for p in (os.getppid(), os.getpid(), peer.pid)}:
                raise AssertionError('both wrappers and the peer must match without -A')
            if args[0] in ('-Af', '-Afx') and actual[1] != f'{peer.pid}\n'.encode():
                raise AssertionError('only the peer should match with -A')
        # A missing argument goes through the usual usage-error path. Without procps
        # bproc reports the diagnostic and status, but omits the full help page.
        for args in [['--runstates'], ['-r']]:
            code, out, err = run('/ref/pgrep', args)
            actual, stdout, stderr = run('/pgrep', args)
            reason = err.splitlines()[0].removeprefix(b'/ref/pgrep: ')
            if code != 2 or actual != code or out or stdout or not stderr.endswith(b'pgrep: ' + reason + b'\n'):
                raise AssertionError((args, code, actual, stderr))
    print(f'{len(cases)} pgrep comparisons matched without handover and both usage errors passed')
