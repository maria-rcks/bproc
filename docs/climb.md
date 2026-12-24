# Climbing

What was tried for speed and what came of it. Milliseconds are medians from `bench/run.py`. Two runs without a change differ by 18% in the median row on the quiet system (at worst 121%), 3% on a crowd (38%) and 9% with many sockets (17%). So a quiet row counts only against a rival that took turns with it: `ss -tan` went from 1.9 times toybox's time to 1.1 times.

| | Row | Before | After | |
|---|---|---|---|---|
| start | `ps aux`, 100 and 10,000 processes | | 2.67, 156 | reads only the files that a call needs. The original also reads `environ`, and `status` where nothing shows it |
| ask the kernel for listening TCP sockets without "closed" ones | `ss -ltnp`, quiet | 9.56 | 2.09 | kept. With "closed" among the states, the kernel walks through its table of connections and finds nothing |
| ask for both families at once, in the older form of the request | `ss -tan`, quiet | 7.17 | 4.86 | kept: one walk instead of two |
| smaller first buffers, leave without freeing | `uptime`, `free` | 0.19, 0.20 | level with toybox | kept, though the win is within the noise |
| copies of the program that read `/proc` side by side | `ps aux`, 10,000 | 158 | 41 | kept. From 200 processes on, at most 8 copies |
| the same | `pgrep -f`, `lsof` for one port, `ss -ltnp`, 10,000 | 97, 83, 87 | 25, 26, 26 | kept |
| more copies for fewer processes, 25 to 60 each instead of 100 | `ps aux`, 99 processes | 3.89 | 4.24 to 3.68 | undone: from 40 down it gets slower, 60 is within the noise |
| blibc 7823c53 in place of musl | `ps aux`, `ps -ef`, `pgrep -f`, `ss -tan`, `lsof -i`, quiet | 3.00, 1.64, 0.77, 3.86, 6.07 | 2.91, 1.57, 0.71, 3.71, 5.80 | 3 to 8% faster in all ten pairs, level for `uptime`, `free` and `kill`, 75 KB larger. Works with `MUSL=`; musl stays the default. It turns none of the lost rows |

The last two were measured on a busier machine than the rest, so compare only within a line.

| **a correction:** also asking for sockets that are bound and no more, as `ss -a` does on newer kernels | `ss -tan`, few sockets | 3.0 to 3.1 | 4.0 to 4.2 | kept: the answer was wrong without it. The kernel walks one more table |

## The second round, with Blood 0.0.22

Two runs of 300 to 1,500 rounds in turns, on 16 cores. Compare within a line.

| What | Row | Before | After | Best rival |
|---|---|---|---|---|
| fewer pages at the start: a heap of its own in the program's zeroed memory, what the runtime keeps per thread as ordinary data, the usual code in one place (`build/order.txt`), rare buffers from the kernel | `free -m` | 0.152, 0.184 | 0.124, 0.153 | toybox 0.143, 0.172 |
| | `uptime` | 0.159, 0.196 | 0.133, 0.168 | toybox 0.153, 0.189 |
| | `mount` | 0.223, 0.268 | 0.160, 0.198 | toybox 0.246, 0.296 |
| | `kill -0` | 0.139, 0.172 | 0.115, 0.144 | toybox 0.136, 0.169 |
| up to seven helpers in the same memory read the files, from 30 to 800 processes, while the program writes the rows (`build/hands.c`) | `ps aux`, 100 processes | 2.52, 2.23 | 1.43, 1.16 | BusyBox 1.97, 1.75 |
| | `ps -ef`, 100 processes | 1.58, 1.34 | 0.95, 0.77 | BusyBox 1.72, 1.42 |

BusyBox 1.38 came out in between and starts faster than 1.37: in the final tables `uptime`, `mount` and `kill -0` are 3 to 4% ahead of it, which counts as level.

A program that does nothing took 0.089 and 0.110 ms in the first four rows. Each page touched at the start costs 2 to 3 µs there: `free` went from 22 to 15, `kill -0` from 18 to 12.

The helpers were first tried so that the program waited for all of them and then wrote the rows. That was quick only when nothing else ran in between: next to the original and toybox it was level with BusyBox. A timeline of one call showed 214 µs before the helpers started, 400 for reading and 218 for writing. Now they start right after the list of processes is known, the rows are written while they read, the time of the start comes from two clocks instead of `/proc/stat`, and a short list gets a short buffer.

How much helpers bring depends on how free the processors are. On a machine whose other guests took 42% of the busy time, a call took 1.47 ms with helpers, 2.3 without and 1.96 with BusyBox; at 57% it was 2.02, 2.8 and 2.15. Three helpers were as good as four to six in all states. Two other ways were tried there: helpers that make one another, which was slower by up to a fifth, and waiting for a slow helper, which was level at best. Now the program reads itself what a helper has not finished, so one that was killed does no harm either.

With 330 and 700 processes helpers were level with whole copies of the program or up to 12% faster. Copies take over at 800, where writing the rows is worth sharing too.

## What limits the lost rows

- **`ss -tan` with few sockets.** The kernel lists sockets that are bound and no more only while it walks through all of its tables, and it clears 200 bytes for each of 327,680 lists on the way: 7 ms with 32 GB of memory, against 2.4 ms for all of toybox's call. toybox and BusyBox read `/proc/net/tcp`, which leaves those sockets out. Whether there are any can't be told before: the count in `/proc/net/sockstat` covers all containers of the machine at once, and the one per container leaves out the kernel's own sockets.
- **`ps aux` on a single core.** Three files per process, where BusyBox reads two and prints fewer columns. The third, `status`, is needed for the `L` in `STAT`. `Mlocked` in `/proc/meminfo` can't replace it: it misses memory that is locked but not touched yet, memory that a virtual machine or a device pins, and for a while also a few pages that were only just locked. Of the whole call 89% is the kernel's work, so there is little left to save in the program.
