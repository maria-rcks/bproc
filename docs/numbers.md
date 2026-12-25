# Numbers

Median time of a whole call in milliseconds, from start to end, output to `/dev/null`. Each round has an order of its own, so that no program always runs after the same one: 150 rounds on the quiet system, 11 with 10,000 sockets, 7 with 10,000 processes. All of that was done twice, one after the other, and the tables show the mean of both. Measured on December 24, 2026 on a virtual machine with 16 cores of an AMD EPYC and Linux 7.0, in containers with Debian 13. Other guests of the machine took 2% of the processor time over the whole run. A limit of 10% was set beforehand; five runs before this one were over it, two of them complete, with 50% and 21%, and were not used. Compare within a row. Up to December 23 the order only moved on by one each round, so bproc always ran right after `procs`, which sleeps for 100 ms and leaves the processors cold.

**Won, tied and lost.** bproc is compared with the best of all others in its row. A row is won or lost only when both measurements agree and the gap is wider than what bproc or that rival moved between them, and at least 3%. In the middle row they moved by 21% on the quiet system, 4% with 10,000 processes, 5% on a single core and with 10,000 sockets, and at worst by 49%. On the quiet system all programs became faster together from the first to the second measurement, so four rows there count as tied although bproc was level or ahead both times. Bold is the winner, or both in a tie.

Raw results are in [numbers.jsonl](numbers.jsonl). The historical 150-round runs used sorted observation 76. The timer now averages observations 75 and 76 and keeps fractional microseconds. The individual samples needed to recompute the old medians are unavailable. `bench/all.sh RIVALS` repeats the measurements, and `bench/page.py` makes these tables, the picture and the count in the README from them.

## A quiet system: about 100 processes, 200 sockets

<!-- small -->
| | bproc | original | busybox | toybox | uutils | procs | somo | fuser | ss | lsfd |
|---|---|---|---|---|---|---|---|---|---|---|
| `ps aux` | **1.42** | 5.42 | 2.04 | 3.58 | refuses | 112.98 |  |  |  |  |
| `ps -ef` | **1.05** | 4.67 | 1.63 | 2.40 | 10.55 |  |  |  |  |  |
| `ps -eo pid,args` | **0.80** | 4.28 | 1.50 | 2.01 | 5.50 |  |  |  |  |  |
| `ps -p` | **0.49** | 4.54 |  | 1.68 | 7.99 |  |  |  |  |  |
| `pgrep -f` | **1.44** | 4.82 |  | 3.25 | 8.31 |  |  |  |  |  |
| `pgrep -x` | **1.06** | 5.03 |  | 2.75 | 9.25 |  |  |  |  |  |
| `ss -ltnp` | **2.05** | 14.16 |  | 4.61 |  |  | 27.27 |  |  |  |
| `ss -tan` | 6.71 | 14.54 | 2.34 | **2.14** |  |  |  |  |  |  |
| `lsof one port` | **2.07** | 13.69 |  |  |  |  |  | 5.67 | 13.73 | 15.59 |
| `lsof -nP -i` | **6.95** | 14.28 |  |  |  |  |  |  |  | 13.37 |
| `free -m` | **0.22** | 0.86 | 0.26 | **0.23** | 0.56 |  |  |  |  |  |
| `uptime` | **0.23** | 0.83 | 0.25 | **0.24** |  |  |  |  |  |  |
| `mount` | **0.24** | 0.89 | **0.27** | 0.34 |  |  |  |  |  |  |
| `kill -0` | **0.14** | 0.39 | **0.15** | 0.16 |  |  |  |  |  |  |
<!-- end -->

## 10,000 processes

<!-- crowd -->
| | bproc | original | busybox | toybox | uutils | procs | somo | fuser | ss | lsfd |
|---|---|---|---|---|---|---|---|---|---|---|
| `ps aux` | **37.37** | 252.39 | 120.71 | 250.27 | refuses | 788.31 |  |  |  |  |
| `ps -ef` | **29.30** | 252.98 | 121.19 | 181.64 | 510.33 |  |  |  |  |  |
| `ps -eo pid,args` | **19.53** | 229.08 | 112.84 | 152.17 | 265.47 |  |  |  |  |  |
| `ps -p` | **0.59** | 220.98 |  | 99.81 | 353.12 |  |  |  |  |  |
| `pgrep -f` | **22.80** | 267.08 |  | 154.03 | 428.82 |  |  |  |  |  |
| `pgrep -x` | **16.19** | 241.93 |  | 104.09 | 425.06 |  |  |  |  |  |
| `ss -ltnp` | **25.43** | 147.42 |  | 156.14 |  |  | 240.73 |  |  |  |
| `lsof one port` | **25.14** | 248.37 |  |  |  |  |  | 245.10 | 142.29 | 903.63 |
<!-- end -->

## 10,000 processes on a single core

Without other processors bproc reads everything itself, and its lead on a crowd is gone where a rival reads less.

