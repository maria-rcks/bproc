#!/usr/bin/env python3
"""Run with python3 test/diag.py ./bproc on Linux x86-64 with user namespaces and seccomp."""
import ctypes
import errno
import os
import shutil
import socket
import subprocess
import sys
import tempfile
from pathlib import Path


def reject_request(size, error):
    """Deny sendto of one request length in this child only, before exec of the static binary."""
    # seccomp_data.nr, then the low word of args[2]. TCPDIAG_GETSOCK is 76 bytes,
    # SOCK_DIAG_BY_FAMILY 72. All replies still come from the real kernel.
    class Instruction(ctypes.Structure):
        _fields_ = [('code', ctypes.c_ushort), ('yes', ctypes.c_ubyte),
                    ('no', ctypes.c_ubyte), ('value', ctypes.c_uint)]

    class Program(ctypes.Structure):
        _fields_ = [('length', ctypes.c_ushort), ('instructions', ctypes.POINTER(Instruction))]

    ins = (Instruction * 6)(
        (0x20, 0, 0, 0), (0x15, 0, 3, 44),  # __NR_sendto
        (0x20, 0, 0, 32), (0x15, 0, 1, size),
        (0x06, 0, 0, 0x50000 | error), (0x06, 0, 0, 0x7fff0000))
    prctl = ctypes.CDLL(None).prctl
    if prctl(38, 1, 0, 0, 0) or prctl(22, 2, ctypes.byref(Program(len(ins), ins)), 0, 0):
        raise RuntimeError('cannot install request filter')


def run(flags, *errors):
    def isolate():
        os.chroot('.')
        os.chdir('/')
        for size, error in errors:
            reject_request(size, error)
    return subprocess.run(['/ss', flags], env=env, capture_output=True, cwd=root,
                          preexec_fn=isolate, timeout=5)


def check(flags, ports):
    expected = subprocess.check_output(['/usr/bin/ss', flags], env=env)
    for size in [None, 76] + ([72] if 'u' not in flags else []):
        result = run(flags) if size is None else run(flags, (size, errno.EINVAL))
        if result.returncode or result.stderr or result.stdout != expected:
            raise AssertionError((flags, size, result.returncode, result.stderr))
        if any(result.stdout.count(f':{p} '.encode()) != 1 for p in ports):
            raise AssertionError((flags, size, 'missing or duplicate socket'))


binary = str(Path(sys.argv[1]).resolve())
env = dict(PATH='/usr/bin', LC_ALL='C', BPROC_WHY='1')
if len(sys.argv) == 2:
    os.execvp('unshare', ['unshare', '-Urn', sys.executable, __file__, binary, 'inside'])
with tempfile.TemporaryDirectory() as root:
    shutil.copy(binary, root + '/ss')
    check('-ltn', [])
    check('-tan', [])
    with socket.socket() as v4, socket.socket(socket.AF_INET6) as v6, socket.socket(type=socket.SOCK_DGRAM) as udp:
        v4.bind(('0.0.0.0', 43121))
        v6.bind(('::', 43122))
        udp.bind(('0.0.0.0', 43123))
        # Only socket diagnostics report bound, inactive TCP sockets on kernels that
        # support them. Compare with ss before listen, including the split-family retry.
        check('-tan', [])
        v4.listen(5)
        v6.listen(5)
        check('-ltn', [43121, 43122])
        check('-tan', [43121, 43122])
        check('-ltun', [43121, 43122, 43123])
        # A TCP permission failure after gathering UDP, or a rejected retry, must fail the whole call.
        for flags, errors in [('-ltun', [(76, errno.EACCES)]),
                              ('-ltn', [(76, errno.EINVAL), (72, errno.EINVAL)])]:
            failed = run(flags, *errors)
            if failed.returncode != 127 or failed.stdout or b'the kernel has no socket list' not in failed.stderr:
                raise AssertionError(('unexpected success or partial output', errors, failed.returncode, failed.stderr))
    print('empty, bound-only, IPv4, IPv6 and mixed UDP/TCP tables matched without handover and both error checks passed')
