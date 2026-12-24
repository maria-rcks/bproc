# Numbers

Median time of a whole call in milliseconds, from start to end, output to `/dev/null`. Each round has an order of its own, so that no program always runs after the same one: 150 rounds on the quiet system, 11 with 10,000 sockets, 7 with 10,000 processes. All of that was done twice, one after the other, and the tables show the mean of both. Measured on December 24, 2026 on a virtual machine with 16 cores of an AMD EPYC and Linux 7.0, in containers with Debian 13. This machine is slower than the one of the tables before, so compare within a row. Up to December 23 the order only moved on by one each round, so bproc always ran right after `procs`, which sleeps for 100 ms and leaves the processors cold.

**Won, tied and lost.** bproc is compared with the best of all others in its row. A row is won or lost only when both measurements agree and the gap is wider than what bproc or that rival moved between them, and at least 3%. In the middle row they moved by 5% on the quiet system, 8% with 10,000 processes, also on a single core, and 12% with 10,000 sockets, and at worst by 42%. That was `ss -tan`, on a machine with other guests. Bold is the winner, or both in a tie.

Raw results are in [numbers.jsonl](numbers.jsonl). `bench/all.sh RIVALS` repeats all of it, and `bench/page.py` makes these tables, the picture and the count in the README from it.

## A quiet system: about 100 processes, 200 sockets

<!-- small -->
| | bproc | original | busybox | toybox | uutils | procs | somo | fuser | ss | lsfd |
|---|---|---|---|---|---|---|---|---|---|---|
| `ps aux` | **2.36** | 10.07 | 3.77 | 6.47 | refuses | 124.75 |  |  |  |  |
| `ps -ef` | **1.92** | 9.54 | 3.56 | 4.59 | 22.51 |  |  |  |  |  |
| `ps -eo pid,args` | **1.47** | 8.06 | 3.08 | 3.84 | 10.90 |  |  |  |  |  |
| `ps -p` | **0.71** | 8.01 |  | 2.90 | 15.76 |  |  |  |  |  |
| `pgrep -f` | **2.43** | 9.18 |  | 6.23 | 17.20 |  |  |  |  |  |
| `pgrep -x` | **1.70** | 8.42 |  | 4.49 | 16.36 |  |  |  |  |  |
| `ss -ltnp` | **3.38** | 21.80 |  | 9.90 |  |  | 52.41 |  |  |  |
| `ss -tan` | 12.70 | 25.46 | 8.05 | **6.80** |  |  |  |  |  |  |
| `lsof one port` | **3.62** | 24.77 |  |  |  |  |  | 12.93 | 23.48 | 38.78 |
| `lsof -nP -i` | **11.97** | 26.49 |  |  |  |  |  |  |  | 33.46 |
| `free -m` | **0.56** | 2.08 | 0.66 | 0.64 | 1.25 |  |  |  |  |  |
| `uptime` | **0.62** | 2.10 | **0.65** | 0.70 |  |  |  |  |  |  |
| `mount` | **0.71** | 2.33 | **0.73** | 1.00 |  |  |  |  |  |  |
| `kill -0` | **0.43** | 1.09 | **0.45** | 0.54 |  |  |  |  |  |  |
<!-- end -->

## 10,000 processes

<!-- crowd -->
| | bproc | original | busybox | toybox | uutils | procs | somo | fuser | ss | lsfd |
|---|---|---|---|---|---|---|---|---|---|---|
| `ps aux` | **69.84** | 463.92 | 216.86 | 409.76 | refuses | 1294.28 |  |  |  |  |
| `ps -ef` | **48.25** | 493.36 | 229.40 | 305.29 | 936.63 |  |  |  |  |  |
| `ps -eo pid,args` | **31.64** | 451.83 | 196.60 | 266.42 | 561.86 |  |  |  |  |  |
| `ps -p` | **0.82** | 393.48 |  | 156.74 | 641.43 |  |  |  |  |  |
| `pgrep -f` | **42.45** | 449.86 |  | 255.06 | 746.25 |  |  |  |  |  |
| `pgrep -x` | **29.01** | 456.25 |  | 165.88 | 747.84 |  |  |  |  |  |
| `ss -ltnp` | **44.92** | 254.58 |  | 271.62 |  |  | 454.39 |  |  |  |
| `lsof one port` | **44.36** | 477.74 |  |  |  |  |  | 419.19 | 248.89 | 1876.09 |
<!-- end -->

