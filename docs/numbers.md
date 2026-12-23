# Numbers

Median time of a whole call in milliseconds, from start to end, output to `/dev/null`. The programs ran in turn, 150 rounds on the quiet system, 7 with 10,000 processes and 11 with 10,000 sockets. Measured on December 23, 2026 on a virtual machine with 8 cores of an AMD EPYC and Linux 7.0, in containers with Debian 13. Raw results are in [numbers.jsonl](numbers.jsonl), and `bench/run.py` made them.

## A quiet system: about 100 processes, 200 sockets

| | bproc | original | busybox | toybox | uutils | procs | somo | fuser | ss | lsfd |
|---|---|---|---|---|---|---|---|---|---|---|
| `ps aux` | 2.47 | 4.77 | **1.76** | 3.02 | refuses | 108.32 |  |  |  |  |
| `ps -ef` | **1.81** | 4.71 | **1.81** | 2.45 | 6.49 |  |  |  |  |  |
| `ps -eo pid,args` | **0.84** | 3.81 | 1.26 | 1.66 | 3.90 |  |  |  |  |  |
| `ps -p` | **0.33** | 3.35 |  | 1.23 | 4.49 |  |  |  |  |  |
| `pgrep -f` | **0.92** | 3.38 |  | 2.34 | 4.65 |  |  |  |  |  |
| `pgrep -x` | **0.52** | 2.57 |  | 1.52 | 3.83 |  |  |  |  |  |
| `ss -ltnp` | **1.94** | 11.17 |  | 6.22 |  |  | 23.07 |  |  |  |
| `ss -tan` | 3.60 | 10.88 | 3.15 | **2.83** |  |  |  |  |  |  |
| `lsof one port` | **1.86** | 15.73 |  |  |  |  |  | 6.50 | 10.67 | 16.38 |
| `lsof -nP -i` | **6.11** | 16.01 |  |  |  |  |  |  |  | 14.79 |
| `free -m` | 0.16 | 0.59 | 0.23 | **0.15** | 0.51 |  |  |  |  |  |
| `uptime` | **0.17** | 0.60 | 0.25 | 0.17 |  |  |  |  |  |  |
| `kill -0` | **0.13** | 0.37 | 0.21 | 0.15 |  |  |  |  |  |  |

## 10,000 processes

| | bproc | original | busybox | toybox | uutils | procs | somo | fuser | ss | lsfd |
|---|---|---|---|---|---|---|---|---|---|---|
| `ps aux` | **37.31** | 235.39 | 117.13 | 253.06 | refuses | 647.62 |  |  |  |  |
| `ps -ef` | **28.82** | 244.03 | 116.62 | 177.12 | 410.12 |  |  |  |  |  |
| `ps -eo pid,args` | **19.54** | 221.19 | 104.36 | 146.24 | 227.50 |  |  |  |  |  |
| `ps -p` | **0.74** | 224.43 |  | 92.64 | 310.06 |  |  |  |  |  |
| `pgrep -f` | **25.13** | 244.82 |  | 154.01 | 364.34 |  |  |  |  |  |
| `pgrep -x` | **16.57** | 238.11 |  | 113.26 | 364.61 |  |  |  |  |  |
| `ss -ltnp` | **23.43** | 136.67 |  | 145.23 |  |  | 203.82 |  |  |  |
| `lsof one port` | **25.26** | 254.05 |  |  |  |  |  | 252.35 | 146.46 | 897.25 |

## 10,000 sockets

| | bproc | original | busybox | toybox | somo | fuser | ss | lsfd |
|---|---|---|---|---|---|---|---|---|
| `ss -ltnp` | **19.22** | 45.85 |  | 158.22 | 81.34 |  |  |  |
| `ss -tan` | **11.37** | 20.99 | 33.42 | 34.33 |  |  |  |  |
| `lsof one port` | **20.39** | 113.49 |  |  |  | 56.24 | 57.48 | 185.44 |
| `lsof -nP -i` | **40.40** | 118.15 |  |  |  |  |  | 242.71 |

## What the rows compare

- `lsof one port` is `lsof -nP -iTCP:3000 -sTCP:LISTEN`. The others in that row answer the same question in their own way: `fuser 3000/tcp`, `ss -ltnp sport = :3000` and `lsfd` with a filter.
- BusyBox has fewer columns: its `ps aux` here is user, pid, vsz, rss, tty, stat and args, without processor time, start or shares. So it reads two files per process where bproc and the original need `status` as well, for the `L` in `STAT`.
- toybox and BusyBox read `/proc/net`, which has neither the backlog of a listening socket nor the device a socket is bound to. `ss` and bproc show both.
- `procs` and `somo` print tables of their own, and `procs` measures processor use for 100 ms on purpose.

## Memory and size

| | peak memory, 100 processes | 10,000 processes | size on disk |
|---|---|---|---|
| bproc | under 1.8 MB | up to 3.2 MB in each of up to 8 copies | 0.53 MB for all tools |
| originals | 3.9 MB | 14.5 MB (`ps`), 5.0 MB (`lsof`) | 0.72 MB for these eight, plus their libraries |
| BusyBox 1.37.0, toybox 0.8.15 | under 1.8 MB | under 1.8 MB | 2.0 and 0.8 MB for all their tools |
| uutils procps f5a0147 | 4.9 MB | 32 MB | 3.1 MB for `ps` alone |
| procs 0.14.12 | 7.2 MB | 44 MB | 6.9 MB |

Below 1.8 MB the measurement shows the program that starts the others, so bproc, BusyBox and toybox can't be told apart there.

With more than 200 processes bproc shares out the reading among copies of itself, one per processor and at most 8. That is where its lead on a crowd comes from: `ps aux` is done in 0.04 s and keeps the processors busy for 0.2 s in total, the original needs 0.25 s and 0.25 to 0.29 s. On a machine with one processor that lead is gone.

## Left out

`bottom`, `btop` and `htop` show a live screen and can't print one list. uutils has no `ss`, `lsof` or `kill` in the version tested, and its `uptime` is in coreutils, which wasn't built. BusyBox in Debian has no `pgrep`.
