# bproc in detail

Linux process, scheduling, network and storage tools written in [Blood](https://blood-lang.org) as one static program.

## Running without system copies

The following commands handle their own options and errors. They work with `BPROC_NATIVE_ONLY=1` and ignore `BLOOD_TOOLS_OFF`.

- `taskset -pc PID` reads affinity. Supply a list before the PID to change it, use `-a` for all threads, or omit `-c` for hexadecimal masks.
- `flock -w 2 -E 75 /path/to/lock COMMAND` waits up to two seconds. Children inherit the lock unless you use `-o`. A descriptor number alone locks the caller's open file description until unlock or last close. `--fcntl` takes the other kind of lock, which a lock of `flock` doesn't see, and `--verbose` says how long it took.
- `setsid -fw COMMAND` starts a separate session and waits. `renice` and `ionice` work on processes, process groups and users. The kernel must implement `ioprio_get` and `ioprio_set` for I/O priorities.
- `ps -C NAME -o pid,comm --sort pid` accepts repeated names and `--ppid`. `pstree -sp PID` includes ancestors. `fuser` looks up files, TCP or UDP ports and Unix sockets by their path, and uses pidfds for signals. `-a` also names what nobody uses, `-l` lists the signals, `-ki` asks first and `-kw` only hits who writes. A Unix socket is found from any folder, and with blanks in its name, where the original misses it.
- `killall NAME` signals every process of exactly that name, also past the 15 letters that the kernel keeps, and returns 1 when a name fits nobody. It says on standard error when it skips a process because its whole name can't be found out. Use `-v` to see who was hit, `-0` to only look, `-u USER`, `-o 1h` and `-y 1h` to choose by owner and age, `-r` for patterns and a path for the file of a program. [Where it is stricter](coverage.md) than the original.
- `pmap PID` lists the memory of a process, `-x` with what is in memory and `-X` with the kernel's counts. `pwdx PID` prints its working directory.
- `findmnt -T PATH` reads mountinfo, as `--kernel` does in both its forms. `-t noproc,sysfs` and `-O noexec` mean all others, as for the original; until January 1, 2027 they were taken by the letter. `-s` reads `/etc/fstab` and `-F FILE` a file in either form. All columns of `--list-columns` are there but those that only `--poll` fills. `-Q` takes the original's expressions, such as `FSTYPE == "xfs" and not (ID < 25)`. There `and` and `or` count the same and go from left to right, and `not` belongs to the next word alone, as in the original. A character that has no meaning there is an error here; the original prints it and goes on. `LABEL` and `UUID` come from `/dev/disk`, or from the disk itself where it can be read. `--verify` and `--poll` say that they aren't here yet. `lsblk` uses sysfs or the kernel partition list, in the order of the device numbers. Both accept `-o` for columns, `-r` for raw output and `-J` for JSON.
- `netstat -lntup` lists listening sockets and owners. `netstat -rn` reads the IPv4 routing table. `vmstat 1 5` prints five samples, `-d`, `-D` and `-p DEVICE` show disks, and `-m` the kernel's caches. `watch -n 1 COMMAND` repeats a shell command, or use `-x` for direct execution. Of the output only characters, colours and the bell reach the terminal. Until January 1, 2027 the one-byte controls from 128 on came through, and so did everything in the command itself, which stands in the heading. `-C` turns colours off.

These implementations cover common forms. They do not implement every option of the Debian tools. Run `uv run --no-project test/same.py ./bproc --controls` on Linux to compare with the installed commands without root.

## Benchmarks

The [December 26 results](numbers.md) cover 34 workloads for `c7cdd31`. BusyBox led in two of them, listing about 200 TCP sockets on a quiet system and showing 10,000 processes with `ps aux` on one core. Both BusyBox commands show less detail. With four cores available, bproc led on all eight rows in the 10,000-process test.

## Build

```sh
./build.sh                        # needs Blood 0.0.30, clang 16 or newer, lld and musl-tools
./bproc ps aux
ln -s "$PWD/bproc" ~/bin/ps       # or start it through a link with the tool's name
```

It runs on Linux x86-64. For commands that still allow handoff, bproc looks in `/usr/bin`, `/bin`, `/usr/sbin` and `/sbin`, then in `/usr/local`, the folders of NixOS and `PATH`. Where there is no copy, an unsupported form ends with a message and status 127. `BPROC_WHY=1` says why a call was handed over. `BLOOD_TOOLS_OFF=1` forces handoff for these commands.

For native-only measurements, set `BPROC_NATIVE_ONLY=1` in the environment of the timer so every timed child inherits it. Run the tool directly. On any attempted handover, including an unsupported CPU or an early allocation failure, bproc exits with status 125 before searching for the original. This also takes precedence over `BLOOD_TOOLS_OFF=1`. Other values and an unset variable leave handover enabled.

Check the child status in every timer result, even when the timer itself succeeds and discards stderr. Reject 125 and require the workload’s expected status (normally 0, or 1 for a `pgrep` search with no matches). Native commands keep their own exit statuses. `BPROC_WHY=1` is optional for diagnostics.

## What it answers

- `ps aux`, `ps -ef` and the other usual formats, `-o` with 149 words, `--sort`, trees, and every selection
- `ss` for TCP and UDP with `-n`, with owners, states and filters
- `lsof` by port, process, user, command, descriptor and file
- `pgrep -Af pattern` searches command lines and skips the shells and other processes that launched it. Use `-Afx` to match the whole command line.
- `pgrep --runstates=S` lists sleeping processes. Use `pgrep --runstates R,S` or `pgrep -r R,S` for running or sleeping processes. No name is required. As in procps, each character can match a state, the last state option wins and an empty value matches nothing.
- `pkill` with most selection options and `kill` with a signal and process numbers
- `free` and `uptime` with all options
- `top -b -n 1` for one snapshot in a terminal or a log. Add `-p PID` for one process or `-c -w 160` for longer command lines. Interactive `top` stays with the original.
- `mount` and `umount` for file systems, bind mounts and remounts. On a machine with nothing else on it also from fstab, by label, and for ext and FAT disks without `-t`; there it refuses every disk or line that it isn't sure of

For these older commands, handoff happens before anything is printed or changed. [docs/coverage.md](coverage.md) has the details.

## Tests

`test/` compares bproc with the originals on made-up processes, users, sockets and mounts: output, errors and exit codes of 4,537 fixed calls and many random ones, and which process dies of which signal. It needs root in a throwaway container. [docs/tests.md](tests.md) says how to run it, what came out and what isn't tested.
