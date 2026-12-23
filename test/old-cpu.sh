#!/bin/sh
# bproc on a processor without AVX2: the original has to run, however bproc was started.
# usage: test/old-cpu.sh BPROC      needs qemu-user and the originals
set -u
w=$(mktemp -d); trap 'rm -rf "$w"' EXIT; b=$(realpath "$1"); ln -s "$b" "$w/ps"; ln -s "$b" "$w/true"; bad=0; n=0
q() { qemu-x86_64 -cpu Nehalem "$@" 2>&1; }
check() { n=$((n+1)); [ "$1" = "$2" ] || { bad=$((bad+1)); echo "WRONG: $3: $1 | $2"; }; }
want=$(ps -p 1 -o pid,comm)
check "$(q "$w/ps" -p 1 -o pid,comm)" "$want" "a link"
check "$(q "$b" ps -p 1 -o pid,comm)" "$want" "bproc ps"
check "$(q -0 ps "$b" -p 1 -o pid,comm)" "$want" "another name for the file"
check "$(q "$b" /some/where/ps -p 1 -o pid,comm)" "$want" "bproc with a path"
check "$(q "$b" ps --version)" "$(ps --version)" "one word"
# Programs that aren't bproc's are never started.
for c in "$b true" "$b" "$w/true" "$b s" "$b p"; do n=$((n+1)); q $c >/dev/null; r=$?; [ $r = 127 ] || { bad=$((bad+1)); echo "WRONG: $c: exit $r"; }; done
echo "$((n-bad)) of $n right"; exit $bad
