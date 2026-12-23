#!/bin/sh
# bproc on a system without any original: it has to answer, or say that it can't, and never start itself
# again.   usage: test/alone.sh BPROC      needs docker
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
check 127 "$no" top -bn1
check 127 "$no" mount
check 127 "$no" umount /x
check 127 "$no" /bin/ps axm
check 127 "$no" /sbin/ps axm
check 127 "$no" lsof /etc/passwd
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
check 1 'No such process' /bin/kill 4194300
# Copies that were stripped, all of them, so that no path leads to an untouched one.
for f in "$w"/usr/bin/top "$w"/bin/top; do strip "$f"; done
check 127 "$no" /usr/bin/top
check 127 "$no" /bin/top
# Copies that others may start but not read.
chmod 711 "$w/usr/bin/top" "$w/bin/top"
flags="-v $w:/alone debian:trixie chroot --userspec=4321:4321 /alone"
check 127 "$no" /usr/bin/top
# Scripts under the tool's name that start bproc.
rm "$w/usr/bin/top" "$w/bin/top"; cp "$1" "$w/bin/bproc"
printf '#!/bin/bproc top\n' > "$w/usr/bin/top"; cp "$w/usr/bin/top" "$w/bin/top"; chmod 755 "$w/usr/bin/top" "$w/bin/top"
flags="-v $w:/alone debian:trixie chroot /alone"
check 127 "$no" /usr/bin/top
echo "$((n-bad)) of $n right"; [ $bad = 0 ]
