#!/bin/bash
# The whole measurement, twice in a row, into docs/numbers.jsonl.   usage: bench/all.sh RIVALS, in the repository
#
# RIVALS is a folder with the rivals as static programs: busybox, toybox, uu-ps, uu-pgrep, uu-pidof, uu-pwdx, uu-free, procs and
# somo. One that is missing is left out. Needs docker, gcc, musl-gcc, a built ./bproc and an idle machine with
# 8 cores and 8 GB. `ROUNDS="150 11 7"` are the rounds with a quiet system, many sockets and many processes.
set -eu
r=$(realpath "$1"); w=$(mktemp -d); trap 'rm -rf "$w"; docker rm -f small net crowd >/dev/null 2>&1' EXIT; read -r a b c <<< "${ROUNDS:-150 11 7}"
gcc -O2 -static -o "$w/turns" bench/turns.c; musl-gcc -O1 -static -s -o "$w/zoo-wait" test/wait.c
printf 'FROM debian:trixie\nRUN apt-get update -qq && apt-get install -y -qq --no-install-recommends sysvinit-utils procps iproute2 lsof psmisc util-linux util-linux-extra mount python3 >/dev/null 2>&1\n' | docker build -q -t bproc-bench - >/dev/null
up() { # NAME PROCESSES SOCKETS
  docker rm -f "$1" >/dev/null 2>&1 || true
  docker run -d --name "$1" --privileged --ulimit nofile=65536:65536 -v "$PWD:/w:ro" -v "$r:/rivals:ro" -v "$w:/bench:ro" bproc-bench sleep infinity >/dev/null
  docker exec "$1" sh -c 'mkdir /t /r; cp /w/bproc /t/; cp /rivals/* /bench/turns /r/; cp /bench/zoo-wait /tmp/; for t in ps ss lsof free kill pgrep uptime mount pidof pstree pwdx; do ln -s bproc /t/$t; done'
  docker exec -d "$1" sh -c "exec python3 -B /w/bench/crowd.py $2 $3 > /tmp/log"
  for _ in $(seq 90); do docker exec "$1" grep -q ready /tmp/log 2>/dev/null && return; sleep 1; done; echo "the crowd never got ready" >&2; exit 1
}
run() { docker exec "$1" python3 -B /w/bench/run.py "$2" "$3" >> "$w/out"; }
for _ in 1 2; do
  up small 90 200; run small small "$a"; docker rm -f small >/dev/null
  up net 200 10000; run net net "$b"; docker rm -f net >/dev/null
  up crowd 10000 2000; run crowd crowd "$c"; run crowd one "$c"; docker rm -f crowd >/dev/null
done
mv "$w/out" docs/numbers.jsonl; python3 bench/page.py
