# What bproc answers

| | Answered here | Handed over |
|---|---|---|
| `ps` | `aux`, `-ef` and the other usual formats and their mixtures, `-o` with 149 words, `-o %p`, `-o %P`, `-o %c`, `-o %a`, `-o %t`, `-o "%t %c"`, `-o "%t %a"`, `-o %U`, `-o "%U %c"`, `-o "%U %a"`, `-o "%p %U"`, `-o "%p %U %c"`, `-o "%p %U %a"`, `-o "%p %P"`, `-o "%p %c"`, `-o "%p %a"`, `-o "%P %c"`, `-o "%P %a"`, `-o "%p %P %c"`, `-o "%p %P %a"`, `-o "%p %t"`, `-o "%p %t %c"`, `-o "%p %t %a"`, `-o "%P %t"`, `-o "%P %t %c"`, `-o "%P %t %a"`, `-o "%p %P %t"`, `-o "%p %P %t %c"` or `-o "%p %P %t %a"` as the entire AIX format (one literal space between fields, `%U` uses eight columns unless a numeric ID needs more, `%c` padded or truncated to 15 columns and `%a` to 27 even with `-ww`. Elapsed times of 100 days or more and numeric user IDs wider than eight columns use trailing padding from `%c` or `%a`), `--sort`, trees, selection by process, parent, user, group, session, terminal and name, `--cols`, `w`, `e` | `S`, threads (`-L`, `-T`, `H`, `m`), `-O`, trees with `--sort`, SELinux, systemd and container words, other AIX codes and mixed AIX formats, `--help`, every wrong call |
| `ss` | `-t` and `-u` with `-n`, and `-l -a -p -H -4 -6`, `state`, filters by port and IPv4 address | everything without `-n`, UNIX and other sockets, `-e -i -m -o -s` |
| `lsof` | `-i` in all its forms, `-sTCP:`, `-p`, `-u`, `-c`, `-d`, files by name, `-a`, `-t`, `-F` with the common letters | conditions without `-a` that add up, disks and mount points, sockets by path, mixed lists of processes, users and commands, several `-i` that overlap, `-s` without `-i`, `+D`, `-U`, `-R`, raw and packet sockets, host names that aren't in `/etc/hosts`, processes an ordinary user may not look at |
| `pgrep`, `pkill` | names, `-f`, `-x`, `-i`, `-v`, `-n`, `-o`, `-c`, `-l`, `-a`, `-d`, `-e`, `-P -u -U -G -g -s -r`, signals, `pgrep -A` (`--ignore-ancestors`), `pgrep --runstates` | `pkill -A`, `pkill --runstates`, `-t`, `-w`, `-O`, `-F`, and patterns with a meaning of their own in glibc |
| `kill` | a signal by name or number, and plain process numbers | groups, `0`, `-1`, lists of signals |
| `mount` | the list, `-t KIND` with any options for the file system, `--bind`, `--rbind`, `--move`, `--make-private` and its relatives, `-o remount`, `-r`, `-w`, `-v` | mounts from `/etc/fstab`, `-a`, devices without `-t`, files as devices, `LABEL=` and `UUID=`, kinds with a helper program, ordinary users, and every mount that failed |
| `umount` | folders, `-l`, `-f` | `-a`, `-R`, `-v`, `-q`, devices |
| `free` | all options | wrong calls, `--help` |
| `uptime` | alone, `-p`, `-s` | wrong calls, `--help` |
| `top` | `-b` with `-n -d -p -o -c -w -e -E -i -S -1`, and `-u` and `-U` with `-n1` | interactive mode, threads (`-H`), fields to sort by that need more files, whoever saved settings for it, unusual sizes and bare `-w` with a positive `LINES` below 7 or with both a positive `LINES` and `-1` |

Batch output uses the terminal width up to 512 columns. With output redirected, it uses `COLUMNS` or 80. Terminal height does not hide tasks. Use `-w 120` for the same width everywhere. Bare `-w` uses `COLUMNS` or 512 and limits the frame to `LINES` when set to a positive number.

`top` measures for a tenth of a second before the first frame, like the original, which waits as long once more before it starts. With characters past ASCII in a name and a UTF-8 language the original answers. Without one, bproc ends with an error.

`watch`, `pstree`, `fuser`, `lsblk`, `findmnt`, `netstat`, `setsid`, `flock`, `renice`, `ionice`, `taskset`, `vmstat`, `killall`, `pmap` and `pwdx` never hand over, see [the guide](guide.md).

**`killall`** is stricter than the original, because what it hits can't be taken back:

- The kernel keeps 15 letters of a name. For a longer one the original takes any process that begins with the same 15 when it can't see the whole name. Here the whole name has to be known, from the first word of the command, the program's file or the path of a script, or the process is skipped. So `-e` is always on. For every process that is skipped and could have been meant there is a line on standard error, unless `-q` is given, and when nobody else was hit the exit status is 1. A process that was started under another name is still found by the name of its file.
- Each process is pinned with a pidfd before it is looked at. If it ends and another one gets its number, that one gets no signal. A kernel without pidfds gives an error.
- `-g` pins the leader of the group as well, on Linux 6.9 and newer. Before that, and for a group whose leader has ended, the signal goes to the group's number right after another look.
- An empty pattern (`killall -r ""`) fits nobody, where the original takes everybody.
- `-n` with a process that isn't there is an error, where the original looks in all process spaces.
- Every answer to `-i` is a line of its own, and `-w` ends when the processes have ended, also if nobody has collected them yet.
- `-Z` is refused, and so are patterns that `pgrep` would hand over.

**`pmap`** has all forms but the files with settings (`-c`, `-C`, `-n`, `-N`). `-A` also counts for `-X` and `-XX`, which the original ignores, and control characters in names of files are `?` there too.

**A wrong call,** such as `ps -o nope`, `free -s x` or `pgrep '('`, ends with the original's own status where there is none, so a script can tell it from an answer. That is 1, for `pgrep` and `pkill` 2 and for `ss` 255. A call that is right and only not done here ends with 127. When it can't be told which of the two it is, that is 127 as well. So it is for most unknown words behind `ps -o`: `ps` knows more of them than it lists, and only those of up to four letters are all known here.

**Settings from the environment** go to the original, whatever their value: everything that begins with `LIBPROC_` for `ps`, `pgrep`, `pkill`, `top`, `free` and `uptime`, the variables in the manual of `ps` for `ps`, with `PROC_`, `TCPDIAG_` or `LIBBPF_` for `ss`, with `LSOF` for `lsof`, with `LIBMOUNT_`, `LIBBLKID_`, `BLKID_` or `LOOPDEV_` for `mount` and `umount`, and `TZDIR` where times are shown. So does a user or group by name when `/etc/nsswitch.conf` names more than `files`, or when the line that might be the one isn't plain, such as a user without a group.

`mount` and `umount` need nothing else on the machine: no `/proc`, no originals, and no newer mount calls in the kernel. There bproc also words the errors itself.

**Where there is no original,** they do more, because nobody else can. There they refuse, with status 127 and a sentence, whatever isn't certain, before anything is mounted: too little can be put right, but a member of a RAID that is mounted for writing is lost.

- A disk without `-t`, or with `-t auto`: only ext2, ext3, ext4 and FAT, and only when nothing else shows on it. Refused are signs of RAID, LVM, LUKS, BitLocker, swap or ZFS, two file systems on one disk, anything but zeros behind the file system, and a disk that another device is built on.
- `LABEL=` and `UUID=`, `-L` and `-U`: every disk in `/dev` is looked at. Two of one name are refused.
- `/etc/fstab`: `mount PLACE`, `mount SOURCE` and `mount -a`, with `-v` and `-o`, `noauto`, `nofail`, `user` and the like. A damaged line, an option it doesn't know, all of those with `X-` and `x-` among them, or `-t` beside it are refused, and then nothing at all is mounted. `mount -a` needs `/proc`.
- `umount SOURCE`, and `umount -a` and `umount -R` when no mount lies over another, was moved, or is shared.
- `/dev/root` in the list appears by its real name.

An original counts as there when anything of its name is in the usual folders, in those of NixOS, in `/usr/local`, or in `PATH`, even a script or a file that can't be read.

`pkill` pins each process with a pidfd, looks at it once more and signals only that one, so a process that got the number in between is safe. On kernels without pidfds the signal goes to the number. `kill` always takes the number, which is what it was given.

`pkill` and `kill` can't be taken back. A pattern that might match more here than in the original goes to the original, before anything was sent.

## Finding the original

The originals stay where they are. bproc looks for them in `/usr/bin`, `/bin`, `/usr/sbin` and `/sbin`, and never starts one that would lead back to it: another Blood tool or a copy of itself, which it knows by a mark in the file that survives `strip`, the very file it is running from, or a script that names bproc. Any other script or program in that place runs as the caller would have run it, with nothing changed. A wrapper that calls the tool by its name calls itself, with bproc as without it. A script that hides where it leads, such as `cd /opt/x; exec ./ps` or `exec "$X"`, isn't recognised, and goes round for ever on a form that bproc hands over. One that names bproc and a real original as well is passed over whole. On a system that has no original, an unknown form ends with a message and status 127. A processor without AVX2 gets the originals for everything.