## 10,000 processes on a single core

Without other processors bproc reads everything itself, and its lead on a crowd is gone where a rival reads less.

<!-- one -->
| | bproc | original | busybox | toybox | uutils | procs | somo | fuser | ss | lsfd |
|---|---|---|---|---|---|---|---|---|---|---|
| `ps aux` | 270.80 | 476.31 | **208.70** | 398.26 | refuses | 1331.26 |  |  |  |  |
| `ps -ef` | **187.19** | 465.27 | 204.70 | 286.23 | 935.73 |  |  |  |  |  |
| `ps -eo pid,args` | **95.18** | 415.64 | 184.22 | 244.67 | 539.73 |  |  |  |  |  |
| `ps -p` | **0.50** | 382.56 |  | 146.72 | 615.04 |  |  |  |  |  |
| `pgrep -f` | **121.96** | 440.19 |  | 251.28 | 729.03 |  |  |  |  |  |
| `pgrep -x` | **67.30** | 430.02 |  | 158.49 | 724.91 |  |  |  |  |  |
| `ss -ltnp` | **132.26** | 234.23 |  | 270.48 |  |  | 409.55 |  |  |  |
| `lsof one port` | **138.81** | 477.65 |  |  |  |  |  | 420.65 | 244.77 | 1845.38 |
<!-- end -->

## 10,000 sockets

<!-- net -->
| | bproc | original | busybox | toybox | somo | fuser | ss | lsfd |
|---|---|---|---|---|---|---|---|---|
| `ss -ltnp` | **32.62** | 101.73 |  | 234.51 | 183.81 |  |  |  |
| `ss -tan` | **27.88** | 50.90 | 75.36 | 54.14 |  |  |  |  |
| `lsof one port` | **31.94** | 212.88 |  |  |  | 88.95 | 102.46 | 386.28 |
| `lsof -nP -i` | **76.28** | 226.88 |  |  |  |  |  | 439.50 |
<!-- end -->

## What the rows compare

- `lsof one port` is `lsof -nP -iTCP:3000 -sTCP:LISTEN`. The others in that row answer the same question in their own way: `fuser 3000/tcp`, `ss -ltnp sport = :3000` and `lsfd` with a filter.
- BusyBox has fewer columns: its `ps aux` here is user, pid, vsz, rss, tty, stat and args, without processor time, start or shares. So it reads two files per process where bproc and the original need `status` as well, for the `L` in `STAT`.
- A call that shows less isn't the same work, so this loss says little about speed, and neither does `ss -tan`, see the next point. They count as losses all the same.
- toybox and BusyBox read `/proc/net`, which has neither the backlog of a listening socket, nor the device a socket is bound to, nor sockets that are bound and no more. `ss` and bproc show all of that.
- `procs` and `somo` print tables of their own, and `procs` measures processor use for 100 ms on purpose.

## Memory and size

| | peak memory, 100 processes | 10,000 processes | size on disk |
|---|---|---|---|
| bproc | 1.0 MB | 3.9 MB, in each of up to 8 copies | 0.92 MB for all tools |
| originals | 4.0 MB | 14.4 MB (`ps`) | 0.85 MB for these ten, plus their libraries |
| BusyBox 1.38.0 | 0.9 MB | 0.9 MB | 1.0 MB for all its tools |
| toybox 0.8.15 | 0.8 MB | 0.6 MB | 0.8 MB for all its tools |
| uutils procps 6c0579b | 3.1 MB | 34 MB | 3.1 MB for `ps` alone |
| procs 0.14.12 | 7.1 MB | 44 MB | 6.8 MB |
| somo 1.4.0 | 3.9 MB | 6.5 MB | 3.2 MB |

From 30 processes on, up to seven helpers in the same memory read the files for `ps`. With more than 800, and for the other tools with more than 200, bproc shares out the work among copies of itself, one per processor and at most 8. That is where most of its lead on a crowd comes from, and it costs more processor time in total. The table for a single core shows what is left without it.

## Left out

`bottom`, `btop` and `htop` show a live screen and can't print one list. uutils has no `ss`, `lsof` or `kill` in the version tested, and its `uptime` is in coreutils, which wasn't built. BusyBox in Debian has no `pgrep`.
