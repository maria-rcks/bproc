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

## What limits the lost rows

- **`ss -tan` with few sockets.** Nearly all of the time is one system call, in which the kernel walks through its 131,072 lists of connections: 3 of about 4 ms. A program can't split it. toybox gets there through `/proc/net/tcp`, which is a little quicker when they are empty, but doesn't say to which device a socket is bound.
- **`ps aux` on a quiet system.** Three files per process, where BusyBox reads two. The third, `status`, is needed for locked memory in `STAT`.
- **`free`.** About as many system calls and page faults as toybox. What is left is the start of the process, and the two trade places from round to round, also with blibc.
