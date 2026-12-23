# bproc

The Linux tools that look at processes, sockets and memory, as one small static program in [Blood](https://blood-lang.org). It answers to `ps`, `ss`, `lsof`, `free`, `kill`, `pgrep`, `pkill` and `uptime` with the output, order, errors and exit codes of Debian 13's own tools, and hands every form it doesn't know to them.

Early work: try it beside the originals before you rely on it.

## Build

Linux x86-64 needs Blood 0.0.19, clang 16 or newer, lld and musl's development files (`musl-tools` on Debian and Ubuntu).

```sh
./build.sh                        # makes ./bproc
./bproc ps aux
ln -s "$PWD/bproc" ~/bin/ps       # or start it through a link with the tool's name
```

The originals stay where they are. bproc looks for them in `/usr/bin`, `/bin`, `/usr/sbin` and `/sbin`, and knows itself by a mark at the start of the file that survives `strip`, so it never starts another copy of itself, also without `/proc`. A file there that may be started but not read is passed over. On a system that has no original, an unknown form ends with a message and status 127. A processor without AVX2 gets the originals for everything.

`BPROC_WHY=1` says why a call was handed over. `BLOOD_TOOLS_OFF=1` hands over everything.

## What it answers

| | Answered here | Handed over |
|---|---|---|
| `ps` | `aux`, `-ef` and the other usual formats and their mixtures, `-o` with 149 words, `--sort`, trees, selection by process, parent, user, group, session, terminal and name, `--cols`, `w`, `e` | threads (`-L`, `-T`, `H`, `m`), `-O`, trees with `--sort`, SELinux, systemd and container words, `%p` codes, `--help`, every wrong call |
| `ss` | `-t` and `-u` with `-n`, and `-l -a -p -H -4 -6`, `state`, filters by port and IPv4 address | everything without `-n`, UNIX and other sockets, `-e -i -m -o -s`, output to a terminal |
| `lsof` | `-i` in all its forms with numbers, `-sTCP:`, `-t`, `-F`, and `-a` with `-p`, `-u`, `-c`; `-d` with `cwd`, `rtd` and `txt` | files by name, `-p` alone, `+D`, `-U`, `-R`, host names that aren't in `/etc/hosts` |
| `pgrep`, `pkill` | names, `-f`, `-x`, `-i`, `-v`, `-n`, `-o`, `-c`, `-l`, `-a`, `-d`, `-e`, `-P -u -U -G -g -s -r`, signals | `-t`, `-w`, `-A`, `-O`, `-F`, and patterns with a meaning of their own in glibc |
| `kill` | a signal by name or number, and plain process numbers | groups, `0`, `-1`, lists of signals |
| `free` | all options | wrong calls, `--help` |
| `uptime` | alone, `-p`, `-s` | wrong calls, `--help` |

`top`, `mount`, `umount`, `watch`, `pstree`, `fuser`, `lsblk`, `findmnt`, `netstat`, `setsid`, `flock`, `renice`, `ionice`, `taskset` and `vmstat` are names it knows and hands over for now.

`pkill` and `kill` can't be taken back. A pattern that might match more here than in the original goes to the original, before anything was sent.

## Numbers

Milliseconds per call, median, against the original and the fastest other program that answers the same question:

| | bproc | original | best other |
|---|---|---|---|
| `ps aux`, 100 processes | 2.5 | 4.8 | **1.8** BusyBox, with fewer columns |
| `ps aux`, 10,000 processes | **38** | 249 | 121 BusyBox, with fewer columns |
| `ps -p`, 10,000 processes | **0.67** | 208 | 101 toybox |
| `pgrep -f`, 10,000 processes | **24** | 230 | 147 toybox |
| `lsof -nP -iTCP:3000 -sTCP:LISTEN`, 100 processes | **1.1** | 12 | 4.1 fuser |
| the same, 10,000 processes | **24** | 235 | 128 ss |
| `ss -ltnp`, 100 processes | **1.6** | 9.1 | 4.8 toybox |
| `ss -tan`, 200 sockets | 2.7 | 8.0 | **2.0** toybox, without backlog and device |
| `ss -tan`, 10,000 sockets | **11** | 23 | 32 BusyBox |
| `free -m` | 0.17 | 0.61 | **0.16** toybox |
| `uptime` | **0.16** | 0.59 | 0.16 toybox |

`free` and `uptime` are level with toybox within the noise. On lists of thousands bproc uses up to 8 processors at once. [All rows, memory, sizes and how it was measured](docs/numbers.md).

## Tests

They need root in a throwaway container of Debian 13 with the originals, because they make processes, users and sockets that hold still:

```sh
musl-gcc -O1 -static -s -o /tmp/zoo-wait test/wait.c      # outside, then copy it into the container
useradd -u 1000 -m dev; useradd -u 1001 -m averylongusername
python3 test/zoo.py & sleep 4
for t in ps ss lsof pgrep kill free uptime; do python3 test/same.py ./bproc test/$t.txt; done
```

| | |
|---|---|
| `test/same.py`: 2,661 calls, output, errors and status | no difference in the 2,291 answered here, also as an ordinary user. In one of twelve runs two calls of `ps` differed, and it has not been found out which |
| `test/fuzz.py pgrep`, random patterns | no difference in 11,061 |
| `test/fuzz.py ps`, random options | no difference in 16,874 |
| `test/kills.py`: random `pkill` and `kill`, who dies of what | 3,430 of 3,431; in the other one the process died after the test had looked |
| `test/crowd.sh`: 10,000 processes and 10,000 sockets | 70 of 70 |
| `test/alone.sh`: a system without originals and without `/proc`, with stripped and unreadable copies | 29 of 29, with musl and with blibc |

Not tested: other architectures, SELinux, real hardware, kernels other than Linux 7.0, and locales other than C and C.UTF-8. A locale it doesn't know is handed over as soon as a character past ASCII turns up.

## License

[MIT](LICENSE). It was written from the manuals and by watching the originals run, see [ORIGINS.md](ORIGINS.md). The binary also contains Blood's runtime and musl, see [THIRD-PARTY.md](THIRD-PARTY.md).
