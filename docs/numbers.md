# Numbers

[Earlier results with the previous set of competitors](https://github.com/maria-rcks/bproc/blob/c7cdd3166d6dd14562c495d119b9fec51c66172c/docs/numbers.md)

Median time of a whole call in milliseconds, from start to end, output to `/dev/null`. Each round has an order of its own, so that no program always runs after the same one: 150 rounds on the quiet system, 11 with 10,000 sockets, 7 with 10,000 processes. All of that was done twice, one after the other, and the tables show the mean of both. Measured on December 26, 2026 on a virtual machine with 4 cores of an AMD EPYC and Linux 7.0, in containers with Debian 13 (13.8: `procps 2:4.0.4-9`, `iproute2 6.15.0-1`, `lsof 4.99.4+dfsg-2`, `psmisc 23.7-2`, `util-linux 2.41.5-0+deb13u1`, `mount 2.41.5-0+deb13u1`) and static `BusyBox 1.36.1`, with `--pids-limit 20000` so the 10,000-process crowd fits under systemd's default task limit. `bproc` was built from commit `c7cdd31` with Blood 0.0.22, clang 18, lld 18 and musl. Other guests of the machine took 0.5% of the processor time over the whole run (`466` of `87,101` ticks in `/proc/stat`). Compare within a row.

**Won, tied and lost.** bproc is compared with the best of all others in its row. A row is won or lost only when both measurements agree and the gap is wider than what bproc or that rival moved between them, and at least 3%. In the middle row they moved by 36% on the quiet system, 14% with 10,000 processes, 7% on a single core and 13% with 10,000 sockets, and at worst by 56% (`small`), 27% (`crowd`), 25% (`one`) and 14% (`net`). On the quiet system all programs became faster together from the first to the second measurement, so five rows there (`ps aux`, `ps -ef`, `free -m`, `uptime`, `mount`) count as tied although bproc was ahead both times; `ps -ef` on a single core also counts as tied against BusyBox. Against the Debian 13 originals (`procps`, `iproute2`, `lsof`, `util-linux`) and Debian's `fuser`, `ss` and `lsfd`, bproc is faster in every row. Bold is the winner, or both in a tie.

Raw results are in [numbers.jsonl](numbers.jsonl). The historical 150-round runs used sorted observation 76. The timer now averages observations 75 and 76 and keeps fractional microseconds. The individual samples needed to recompute the old medians are unavailable. `bench/all.sh RIVALS` repeats the measurements, and `bench/page.py` makes these tables, the picture and the count in the README from them.

## A quiet system: about 100 processes, 200 sockets

<!-- small -->
| | bproc | original | busybox | fuser | ss | lsfd |
|---|---|---|---|---|---|---|
| `ps aux` | **1.00** | 4.44 | **1.35** |  |  |  |
| `ps -ef` | **0.77** | 4.07 | **1.27** |  |  |  |
| `ps -eo pid,args` | **0.62** | 3.62 | 1.19 |  |  |  |
| `ps -p` | **0.35** | 3.70 |  |  |  |  |
| `pgrep -f` | **0.90** | 3.60 |  |  |  |  |
| `pgrep -x` | **0.69** | 4.08 |  |  |  |  |
| `ss -ltnp` | **2.24** | 7.21 |  |  |  |  |
| `ss -tan` | 3.05 | 7.17 | **1.73** |  |  |  |
| `lsof one port` | **2.23** | 14.61 |  | 5.34 | 6.75 | 15.48 |
| `lsof -nP -i` | **3.68** | 15.03 |  |  |  | 13.83 |
| `free -m` | **0.17** | 0.70 | **0.28** |  |  |  |
| `uptime` | **0.16** | 0.64 | **0.25** |  |  |  |
| `mount` | **0.21** | 0.78 | **0.30** |  |  |  |
| `kill -0` | **0.11** | 0.33 | 0.19 |  |  |  |
<!-- end -->

## 10,000 processes

<!-- crowd -->
| | bproc | original | busybox | fuser | ss | lsfd |
|---|---|---|---|---|---|---|
| `ps aux` | **74.25** | 342.69 | 162.71 |  |  |  |
| `ps -ef` | **58.10** | 279.01 | 130.91 |  |  |  |
| `ps -eo pid,args` | **29.27** | 231.97 | 115.72 |  |  |  |
| `ps -p` | **0.49** | 199.23 |  |  |  |  |
| `pgrep -f` | **31.11** | 224.28 |  |  |  |  |
| `pgrep -x` | **21.38** | 252.59 |  |  |  |  |
| `ss -ltnp` | **41.20** | 151.35 |  |  |  |  |
| `lsof one port` | **42.24** | 276.61 |  | 266.83 | 162.66 | 1013.49 |
<!-- end -->

## 10,000 processes on a single core

Without other processors bproc reads everything itself, and its lead on a crowd is gone where a rival reads less.

<!-- one -->
| | bproc | original | busybox | fuser | ss | lsfd |
|---|---|---|---|---|---|---|
| `ps aux` | 172.68 | 280.84 | **129.19** |  |  |  |
| `ps -ef` | **134.13** | 281.26 | **131.26** |  |  |  |
| `ps -eo pid,args` | **76.00** | 250.82 | 130.18 |  |  |  |
| `ps -p` | **0.43** | 254.67 |  |  |  |  |
| `pgrep -f` | **88.72** | 255.61 |  |  |  |  |
| `pgrep -x` | **51.05** | 268.56 |  |  |  |  |
| `ss -ltnp` | **88.14** | 136.36 |  |  |  |  |
| `lsof one port` | **85.64** | 254.31 |  | 246.82 | 139.15 | 929.79 |
<!-- end -->

## 10,000 sockets

<!-- net -->
| | bproc | original | busybox | fuser | ss | lsfd |
|---|---|---|---|---|---|---|
| `ss -ltnp` | **24.44** | 57.65 |  |  |  |  |
| `ss -tan` | **18.50** | 32.48 | 37.92 |  |  |  |
| `lsof one port` | **25.14** | 125.47 |  | 61.56 | 56.61 | 221.68 |
| `lsof -nP -i` | **61.87** | 138.68 |  |  |  | 255.71 |
<!-- end -->

## Repeating the process lookups

The benchmark also covers `pidof` (one name, an absolute executable path, two names and one result), `pstree` (compact and with PIDs) and `pwdx`. In a prepared benchmark environment with uv, `uv run --offline --no-project python -B /w/bench/run.py small 150 --lookups` selects those rows and `pgrep -x`. The tables above predate the added rows.

The root of the tree is the process that started the workers. The runner compares output and exit status before timing and checks that bproc answered itself. For competing implementations of `pidof`, PID order can differ but the numbers and their multiplicities must match. A different single PID under `-s` disqualifies that result. The JSON records executable bytes without shared libraries, peak resident KiB, median and slowest microseconds. Set `BPROC_BIN`, `BPROC_ORIGINAL` and `BPROC_BASELINE` to directories of applets for bproc, the reference and an optional older build. Each `--compare NAME DIR` adds lookup commands found in DIR. Missing rivals are skipped. Pass the JSON lines to `bench/table.py` to see the range of medians and the highest RSS for each tool.

## What the rows compare

- `lsof one port` is `lsof -nP -iTCP:3000 -sTCP:LISTEN`. The others in that row answer the same question in their own way: `fuser 3000/tcp`, `ss -ltnp sport = :3000` and `lsfd` with a filter.
- BusyBox has fewer columns: its `ps aux` here is user, pid, vsz, rss, tty, stat and args, without processor time, start or shares. So it reads two files per process where bproc and the original need `status` as well, for the `L` in `STAT`.
- A call that shows less isn't the same work, so this loss says little about speed, and neither does `ss -tan`, see the next point. They count as losses all the same.
- BusyBox reads `/proc/net`, which has neither the backlog of a listening socket, nor the device a socket is bound to, nor sockets that are bound and no more. `ss` and bproc show all of that.

## Memory and size

| | peak memory, 100 processes | 10,000 processes | size on disk |
|---|---|---|---|
| bproc | 0.9 MB | 3.6 MB, in each of up to 4 copies on this host (up to 8 on >=8 cores) | 0.93 MB for all tools |
| originals | 4.0 MB | 14.5 MB (`ps`) | 0.95 MB for these ten, plus their libraries |
| BusyBox 1.36.1 | 1.7 MB | 1.7 MB | 2.1 MB for all its tools |

From 30 processes on, up to seven helpers in the same memory read the files for `ps`. With more than 800, and for the other tools with more than 200, bproc shares out the work among copies of itself, one per processor and at most 8. That is where most of its lead on a crowd comes from, and it costs more processor time in total. The table for a single core shows what is left without it.

## Left out

`bottom`, `btop` and `htop` show a live screen and can't print one list. Optional third-party static rivals (`toybox`, `uutils`, `procs`, `somo`) were not installed on this machine and are omitted from these tables. BusyBox in this static build has no `pgrep`.
