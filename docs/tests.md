# Tests

Run `python3 test/top-terminal.py ./bproc` as an ordinary user with the stock Debian top configuration. It compares the table for three sleeping processes on a pipe and a pseudo-terminal and fails on any handover.

Run `python3 test/diag.py ./bproc` on Linux x86-64 with user namespaces, seccomp and Debian `ss`. It compares empty and populated socket tables in a private network namespace. The test runs bproc without an original in its root directory and blocks each request format in turn to check both the combined TCP dump and separate IPv4 and IPv6 dumps.

Run `python3 test/pgrep-ancestors.py ./bproc` on Linux with user namespaces and Debian `pgrep`. It compares the output, errors and status for a shell, its child and a matching peer in a private root. Only the fixture processes appear in its `/proc`. The cases cover ancestor exclusion, state lists and repeated state options. For a missing state argument, the standalone program returns the same status and diagnostic without the full procps help page.

The following tests need root in a throwaway container of Debian 13 with the originals, because they make processes, users and sockets that hold still:

```sh
musl-gcc -O1 -static -s -o /tmp/zoo-wait test/wait.c      # outside, then copy it into the container
useradd -u 1000 -m dev; useradd -u 1001 -m averylongusername
python3 test/zoo.py & sleep 4
for t in ps ss lsof pgrep kill free uptime; do python3 test/same.py ./bproc test/$t.txt; done
python3 test/mounts.py ./bproc; python3 test/disks.py ./bproc 1 60; python3 test/top.py ./bproc 1 60; python3 test/wrong.py ./bproc 1 60
python3 test/chars.py ./bproc; python3 test/logins.py ./bproc
```

| | |
|---|---|
| `test/same.py`: 4,537 calls in several languages and widths, output, errors and status | no difference in the 3,221 answered here, except that a share of the processor may move between two calls |
| `test/mounts.py`: fixed and random rows of mounts, each in a mount space of its own, with and without the newer kernel calls | no difference in the last 1,962 steps: output, status and mount table |
| `test/disks.py`: what `mount` and `umount` do without an original, beside the original: disks, labels, fixed and random fstabs, `-a`, `-R` | 1,092 of 1,092 steps the same, 268 refused |
| The same, with 167 rows that have to be refused: members of RAID and LVM, two disks of one name, damaged fstabs, mounts over each other; and an original in 7 other folders, in 6 forms | 167 of 167 refused, 42 of 42 |
| `test/fuzz.py pgrep`, random patterns | no difference in 11,061 |
| `test/fuzz.py ps`, random options | 4 kinds of difference in more than 240,000 calls, all fixed or handed over; none in the 15,275 since the last fix |
| `test/fuzz.py numbers`: every option and variable that takes a number, with 25 to 38 spellings of it each: by eights and sixteens, with signs, blanks and letters, empty, and past 32 and 64 bits | no difference in 4,156. Only a plain number without a zero in front is answered here |
| `test/crowd.sh`, its last part: nine calls with 12 limits on memory each (`ulimit -v`, 1.3 to 12 MB), among 600 and 3,000 processes | the right answer every time, or the original's with the same limit. With 1.3 MB, hardly more than the program itself, it says "out of memory" and ends with 127, which counts as right |
| `test/kills.py killall`: 110 fixed calls and random ones on January 1, 2027. The original runs with `-e`, and where bproc hits more, the original has to hit the same ones without it | the same processes got the same signal in all of them |
| A target of `killall` or `pkill` that ends between the look and the signal, while a bystander gets its number, forced by slowing down the system calls | the bystander lived 10 of 10 times. With Debian's `pkill`, and with bproc's before it used pidfds, it died 10 of 10 times |
| `pmap` and `pwdx` beside the originals: 2,388 calls for a static program, Python, odd mappings, other users' processes and wrong words, in two languages | the same in 2,378, without the lines of libraries that the original itself shares. In the other 10 it prints a control character from a file's name |
| `test/kills.py`: real signals to made-up processes, 230 fixed calls and random ones, with signals in every place and spelling, in five languages and with command lines past 128 KiB | the same processes got the same signal in all 1,338 calls of the last run |
| `test/chars.py`: every character there is, in command lines, as `ps` and `pgrep` print it, in C and C.UTF-8 | no difference in 1,112,063 characters |
| `test/cut.py`: where a command line past 128 KiB is cut, in `pgrep` | 640 of 640 |
| `test/top.py`: `top -b` on a made-up `/proc`, in which every number is chosen: fixed and random processes, one frame and two | no difference in 2,289 runs with three seeds, 2,094 of them answered here |
| `test/wrong.py`: wrong calls without an original, beside the original: the status and whether a bystander lives | 3,771 calls with two seeds end like the original, 2,739 with 127, none wrong |
| All forms of `lsof`, `ss`, `ps` and `pgrep` once more with the long numbers of a machine that has run for months: sockets with nine digits (`test/numbers.c`), processes with seven | no difference in 3,859 calls, 2,703 of them answered here |
| `test/logins.py`: which sessions of systemd `uptime` counts | 30 of 30 |
| `test/crowd.sh`: 10,000 processes and 10,000 sockets | 105 of 105, in three crowds |
| `test/alone.sh`: a system without originals and without `/proc`, with stripped and unreadable copies, and mounting there, also from fstab, by label and by the look of the disk | 83 of 83, with musl and with blibc |
| `test/edges.py`: pipes nobody reads, a full disk, few open files, threads instead of processes | no difference in 279 calls, 154 of them answered here |
| `test/handover.py`: the original as a program, a wrapper, packed or unreadable; copies, links and scripts of bproc in its place; wrappers that call themselves, compared with a system without bproc; calls inside each other up to 260 deep | 298 of 298, with musl and with blibc |
| `test/old-cpu.sh`: a processor without AVX2, where the originals run | 10 of 10 |
| `ps` and `pgrep` where no helper and no copy can be made: a user at `ulimit -u 1`, a full `pids` cgroup, `clone` and `pipe2` refused by seccomp, the first and the last also with `ss -ltnp`, each with 90 and 1,000 processes | no difference, and nothing on standard error |
| `ps` with helpers that are killed at work, 200 processes | complete in all 15 calls, in 4 to 19 ms |

Whenever a call differs, the tests keep it with both outputs and what `/proc` said. With an ordinary user `lsof` hands over most lists.

Not tested: other architectures, SELinux, real hardware, kernels other than Linux 7.0, and languages other than C, C.UTF-8, American English and German. When one that isn't English may be installed, every tool but `ss` and `lsof` hands over, because words, dates and decimal points change. If a setting names a language that isn't there, everything stays in C, as in the original.
