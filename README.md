<picture>
  <source media="(prefers-color-scheme: dark)" srcset="logo/wordmark-dark.svg">
  <img src="logo/wordmark-light.svg" alt="bproc" height="56">
</picture>

The Linux tools that look at processes, sockets, memory and mounts, written in [Blood](https://blood-lang.org) as one small static program. It answers to `ps`, `ss`, `lsof`, `free`, `kill`, `pgrep`, `pkill`, `uptime`, `top`, `mount` and `umount` with the same output, errors and exit codes as Debian 13's own, and hands every form it doesn't know to them.

## How much faster

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/numbers-dark.svg">
  <img src="docs/numbers-light.svg" alt="List 10,000 processes: bproc 34 ms, busybox 104 ms, toybox 222 ms, ps 227 ms, procs 589 ms. Who listens on port 3000?: bproc 0.9 ms, fuser 2.7 ms, ss 6.3 ms, lsfd 9.5 ms, lsof 11 ms. Search 10,000 command lines: bproc 22 ms, toybox 133 ms, pgrep 209 ms, uutils 318 ms. Look up one of 10,000 processes: bproc 0.5 ms, toybox 84 ms, ps 188 ms, uutils 269 ms. List 200 connections: toybox 1.0 ms, busybox 1.1 ms, bproc 3.4 ms, ss 7.1 ms. List 10,000 on one core: busybox 103 ms, bproc 144 ms, toybox 223 ms, ps 223 ms, procs 596 ms." width="760">
</picture>

Fastest in 28 of 34 tests, tied in 3, behind in 3. Two of those are BusyBox's `ps aux`, which prints fewer columns, and one is toybox's list of 200 connections, which leaves out how many wait at each port. On long lists bproc works on up to 8 processors at once.

[All tests](docs/numbers.md)

## Build

```sh
./build.sh                        # needs Blood 0.0.20, clang 16 or newer, lld and musl-tools
./bproc ps aux
ln -s "$PWD/bproc" ~/bin/ps       # or start it through a link with the tool's name
```

It runs on Linux x86-64. The originals stay installed: bproc looks for them in `/usr/bin`, `/bin`, `/usr/sbin` and `/sbin`, then in `/usr/local`, the folders of NixOS and `PATH`. Where there is none, an unknown form ends with a message and status 127. Keep them in place, too: a script put there that starts bproc in a roundabout way would go round for ever on a form that bproc hands over. `BPROC_WHY=1` says why a call was handed over, and `BLOOD_TOOLS_OFF=1` hands over everything.

## What it answers

- `ps aux`, `ps -ef` and the other usual formats, `-o` with 149 words, `--sort`, trees, and every selection
- `ss` for TCP and UDP with `-n`, with owners, states and filters
- `lsof` by port, process, user, command, descriptor and file
- `pgrep` and `pkill` with nearly all options, `kill` with a signal and process numbers
- `free` and `uptime` with all options
- `top -b`, for scripts and logs; the screen with its keys belongs to the original
- `mount` and `umount` for file systems, bind mounts and remounts. On a machine with nothing else on it also from fstab, by label, and for ext and FAT disks without `-t`; there it refuses every disk or line that it isn't sure of

Everything else becomes the original before anything is printed or changed. `pkill`, `kill`, `mount` and `umount` can't be taken back, so whatever might do more here than the original would goes there too. [docs/coverage.md](docs/coverage.md) has the details.

## Tests

`test/` compares bproc with the originals on made-up processes, users, sockets and mounts: output, errors and exit codes of 4,470 fixed calls and many random ones, and which process dies of which signal. It needs root in a throwaway container. [docs/tests.md](docs/tests.md) says how to run it, what came out and what isn't tested.

## License

[MIT](LICENSE). It was written from the manuals and by watching the originals run, see [ORIGINS.md](ORIGINS.md). The binary also contains Blood's runtime and musl, see [THIRD-PARTY.md](THIRD-PARTY.md).
