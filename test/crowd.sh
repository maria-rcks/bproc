#!/bin/bash
# bproc and the originals on a crowd, one after the other.   usage: crowd.sh BPROC, as root in the
# container that runs bench/crowd.py. A list of thousands is read by several copies of bproc at once, and
# nobody may see that in the answer.
set -u
w=$(mktemp -d); trap 'rm -rf "$w"' EXIT; chmod 755 "$w"; bad=0; n=0
for t in ps pgrep pkill ss lsof top; do ln -s "$(realpath "$1")" "$w/$t"; done
# Without the lines of this test, whose processes are others each time.
others() { grep -vE "crowd.sh|crowd.py|$w| (bash|ps|grep|cut|cat|tail|head|sort|docker|sh|pgrep)( |\$)" | cut -c1-300; }
same() { n=$((n+1)); for try in 1 2 3; do "$@" 2>&1 | others > "$w/a"; t=$1; shift; "$w/$t" "$@" 2>&1 | others > "$w/b"; set -- "$t" "$@"; cmp -s "$w/a" "$w/b" && return; done; bad=$((bad+1)); echo "DIFFERENT: $*"; diff "$w/a" "$w/b" | head -4; }
same ps aux; same ps -ef; same ps -eo pid,args; same ps -eo pid,comm; same ps axf; same ps -eo pid,ppid,user,stat,args --sort=-pid
same ps -eo pid,args --sort=args; same ps -eo pid,rss,vsz,args --sort=rss,pid; same ps -C server -o pid,args; same ps -eo pid,ppid,args --forest
for p in 'id 99 ' 'q3 ' 'worker --id 5' '[0-9]7 --conf' 'nothing like it'; do same pgrep -f -- "$p"; same pgrep -fc -- "$p"; done
same pgrep zoo; same pgrep -n zoo; same pgrep -o zoo; same pgrep -vl zoo; same pkill -0 -c -f 'id 77'
same ss -ltnp; same ss -H -tanp; same ss -tn 'sport = :3000'; same lsof -nP -iTCP:3000 -sTCP:LISTEN; same lsof -nP -i; same lsof -t -iTCP
# It never finds itself, nor one of its copies.
n=$((n+1)); [ -z "$("$w/pgrep" -f "$w/pgrep")" ] || { bad=$((bad+1)); echo "pgrep found itself"; }
n=$((n+1)); [ "$("$w/ps" -eo args | grep -c "^$w/ps")" = 1 ] || { bad=$((bad+1)); echo "ps shows a copy of itself"; }
# Its own line looks as ever: running, and alone.
n=$((n+1)); s=$("$w/ps" -eo stat,nlwp,args | grep "$w/ps" | head -1); case $s in R*" 1 "*) ;; *) bad=$((bad+1)); echo "ps shows itself as: $s";; esac
# Also for a parent that doesn't care about children.
n=$((n+1)); for try in 1 2 3; do (trap '' CHLD; "$w/ps" -eo pid,args | others) > "$w/a"; "$w/ps" -eo pid,args | others > "$w/b"; cmp -s "$w/a" "$w/b" && break; done
cmp -s "$w/a" "$w/b" || { bad=$((bad+1)); echo "different when children are ignored"; diff "$w/a" "$w/b" | head -4; }
# Little memory: the right answer, or what the original does with as much. With the least of all also a clear no.
for c in "ps aux" "ps -eo pid,args" "ps axf" "pgrep -f id" "pgrep -af conf" "pkill -0 -c -f id" "ss -tan" "lsof -nP -i" "top -b -n1 -p 1"; do for v in 1300 1500 1800 2100 2500 3000 3500 4000 5000 6000 8000 12000; do
  n=$((n+1)); set -- $c; t=$1; shift; for try in 1 2 3; do
    "$t" "$@" 2>&1 | others | grep -v "^top\|^%Cpu\|^MiB" > "$w/a"; (ulimit -v $v; exec "$w/$t" "$@") > "$w/raw" 2>&1; s=$?; others < "$w/raw" | grep -v "^top\|^%Cpu\|^MiB" > "$w/b"; [ $s = 0 ] && cmp -s "$w/a" "$w/b" && break
    # 1.3 MB is hardly more than the program itself. To say that it isn't enough is right there, and only there.
    [ $v = 1300 ] && [ $s = 127 ] && [ "$(cat "$w/raw")" = "$t: out of memory" ] && break
    (ulimit -v $v; exec -a "$w/$t" "$(command -v "$t")" "$@") > "$w/c" 2>&1; [ $s = $? ] && cmp -s "$w/raw" "$w/c" && break; false; done || { bad=$((bad+1)); echo "DIFFERENT with $v KB: $c: exit $s, $(head -c 200 "$w/raw")"; }; done; done
# With a signal sent already it can't start over. It says so, and not with the status for "nobody".
for v in $(seq 1600 40 4000); do n=$((n+1)); (ulimit -v $v; BPROC_WHY=1 exec "$w/pkill" -0 -e -f id) > "$w/raw" 2>&1; s=$?
  if grep -q "to the original" "$w/raw"; then continue; elif grep -q "out of memory" "$w/raw"; then half=$((${half:-0}+1)); [ $s = 3 ]; else [ $s = 0 ]; fi || { bad=$((bad+1)); echo "pkill with $v KB: exit $s, $(tail -n1 "$w/raw")"; }; done; echo "${half:-0} times out of memory among the signals"
# Nobody there to ask.
n=$((n+1)); s=$(unshare -m sh -c "mount --bind $w/ps /usr/bin/ps; ulimit -v 1500; $w/ps -ef 2>&1; echo \$?" | paste -sd' '); [ "$s" = "ps: out of memory 127" ] || { bad=$((bad+1)); echo "alone without memory: $s"; }
echo "$((n-bad)) of $n right"; [ $bad = 0 ]
