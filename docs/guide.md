# bproc in detail

The Linux tools that look at processes, sockets, memory and mounts, written in [Blood](https://blood-lang.org) as one small static program. It answers to `ps`, `ss`, `lsof`, `free`, `kill`, `pstree`, `pidof`, `pwdx`, `pgrep`, `pkill`, `uptime`, `top`, `mount` and `umount` with the same output, errors and exit codes as Debian 13's own, and hands every form it doesn't know to them.

## How much faster

Fastest in 28 of 34 tests, tied in 3, behind in 3. Two of those are BusyBox's `ps aux`, which prints fewer columns, and one is toybox's list of 200 connections, which leaves out how many wait at each port. On long lists bproc works on up to 8 processors at once.

[All tests](numbers.md)

## Build

```sh
./build.sh                        # needs Blood 0.0.22, clang 16 or newer, lld and musl-tools
./bproc ps aux
ln -s "$PWD/bproc" ~/bin/ps       # or start it through a link with the tool's name
```

It runs on Linux x86-64. The originals stay installed: bproc looks for them in `/usr/bin`, `/bin`, `/usr/sbin` and `/sbin`, then in `/usr/local`, the folders of NixOS and `PATH`. Where there is none, an unknown form ends with a message and status 127. Keep them in place, too: a script put there that starts bproc in a roundabout way would go round for ever on a form that bproc hands over. `BPROC_WHY=1` says why a call was handed over, and `BLOOD_TOOLS_OFF=1` hands over everything.

## What it answers

- `ps aux`, `ps -ef` and the other usual formats, `-o` with 149 words, `--sort`, trees, and every selection
- `ss` for TCP and UDP with `-n`, with owners, states and filters
- `lsof` by port, process, user, command, descriptor and file
- `pstree` with named threads, PID order, parent chains and compact subtrees
- `pidof` for one or more programs in one pass, including scripts with `-x`. Like Debian 13's sysvinit, it resolves symbolic links in absolute paths and compares the executable path or the literal first argument. Different hard links to one executable can give different answers.
- `pwdx` for one or more process numbers or `/proc/PID` paths
- `pgrep` and `pkill` with nearly all options, `kill` with a signal and process numbers
- `free` and `uptime` with all options
- `top -b`, for scripts and logs; the screen with its keys belongs to the original
- `mount` and `umount` for file systems, bind mounts and remounts. On a machine with nothing else on it also from fstab, by label, and for ext and FAT disks without `-t`; there it refuses every disk or line that it isn't sure of

Everything else becomes the original before anything is printed or changed. `pkill`, `kill`, `mount` and `umount` can't be taken back, so whatever might do more here than the original would goes there too. [docs/coverage.md](coverage.md) has the details.

## Tests

`test/` compares bproc with the originals on made-up processes, users, sockets and mounts: output, errors and exit codes of 4,537 fixed calls and many random ones, and which process dies of which signal. It needs root in a throwaway container. [docs/tests.md](tests.md) says how to run it, what came out and what isn't tested.
