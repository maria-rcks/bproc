#!/bin/sh
# bproc on a system without any original: it has to answer, or say that it can't, and never start itself
# again.   usage: test/alone.sh BPROC      needs docker, mke2fs and mkfs.vfat
set -u
w=$(mktemp -d); chmod 755 "$w"; trap 'rm -rf "$w"' EXIT; bad=0; n=0
mkdir -p "$w/usr/bin" "$w/bin" "$w/sbin" "$w/usr/sbin" "$w/etc" "$w/proc" "$w/copies"
echo root:x:0:0:root:/:/bin/sh > "$w/etc/passwd"
for t in ps ss lsof free kill pgrep pkill uptime top mount umount watch; do
  cp "$1" "$w/usr/bin/$t"; ln -s "../usr/bin/$t" "$w/sbin/$t"; cp "$1" "$w/bin/$t"   # two copies and a link
done
printf 'FROM scratch\nCOPY . /\n' > "$w/Dockerfile"
i=$(docker build -q "$w"); image=$i; trap 'rm -rf "$w"; docker rmi -f $image >/dev/null' EXIT
check() { # STATUS TEXT WORDS...: the exit status and something the output has to hold
  want=$1; text=$2; shift 2; n=$((n+1))
  # Whoever starts itself for ever has to be stopped by name; ending the client isn't enough.
  got=$(timeout -s KILL 6 docker run --rm --name "alone-$$" $flags $i "$@" 2>&1); r=$?
  docker kill "alone-$$" >/dev/null 2>&1
  case $got in *"$text"*) [ $r = "$want" ] && return;; esac
  bad=$((bad+1)); echo "WRONG: $flags $*: exit $r, not $want: $(printf %s "$got" | head -c 200)"
}
flags=
check 0 'ps aux' ps aux
check 0 'COMMAND' ps -eo pid,args
check 0 'Mem:' free -m
check 0 'load average' uptime
check 1 '' pgrep nosuch
check 1 'No such process' kill 99999
check 0 'State' ss -ltn
check 1 '' lsof -nP -iTCP:3000 -sTCP:LISTEN
no="no other"
check 127 "$no" ps axm
check 0 'Tasks:' top -bn1
check 127 "$no" top
check 1 "can't find in /etc/fstab" mount /x
check 32 'must be superuser to unmount' umount -a
check 127 "$no" umount -t tmpfs -a
check 127 "$no" /bin/ps axm
check 127 "$no" /sbin/ps axm
check 127 "$no" lsof -U
check 1 '' lsof /etc/passwd
check 0 '/usr/bin/lsof' lsof -a -c lsof -d txt
check 127 "$no" kill -9 -1
check 127 "$no" pkill -x 'a**'
flags="-e BLOOD_TOOLS_OFF=1"
check 127 "$no" ps aux
check 127 "$no" kill 99999
# The same without /proc, as on a kernel that has none yet: a folder of that name with nothing in it.
flags="-v $w:/alone debian:trixie chroot /alone"; i=
check 127 "$no" /usr/bin/ps aux
check 127 "$no" /bin/ps axm
check 127 "$no" /sbin/free
check 127 "$no" /usr/bin/pgrep x
check 127 "$no" /bin/mount
check 1 'bad usage' /bin/umount
check 1 'No such process' /bin/kill 4194300
# A small kernel, whose /proc/meminfo has less in it.
printf 'MemTotal: 4000 kB\nMemFree: 1000 kB\nMemAvailable: 2000 kB\nBuffers: 10 kB\nCached: 900 kB\nSwapTotal: 0 kB\nSwapFree: 0 kB\nShmem: 5 kB\nSReclaimable: 40 kB\n' > "$w/meminfo"
flags="--privileged -v $w:/alone debian:trixie"
check 0 'Swap: ' sh -c 'mount --bind /alone/meminfo /proc/meminfo && /alone/usr/bin/free'
check 127 '/proc/meminfo has no CommitLimit' sh -c 'mount --bind /alone/meminfo /proc/meminfo && mount --bind /alone /mnt && mount -t proc p /mnt/proc && mount --bind /alone/meminfo /mnt/proc/meminfo && chroot /mnt /usr/bin/free -v'
# Mounting with nothing else there: no /proc, no table, no helper. With and without the newer calls.
printf '%s' '{"defaultAction":"SCMP_ACT_ALLOW","syscalls":[{"names":["fsopen","fsconfig","fsmount","move_mount","open_tree","mount_setattr","fspick"],"action":"SCMP_ACT_ERRNO","errnoRet":38}]}' > "$w/old.json"
mkdir -p "$w/mnt"
for kernel in new old; do
  flags="--privileged -v $w:/alone debian:trixie"; [ $kernel = new ] || flags="--security-opt seccomp=$w/old.json $flags"
  in_there() { want=$1; text=$2; check "$want" "$text" sh -c "c() { chroot /alone /usr/bin/\"\$@\"; }; $3"; }
  in_there 0 'ps -eo args' 'c mount -t proc proc /proc && c ps -eo args && c umount /proc'
  in_there 0 'proc on /proc type proc (rw,relatime)' 'c mount -t proc proc /proc && c mount -t proc | tail -1; c umount /proc'
  in_there 0 'tmpfs t rw,size=1024k' 'c mount -t tmpfs -o size=1m,nosuid t /mnt && c mount -t proc p /proc && cat /alone/proc/self/mountinfo; c umount /mnt; c umount /proc'
  in_there 0 'ReadOnly' 'c mount --bind /etc /mnt && c mount -o remount,bind,ro /mnt && { touch /alone/mnt/x 2>/dev/null || echo ReadOnly; }; c umount /mnt'
  in_there 32 'mount: /nodir: mount point does not exist.' 'c mount -t tmpfs t /nodir'
  in_there 32 "mount: /mnt: unknown filesystem type 'bogusfs'." 'c mount -t bogusfs x /mnt'
  in_there 32 'mount: /mnt: special device /nothing does not exist.' 'c mount --bind /nothing /mnt'
  in_there 32 'umount: /mnt: not mounted.' 'c umount /mnt'
  in_there 32 'umount: /nodir: no mount point specified.' 'c umount /nodir'
  in_there 32 'umount: /mnt: target is busy.' 'c mount -t tmpfs t /mnt; cd /alone/mnt; c umount /mnt; r=$?; cd /; c umount /mnt; exit $r'
  in_there 32 'must be superuser to use mount' 'chroot --userspec=99:99 /alone /usr/bin/mount -t tmpfs t /mnt'
  # From fstab, by label, by the look of the disk, and back, still with nothing else there.
  in_there 1 "mount: /mnt: can't find in /etc/fstab." 'c mount /mnt'
  in_there 32 'mount: /mnt: special device /dev/x does not exist.' 'c mount /dev/x /mnt'
  in_there 1 "mount: /mnt: can't find LABEL=no." 'c mount LABEL=no /mnt'
  in_there 0 'tmpfs' 'echo "t /mnt tmpfs size=1m 0 0" > /alone/etc/fstab; c mount -t proc proc /proc; c mount -a && grep " /alone/mnt " /proc/self/mountinfo; r=$?; c umount /mnt; c umount /proc; exit $r'
  in_there 0 '/mnt                     : successfully mounted' 'echo "t /mnt tmpfs nofail 0 0" > /alone/etc/fstab; c mount -t proc proc /proc; c mount -av; r=$?; c umount /mnt; c umount /proc; exit $r'
  in_there 127 "/proc/self/mountinfo can't be read" 'echo "t /mnt tmpfs size=1m 0 0" > /alone/etc/fstab; c mount -a'
  for disk in "ext4 mke2fs -q -t ext4 -L THUMB" "vfat mkfs.vfat -n THUMB"; do
    kind=${disk%% *}; truncate -s 40M "$w/disk"; ${disk#* } "$w/disk" >/dev/null
    in_there 0 " $kind /dev/usb" "l=\$(losetup -f --show /alone/disk); mkdir -p /alone/dev; rm -f /alone/dev/usb; mknod /alone/dev/usb b 7 \${l#/dev/loop}; c mount /dev/usb /mnt && grep ' /alone/mnt ' /proc/self/mountinfo; r=\$?; c umount /mnt; losetup -d \$l; exit \$r"
    in_there 0 " $kind /dev/usb" "l=\$(losetup -f --show /alone/disk); mkdir -p /alone/dev; rm -f /alone/dev/usb; mknod /alone/dev/usb b 7 \${l#/dev/loop}; c mount LABEL=THUMB /mnt && grep ' /alone/mnt ' /proc/self/mountinfo; r=\$?; c umount /dev/usb || c umount /mnt; losetup -d \$l; exit \$r"
  done
  in_there 0 'left 0' 'c mount -t proc proc /proc; c mount -t tmpfs t /mnt; mkdir /alone/mnt/in; c mount -t tmpfs t /mnt/in; c umount -R /mnt; r=$?; echo left $(grep -c " /alone/mnt" /proc/self/mountinfo); c umount /proc; exit $r'
  rm -f "$w/disk" "$w/etc/fstab"
done
# Once something is mounted nobody else may try again, not even where an original is installed: the kernel
# refuses the last step here, after the mount itself.
printf '%s' '{"defaultAction":"SCMP_ACT_ALLOW","syscalls":[{"names":["mount_setattr"],"action":"SCMP_ACT_ERRNO","errnoRet":1}]}' > "$w/last.json"
flags="--privileged --security-opt seccomp=$w/last.json -v $w:/alone debian:trixie"
for how in '-t tmpfs --make-private t /mnt' '-o bind,private /etc /mnt'; do
  check 32 '1 mounted' sh -c "BPROC_WHY=1 /alone/usr/bin/mount $how; r=\$?; echo \$(grep -c ' /mnt ' /proc/self/mountinfo) mounted; exit \$r"
done
flags="-v $w:/alone debian:trixie chroot /alone"
# Copies that were stripped, all of them, so that no path leads to an untouched one.
for f in "$w"/usr/bin/top "$w"/bin/top; do strip "$f"; done
check 127 "$no" /usr/bin/top
check 127 "$no" /bin/top
# Copies that others may start but not read.
chmod 711 "$w/usr/bin/top" "$w/bin/top"
flags="-v $w:/alone debian:trixie chroot --userspec=4321:4321 /alone"
check 127 "$no" /usr/bin/top
# Another of our tools under the same name, which hands the call back.
rm "$w/usr/bin/top"
cat > "$w/other.c" <<'C'
#include <unistd.h>
__attribute__((used, section(".note.blood-tool"), aligned(4))) static const struct { unsigned name, text, kind; char who[12], what[8]; } mark = {
    sizeof "blood-tool", sizeof "other", 1, "blood-tool", "other"};
int main(int n, char **words) { return n + execv("/bin/top", words); }
C
musl-gcc -static -s -o "$w/usr/bin/top" "$w/other.c" || exit 1
chmod 755 "$w/usr/bin/top" "$w/bin/top"
flags="-v $w:/alone debian:trixie chroot /alone"
check 127 "$no" /bin/top
# Scripts under the tool's name that start bproc.
rm "$w/usr/bin/top" "$w/bin/top"; cp "$1" "$w/bin/bproc"
printf '#!/bin/bproc top\n' > "$w/usr/bin/top"; cp "$w/usr/bin/top" "$w/bin/top"; chmod 755 "$w/usr/bin/top" "$w/bin/top"
flags="-v $w:/alone debian:trixie chroot /alone"
check 127 "$no" /usr/bin/top
echo "$((n-bad)) of $n right"; [ $bad = 0 ]
