<picture>
  <source media="(prefers-color-scheme: dark)" srcset="logo/wordmark-dark.svg">
  <img src="logo/wordmark-light.svg" alt="bproc" height="56">
</picture>

`ps`, `ss`, `lsof`, `free`, `kill`, `pgrep`, `pkill`, `uptime`, `top`, `mount` and `umount` for Linux, written in [Blood](https://blood-lang.org) as one small program. The same output as Debian 13's own; forms it doesn't know go to them.

## How much faster

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/numbers-dark.svg">
  <img src="docs/numbers-light.svg" alt="List 10,000 processes: bproc 70 ms, busybox 217 ms, toybox 410 ms, ps 464 ms, procs 1.3 s. Who listens on port 3000?: bproc 3.6 ms, fuser 13 ms, ss 23 ms, lsof 25 ms, lsfd 39 ms. Search 10,000 command lines: bproc 42 ms, toybox 255 ms, pgrep 450 ms, uutils 746 ms. Look up one of 10,000 processes: bproc 0.8 ms, toybox 157 ms, ps 393 ms, uutils 641 ms. List 200 connections: toybox 6.8 ms, busybox 8.1 ms, bproc 13 ms, ss 25 ms. List 10,000 on one core: busybox 209 ms, bproc 271 ms, toybox 398 ms, ps 476 ms, procs 1.3 s." width="760">
</picture>

Fastest in 29 of 34 tests, tied in 3, behind in 2. In both the rival shows less: BusyBox's `ps aux` on one core has fewer columns, and toybox's list of connections leaves out sockets that are only bound. [All numbers](docs/numbers.md)

## Build

```sh
./build.sh                        # needs Blood 0.0.22, clang 16 or newer, lld and musl-tools
ln -s "$PWD/bproc" ~/bin/ps       # start it through a link with the tool's name
```

Leave the originals installed.

[In detail](docs/guide.md)

## License

[MIT](LICENSE). It was written from the manuals and by watching the originals run, see [ORIGINS.md](ORIGINS.md). The binary also contains Blood's runtime and musl, see [THIRD-PARTY.md](THIRD-PARTY.md).
