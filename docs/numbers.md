# Numbers

Median time of a whole call in milliseconds, from start to end, output to `/dev/null`. The programs ran in turn, 150 rounds on the quiet system, 7 with 10,000 processes and 11 with 10,000 sockets. Measured on December 23, 2026 on a virtual machine with 8 cores of an AMD EPYC and Linux 7.0, in containers with Debian 13. The same measurement twice in a row differs by 18% in the median row on the quiet system, 3% with 10,000 processes and 9% with 10,000 sockets, and at worst by 121%, 38% and 17%. So compare within a row, where the programs took turns, and take rows that are closer than that as level. Raw results are in [numbers.jsonl](numbers.jsonl), and `bench/run.py` made them.

## A quiet system: about 100 processes, 200 sockets

<!-- small -->
| | bproc | original | busybox | toybox | uutils | procs | somo | fuser | ss | lsfd |
|---|---|---|---|---|---|---|---|---|---|---|
| `ps aux` | 2.47 | 4.77 | **1.76** | 2.92 | refuses | 107.91 |  |  |  |  |
| `ps -ef` | 1.80 | 4.57 | **1.66** | 2.52 | 6.00 |  |  |  |  |  |
| `ps -eo pid,args` | **0.66** | 3.38 | 1.13 | 1.51 | 3.40 |  |  |  |  |  |
| `ps -p` | **0.27** | 2.81 |  | 0.99 | 3.86 |  |  |  |  |  |
| `pgrep -f` | **1.16** | 3.80 |  | 2.50 | 5.29 |  |  |  |  |  |
| `pgrep -x` | **0.71** | 3.63 |  | 1.91 | 4.94 |  |  |  |  |  |
| `ss -ltnp` | **1.62** | 9.12 |  | 4.84 |  |  | 19.10 |  |  |  |
| `ss -tan` | 2.71 | 8.04 | 2.09 | **2.01** |  |  |  |  |  |  |
| `lsof one port` | **1.09** | 12.44 |  |  |  |  |  | 4.12 | 7.38 | 11.92 |
| `lsof -nP -i` | **4.51** | 14.19 |  |  |  |  |  |  |  | 11.83 |
| `free -m` | 0.17 | 0.61 | 0.24 | **0.16** | 0.53 |  |  |  |  |  |
| `uptime` | **0.16** | 0.59 | 0.23 | 0.16 |  |  |  |  |  |  |
| `kill -0` | **0.12** | 0.34 | 0.20 | 0.13 |  |  |  |  |  |  |
<!-- end -->

## 10,000 processes

<!-- crowd -->
| | bproc | original | busybox | toybox | uutils | procs | somo | fuser | ss | lsfd |
|---|---|---|---|---|---|---|---|---|---|---|
| `ps aux` | **38.10** | 249.32 | 121.06 | 242.39 | refuses | 689.42 |  |  |  |  |
| `ps -ef` | **30.14** | 252.89 | 121.26 | 185.26 | 429.67 |  |  |  |  |  |
| `ps -eo pid,args` | **21.30** | 231.25 | 116.25 | 154.24 | 252.24 |  |  |  |  |  |
| `ps -p` | **0.67** | 207.96 |  | 101.44 | 307.69 |  |  |  |  |  |
| `pgrep -f` | **24.27** | 230.46 |  | 147.48 | 362.70 |  |  |  |  |  |
| `pgrep -x` | **17.29** | 232.34 |  | 104.29 | 349.55 |  |  |  |  |  |
| `ss -ltnp` | **25.36** | 134.46 |  | 147.65 |  |  | 205.66 |  |  |  |
| `lsof one port` | **23.81** | 235.40 |  |  |  |  |  | 231.55 | 127.50 | 817.62 |
<!-- end -->

## 10,000 sockets

<!-- net -->
| | bproc | original | busybox | toybox | somo | fuser | ss | lsfd |
|---|---|---|---|---|---|---|---|---|
| `ss -ltnp` | **17.88** | 40.97 |  | 148.26 | 66.02 |  |  |  |
| `ss -tan` | **10.74** | 22.67 | 32.05 | 32.19 |  |  |  |  |
| `lsof one port` | **18.35** | 95.16 |  |  |  | 45.48 | 43.16 | 144.49 |
| `lsof -nP -i` | **34.49** | 105.86 |  |  |  |  |  | 183.79 |
<!-- end -->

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
