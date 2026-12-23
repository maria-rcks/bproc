# What bproc answers

| | Answered here | Handed over |
|---|---|---|
| `ps` | `aux`, `-ef` and the other usual formats and their mixtures, `-o` with 149 words, `--sort`, trees, selection by process, parent, user, group, session, terminal and name, `--cols`, `w`, `e` | threads (`-L`, `-T`, `H`, `m`), `-O`, trees with `--sort`, SELinux, systemd and container words, `%p` codes, `--help`, every wrong call |
| `ss` | `-t` and `-u` with `-n`, and `-l -a -p -H -4 -6`, `state`, filters by port and IPv4 address | everything without `-n`, UNIX and other sockets, `-e -i -m -o -s`, output to a terminal |
| `lsof` | `-i` in all its forms, `-sTCP:`, `-p`, `-u`, `-c`, `-d`, files by name, `-a`, `-t`, `-F` with the common letters | conditions without `-a` that add up, disks and mount points, sockets by path, mixed lists of processes, users and commands, `+D`, `-U`, `-R`, raw and packet sockets, host names that aren't in `/etc/hosts`, processes an ordinary user may not look at |
| `pgrep`, `pkill` | names, `-f`, `-x`, `-i`, `-v`, `-n`, `-o`, `-c`, `-l`, `-a`, `-d`, `-e`, `-P -u -U -G -g -s -r`, signals | `-t`, `-w`, `-A`, `-O`, `-F`, and patterns with a meaning of their own in glibc |
| `kill` | a signal by name or number, and plain process numbers | groups, `0`, `-1`, lists of signals |
| `mount` | the list, `-t KIND` with any options for the file system, `--bind`, `--rbind`, `--move`, `--make-private` and its relatives, `-o remount`, `-r`, `-w`, `-v` | mounts from `/etc/fstab`, `-a`, devices without `-t`, files as devices, `LABEL=` and `UUID=`, kinds with a helper program, ordinary users, and every mount that failed |
| `umount` | folders, `-l`, `-f` | `-a`, `-R`, `-v`, `-q`, devices |
| `free` | all options | wrong calls, `--help` |
| `uptime` | alone, `-p`, `-s` | wrong calls, `--help` |

`top`, `watch`, `pstree`, `fuser`, `lsblk`, `findmnt`, `netstat`, `setsid`, `flock`, `renice`, `ionice`, `taskset` and `vmstat` are names it knows and hands over for now.

`mount` and `umount` need nothing else on the machine: no `/proc`, no originals, and no newer mount calls in the kernel. There bproc also words the errors itself.

`pkill` and `kill` can't be taken back. A pattern that might match more here than in the original goes to the original, before anything was sent.

## Finding the original

The originals stay where they are. bproc looks for them in `/usr/bin`, `/bin`, `/usr/sbin` and `/sbin`, and knows itself and the other Blood tools by a mark at the start of the file that survives `strip`, so it never starts another copy of itself or a tool that would hand the call back, also without `/proc`. A script in that place, or a program that may be started but not read, does run. If it leads back to bproc again and again, that ends with an error after 200 rounds, about a second. The count is kept in the timer slack of the process, a few microseconds at most, so nothing shows in its environment. On a system that has no original, an unknown form ends with a message and status 127. A processor without AVX2 gets the originals for everything.
