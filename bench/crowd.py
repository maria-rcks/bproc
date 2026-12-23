#!/usr/bin/env python3
"""Many processes, or many sockets, that hold still.   usage: crowd.py PROCESSES SOCKETS

Every process has the command line of a worker with nine words. The sockets are connections between two
of a hundred processes, fifty per process and end. One process named `server` listens on port 3000.
"""
import os, resource, signal, socket, sys, time
count, socks = int(sys.argv[1]), int(sys.argv[2])
resource.setrlimit(resource.RLIMIT_NOFILE, (65536, 65536))
def name(t): open("/proc/self/comm", "w").write(t)
def rest():
    while True: signal.pause()
if os.fork() == 0:
    name("server"); s = socket.socket(); s.setsockopt(1, 2, 1); s.bind(("127.0.0.1", 3000)); s.listen(4096); rest()
time.sleep(.2)
for k in range(socks // 100):
    if os.fork() == 0:
        name("peer%d" % k); keep = []
        l = socket.socket(); l.bind(("127.0.0.1", 0)); l.listen(200)
        for _ in range(50): c = socket.create_connection(l.getsockname()); keep += [c, l.accept()[0]]
        l.close(); rest()
for k in range(count):
    if os.fork() == 0: os.execv("/tmp/zoo-wait", ["worker", "--id", str(k), "--config", "/etc/app/worker.toml", "--queue", "q%d" % (k % 7), "--log", "info"])
time.sleep(1 + count / 5000 + socks / 5000)
print("ready", flush=True); rest()