<!-- one -->
| | bproc | original | busybox | toybox | uutils | procs | somo | fuser | ss | lsfd |
|---|---|---|---|---|---|---|---|---|---|---|
| `ps aux` | 161.22 | 252.32 | **119.99** | 253.23 | refuses | 804.49 |  |  |  |  |
| `ps -ef` | **108.47** | 252.69 | **122.55** | 183.60 | 524.59 |  |  |  |  |  |
| `ps -eo pid,args` | **64.09** | 220.07 | 108.96 | 144.66 | 265.25 |  |  |  |  |  |
| `ps -p` | **0.42** | 225.64 |  | 96.00 | 340.19 |  |  |  |  |  |
| `pgrep -f` | **86.12** | 242.19 |  | 155.53 | 414.80 |  |  |  |  |  |
| `pgrep -x` | **42.02** | 235.75 |  | 100.76 | 409.73 |  |  |  |  |  |
| `ss -ltnp` | **82.80** | 139.59 |  | 152.61 |  |  | 221.77 |  |  |  |
| `lsof one port` | **84.88** | 255.82 |  |  |  |  |  | 248.81 | 140.41 | 897.69 |
<!-- end -->

## 10,000 sockets

<!-- net -->
| | bproc | original | busybox | toybox | somo | fuser | ss | lsfd |
|---|---|---|---|---|---|---|---|---|
| `ss -ltnp` | **18.96** | 53.81 |  | 166.10 | 97.18 |  |  |  |
| `ss -tan` | **17.93** | 31.62 | 40.66 | 38.96 |  |  |  |  |
| `lsof one port` | **19.20** | 102.88 |  |  |  | 52.05 | 52.77 | 169.80 |
| `lsof -nP -i` | **48.25** | 114.94 |  |  |  |  |  | 206.08 |
<!-- end -->

## Repeating the process lookups

The benchmark also covers `pidof` (one name, an absolute executable path, two names and one result), `pstree` (compact and with PIDs) and `pwdx`. In a prepared benchmark environment with uv, `uv run --offline --no-project python -B /w/bench/run.py small 150 --lookups` selects those rows and `pgrep -x`. The tables above predate the added rows.

The root of the tree is the process that started the workers. The runner compares output and exit status before timing and checks that bproc answered itself. For competing implementations of `pidof`, PID order can differ but the numbers and their multiplicities must match. A different single PID under `-s` disqualifies that result. The JSON records executable bytes without shared libraries, peak resident KiB, median and slowest microseconds. Set `BPROC_BIN`, `BPROC_ORIGINAL` and `BPROC_BASELINE` to directories of applets for bproc, the reference and an optional older build. Each `--compare NAME DIR` adds lookup commands found in DIR. Missing rivals are skipped. Pass the JSON lines to `bench/table.py` to see the range of medians and the highest RSS for each tool.

## What the rows compare

- `lsof one port` is `lsof -nP -iTCP:3000 -sTCP:LISTEN`. The others in that row answer the same question in their own way: `fuser 3000/tcp`, `ss -ltnp sport = :3000` and `lsfd` with a filter.
- BusyBox has fewer columns: its `ps aux` here is user, pid, vsz, rss, tty, stat and args, without processor time, start or shares. So it reads two files per process where bproc and the original need `status` as well, for the `L` in `STAT`.
- A call that shows less isn't the same work, so this loss says little about speed, and neither does `ss -tan`, see the next point. They count as losses all the same.
- toybox and BusyBox read `/proc/net`, which has neither the backlog of a listening socket, nor the device a socket is bound to, nor sockets that are bound and no more. `ss` and bproc show all of that.
- `procs` and `somo` print tables of their own, and `procs` measures processor use for 100 ms on purpose.

## Memory and size

| | peak memory, 100 processes | 10,000 processes | size on disk |
|---|---|---|---|
| bproc | 0.9 MB | 3.8 MB, in each of up to 8 copies | 0.93 MB for all tools |
| originals | 4.0 MB | 14.4 MB (`ps`) | 0.85 MB for these ten, plus their libraries |
| BusyBox 1.38.0 | 0.9 MB | 0.9 MB | 1.0 MB for all its tools |
| toybox 0.8.15 | 0.8 MB | 0.6 MB | 0.8 MB for all its tools |
| uutils procps 6c0579b | 3.1 MB | 34 MB | 3.1 MB for `ps` alone |
| procs 0.14.12 | 7.1 MB | 44 MB | 6.8 MB |
| somo 1.4.0 | 3.9 MB | 6.5 MB | 3.2 MB |

From 30 processes on, up to seven helpers in the same memory read the files for `ps`. With more than 800, and for the other tools with more than 200, bproc shares out the work among copies of itself, one per processor and at most 8. That is where most of its lead on a crowd comes from, and it costs more processor time in total. The table for a single core shows what is left without it.

## Left out

`bottom`, `btop` and `htop` show a live screen and can't print one list. uutils has no `ss`, `lsof` or `kill` in the version tested, and its `uptime` is in coreutils, which wasn't built. BusyBox in Debian has no `pgrep`.
