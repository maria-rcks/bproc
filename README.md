<picture>
  <source media="(prefers-color-scheme: dark)" srcset="logo/wordmark-dark.svg">
  <img src="logo/wordmark-light.svg" alt="bproc" height="56">
</picture>

`ps`, `ss`, `lsof`, `free`, `kill`, `pgrep`, `pkill`, `uptime`, `top`, `mount` and `umount` for Linux, written in [Blood](https://blood-lang.org) as one small program. The same output as Debian 13's own; forms it doesn't know go to them.

`lsof` can show a process that only waits for a file lock as its holder. Use the original for locks until that is fixed.

## How much faster

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/numbers-dark.svg">
  <img src="docs/numbers-light.svg" alt="List 10,000 processes: bproc 34 ms, busybox 104 ms, toybox 222 ms, ps 227 ms, procs 589 ms. Who listens on port 3000?: bproc 0.9 ms, fuser 2.7 ms, ss 6.3 ms, lsfd 9.5 ms, lsof 11 ms. Search 10,000 command lines: bproc 22 ms, toybox 133 ms, pgrep 209 ms, uutils 318 ms. Look up one of 10,000 processes: bproc 0.5 ms, toybox 84 ms, ps 188 ms, uutils 269 ms. List 200 connections: toybox 1.0 ms, busybox 1.1 ms, bproc 3.4 ms, ss 7.1 ms. List 10,000 on one core: busybox 103 ms, bproc 144 ms, toybox 223 ms, ps 223 ms, procs 596 ms." width="760">
</picture>

Fastest in 28 of 34 tests, tied in 3, behind in 3. Two of those are BusyBox's `ps aux`, which prints fewer columns. [All numbers](docs/numbers.md)

## Build

```sh
./build.sh                        # needs Blood 0.0.20, clang 16 or newer, lld and musl-tools
ln -s "$PWD/bproc" ~/bin/ps       # start it through a link with the tool's name
```

Leave the originals installed.

[In detail](docs/guide.md)

## License

[MIT](LICENSE). It was written from the manuals and by watching the originals run, see [ORIGINS.md](ORIGINS.md). The binary also contains Blood's runtime and musl, see [THIRD-PARTY.md](THIRD-PARTY.md).
