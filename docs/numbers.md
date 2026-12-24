# Numbers

Median time of a whole call in milliseconds, from start to end, output to `/dev/null`. The programs ran in turn: 150 rounds on the quiet system, 11 with 10,000 sockets, 7 with 10,000 processes. All of that was done twice, one after the other, and the tables show the mean of both. Measured on December 23, 2026 on a virtual machine with 8 cores of an AMD EPYC and Linux 7.0, in containers with Debian 13.

**Won, tied and lost.** bproc is compared with the best of all others in its row. A row is won or lost only when both measurements agree and the gap is wider than what bproc or that rival moved between them, and at least 3%. In the middle row they moved by 6% on the quiet system, 9% with 10,000 processes, 3% on a single core and 7% with 10,000 sockets, and at worst by 22%. Bold is the winner, or both in a tie.

Raw results are in [numbers.jsonl](numbers.jsonl). `bench/all.sh RIVALS` repeats all of it, and `bench/page.py` makes these tables, the picture and the count in the README from it.

## A quiet system: about 100 processes, 200 sockets

<!-- small -->
| | bproc | original | busybox | toybox | uutils | procs | somo | fuser | ss | lsfd |
|---|---|---|---|---|---|---|---|---|---|---|
| `ps aux` | 1.55 | 3.32 | **1.04** | 2.08 | refuses | 106.23 |  |  |  |  |
| `ps -ef` | **0.89** | 2.74 | **0.92** | 1.51 | 4.04 |  |  |  |  |  |
| `ps -eo pid,args` | **0.52** | 2.37 | 0.84 | 1.17 | 2.49 |  |  |  |  |  |
| `ps -p` | **0.21** | 2.31 |  | 0.89 | 3.36 |  |  |  |  |  |
| `pgrep -f` | **0.68** | 2.21 |  | 1.64 | 3.50 |  |  |  |  |  |
| `pgrep -x` | **0.42** | 2.15 |  | 1.35 | 3.33 |  |  |  |  |  |
| `ss -ltnp` | **0.98** | 6.43 |  | 2.23 |  |  | 12.99 |  |  |  |
| `ss -tan` | 3.39 | 7.11 | 1.09 | **1.03** |  |  |  |  |  |  |
| `lsof one port` | **0.93** | 10.78 |  |  |  |  |  | 2.67 | 6.34 | 9.52 |
| `lsof -nP -i` | **3.31** | 8.94 |  |  |  |  |  |  |  | 8.18 |
| `free -m` | **0.14** | 0.54 | 0.21 | **0.14** | 0.47 |  |  |  |  |  |
| `uptime` | **0.13** | 0.51 | 0.20 | 0.14 |  |  |  |  |  |  |
| `mount` | **0.19** | 0.61 | 0.22 | 0.23 |  |  |  |  |  |  |
| `kill -0` | **0.10** | 0.30 | 0.17 | 0.13 |  |  |  |  |  |  |
<!-- end -->

## 10,000 processes

<!-- crowd -->
| | bproc | original | busybox | toybox | uutils | procs | somo | fuser | ss | lsfd |
|---|---|---|---|---|---|---|---|---|---|---|
| `ps aux` | **34.37** | 226.69 | 103.68 | 221.76 | refuses | 588.57 |  |  |  |  |
| `ps -ef` | **25.92** | 221.19 | 99.94 | 164.64 | 360.22 |  |  |  |  |  |
| `ps -eo pid,args` | **17.52** | 197.17 | 94.97 | 129.32 | 202.33 |  |  |  |  |  |
| `ps -p` | **0.48** | 188.14 |  | 83.78 | 269.42 |  |  |  |  |  |
| `pgrep -f` | **21.74** | 209.11 |  | 132.94 | 318.38 |  |  |  |  |  |
| `pgrep -x` | **14.87** | 208.11 |  | 91.70 | 319.67 |  |  |  |  |  |
| `ss -ltnp` | **22.53** | 118.47 |  | 138.21 |  |  | 184.02 |  |  |  |
| `lsof one port` | **21.93** | 224.29 |  |  |  |  |  | 216.27 | 124.14 | 784.31 |
<!-- end -->

