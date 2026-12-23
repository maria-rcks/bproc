#!/bin/bash
# bproc and the originals on a crowd, one after the other.   usage: crowd.sh BPROC, as root in the
# container that runs bench/crowd.py. A list of thousands is read by several copies of bproc at once, and
# nobody may see that in the answer.
set -u
w=$(mktemp -d); trap 'rm -rf "$w"' EXIT; chmod 755 "$w"; bad=0; n=0
for t in ps pgrep pkill ss lsof; do ln -s "$(realpath "$1")" "$w/$t"; done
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
echo "$((n-bad)) of $n right"; [ $bad = 0 ]
