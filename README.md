<picture>
  <source media="(prefers-color-scheme: dark)" srcset="logo/wordmark-dark.svg">
  <img src="logo/wordmark-light.svg" alt="bproc" height="56">
</picture>

Linux process, scheduling, network and storage tools written in [Blood](https://blood-lang.org) as one static program. Run `bproc NAME` or link the binary under any of its 26 names.

`taskset`, `flock`, `renice`, `setsid`, `ionice`, `fuser`, `findmnt`, `lsblk`, `netstat`, `pstree`, `vmstat`, `watch`, `killall`, `pmap`, `pwdx` and command-name selections with `ps -C` run without a system copy.

## Benchmarks for `c7cdd31`

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/numbers-dark.svg">
  <img src="docs/numbers-light.svg" alt="List 10,000 processes: bproc 74 ms, busybox 163 ms, ps 343 ms. Who listens on port 3000?: bproc 2.2 ms, fuser 5.3 ms, ss 6.7 ms, lsof 15 ms, lsfd 15 ms. Search 10,000 command lines: bproc 31 ms, pgrep 224 ms. Look up one of 10,000 processes: bproc 0.5 ms, ps 199 ms. List about 200 TCP sockets: busybox 1.7 ms, bproc 3.1 ms, ss 7.2 ms. List 10,000 on one core: busybox 129 ms, bproc 173 ms, ps 281 ms." width="760">
</picture>

Fastest in 26 of 34 tests, tied in 6, behind in 2. BusyBox led on `ps aux` with 10,000 processes on one core and on `ss -tan` with about 200 sockets. Its `ps` prints fewer columns and its `netstat -tan` cannot show sockets that are only bound. [All numbers](docs/numbers.md)

## Build

```sh
./build.sh                        # needs Blood 0.0.30, clang 16 or newer, lld and musl-tools
ln -s "$PWD/bproc" ~/bin/ps       # start it through a link with the tool's name
```

Other forms of `ps` and some calls to `ss`, `lsof`, `free`, `kill`, `pgrep`, `pkill`, `uptime`, `top`, `mount` and `umount` can still hand off to a system copy.

[In detail](docs/guide.md)

## License

[MIT](LICENSE). It was written from the manuals and by watching the originals run, see [ORIGINS.md](ORIGINS.md). The binary also contains Blood's runtime and musl, see [THIRD-PARTY.md](THIRD-PARTY.md).
