<picture>
  <source media="(prefers-color-scheme: dark)" srcset="logo/wordmark-dark.svg">
  <img src="logo/wordmark-light.svg" alt="bproc" height="56">
</picture>

`ps`, `ss`, `lsof`, `free`, `kill`, `pstree`, `pidof`, `pwdx`, `pgrep`, `pkill`, `uptime`, `top`, `mount` and `umount` for Linux, written in [Blood](https://blood-lang.org) as one small program. The same output as Debian 13's own; forms it doesn't know go to them.

## How much faster

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/numbers-dark.svg">
  <img src="docs/numbers-light.svg" alt="List 10,000 processes: bproc 74 ms, busybox 163 ms, ps 343 ms. Who listens on port 3000?: bproc 2.2 ms, fuser 5.3 ms, ss 6.7 ms, lsof 15 ms, lsfd 15 ms. Search 10,000 command lines: bproc 31 ms, pgrep 224 ms. Look up one of 10,000 processes: bproc 0.5 ms, ps 199 ms. List 200 connections: busybox 1.7 ms, bproc 3.1 ms, ss 7.2 ms. List 10,000 on one core: busybox 129 ms, bproc 173 ms, ps 281 ms." width="760">
</picture>

Fastest in 26 of 34 tests, tied in 6, behind in 2. In both the rival shows less: BusyBox's `ps aux` on one core has fewer columns, and BusyBox's list of connections leaves out sockets that are only bound. [All numbers](docs/numbers.md)

## Build

```sh
./build.sh                        # needs Blood 0.0.22, clang 16 or newer, lld and musl-tools
ln -s "$PWD/bproc" ~/bin/ps       # start it through a link with the tool's name
```

Leave the originals installed.

[In detail](docs/guide.md)

## License

[MIT](LICENSE). It was written from the manuals and by watching the originals run, see [ORIGINS.md](ORIGINS.md). The binary also contains Blood's runtime and musl, see [THIRD-PARTY.md](THIRD-PARTY.md).
