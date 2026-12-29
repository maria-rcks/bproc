# bproc in detail

The Linux tools that look at processes, sockets, memory and mounts, written in [Blood](https://blood-lang.org) as one small static program. It answers to `ps`, `ss`, `lsof`, `free`, `kill`, `pgrep`, `pkill`, `uptime`, `top`, `mount` and `umount` with the same output, errors and exit codes as Debian 13's own, and hands every form it doesn't know to them.

## Benchmarks

The [December 26 results](numbers.md) cover 34 workloads for `c7cdd31`. BusyBox led in two of them, listing about 200 TCP sockets on a quiet system and showing 10,000 processes with `ps aux` on one core. Both BusyBox commands show less detail. With four cores available, bproc led on all eight rows in the 10,000-process test.

## Build

```sh
./build.sh                        # needs Blood 0.0.22, clang 16 or newer, lld and musl-tools
./bproc ps aux
ln -s "$PWD/bproc" ~/bin/ps       # or start it through a link with the tool's name
```

It runs on Linux x86-64. The originals stay installed: bproc looks for them in `/usr/bin`, `/bin`, `/usr/sbin` and `/sbin`, then in `/usr/local`, the folders of NixOS and `PATH`. Where there is none, an unknown form ends with a message and status 127. Keep them in place, too: a script put there that starts bproc in a roundabout way would go round for ever on a form that bproc hands over. `BPROC_WHY=1` says why a call was handed over, and `BLOOD_TOOLS_OFF=1` hands over everything.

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

Everything else becomes the original before anything is printed or changed. `pkill`, `kill`, `mount` and `umount` can't be taken back, so whatever might do more here than the original would goes there too. [docs/coverage.md](coverage.md) has the details.

## Tests

`test/` compares bproc with the originals on made-up processes, users, sockets and mounts: output, errors and exit codes of 4,537 fixed calls and many random ones, and which process dies of which signal. It needs root in a throwaway container. [docs/tests.md](tests.md) says how to run it, what came out and what isn't tested.