## 10,000 processes on a single core

Without other processors bproc reads everything itself, and its lead on a crowd is gone where a rival reads less.

<!-- one -->
| | bproc | original | busybox | toybox | uutils | procs | somo | fuser | ss | lsfd |
|---|---|---|---|---|---|---|---|---|---|---|
| `ps aux` | 144.24 | 223.15 | **103.18** | 222.67 | refuses | 596.48 |  |  |  |  |
| `ps -ef` | **102.39** | 220.24 | **103.40** | 160.92 | 357.53 |  |  |  |  |  |
| `ps -eo pid,args` | **55.73** | 195.64 | 93.86 | 129.56 | 200.88 |  |  |  |  |  |
| `ps -p` | **0.37** | 186.87 |  | 82.78 | 270.75 |  |  |  |  |  |
| `pgrep -f` | **81.84** | 207.97 |  | 133.19 | 321.67 |  |  |  |  |  |
| `pgrep -x` | **39.84** | 211.75 |  | 90.93 | 321.10 |  |  |  |  |  |
| `ss -ltnp` | **76.69** | 118.50 |  | 135.99 |  |  | 180.74 |  |  |  |
| `lsof one port` | **75.65** | 219.76 |  |  |  |  |  | 207.21 | 118.04 | 760.61 |
<!-- end -->

## 10,000 sockets

<!-- net -->
| | bproc | original | busybox | toybox | somo | fuser | ss | lsfd |
|---|---|---|---|---|---|---|---|---|
| `ss -ltnp` | **15.79** | 38.32 |  | 144.09 | 60.94 |  |  |  |
| `ss -tan` | **9.65** | 17.26 | 28.64 | 28.24 |  |  |  |  |
| `lsof one port` | **14.50** | 85.43 |  |  |  | 39.95 | 39.62 | 140.29 |
| `lsof -nP -i` | **38.68** | 99.50 |  |  |  |  |  | 183.25 |
<!-- end -->

## What the rows compare

- `lsof one port` is `lsof -nP -iTCP:3000 -sTCP:LISTEN`. The others in that row answer the same question in their own way: `fuser 3000/tcp`, `ss -ltnp sport = :3000` and `lsfd` with a filter.
- BusyBox has fewer columns: its `ps aux` here is user, pid, vsz, rss, tty, stat and args, without processor time, start or shares. So it reads two files per process where bproc and the original need `status` as well, for the `L` in `STAT`.
- A call that shows less isn't the same work, so these two losses say little about speed. They count as losses all the same.
- toybox and BusyBox read `/proc/net`, which has neither the backlog of a listening socket nor the device a socket is bound to. `ss` and bproc show both.
- `procs` and `somo` print tables of their own, and `procs` measures processor use for 100 ms on purpose.

## Memory and size

| | peak memory, 100 processes | 10,000 processes | size on disk |
|---|---|---|---|
| bproc | 0.8 MB | 3.3 MB, in each of up to 8 copies | 0.70 MB for all tools |
| originals | 4.0 MB | 14.4 MB (`ps`) | 0.85 MB for these ten, plus their libraries |
| BusyBox 1.37.0 | 1.4 MB | 1.4 MB | 2.0 MB for all its tools |
| toybox 0.8.15 | 0.8 MB | 0.6 MB | 0.8 MB for all its tools |
| uutils procps f5a0147 | 4.9 MB | 32 MB | 3.1 MB for `ps` alone |
| procs 0.14.12 | 7.1 MB | 44 MB | 6.8 MB |
| somo 1.4.0 | 3.9 MB | 6.5 MB | 3.2 MB |

From 30 processes on, up to seven helpers in the same memory read the files for `ps`. With more than 800, and for the other tools with more than 200, bproc shares out the work among copies of itself, one per processor and at most 8. That is where most of its lead on a crowd comes from, and it costs more processor time in total. The table for a single core shows what is left without it.

## Left out

`bottom`, `btop` and `htop` show a live screen and can't print one list. uutils has no `ss`, `lsof` or `kill` in the version tested, and its `uptime` is in coreutils, which wasn't built. BusyBox in Debian has no `pgrep`.
