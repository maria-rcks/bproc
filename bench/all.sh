#!/bin/bash
# The whole measurement, twice in a row, into docs/numbers.jsonl.   usage: bench/all.sh RIVALS, in the repository
#
# RIVALS is a folder with the rivals as static programs: busybox, toybox, uu-ps, uu-pgrep, uu-free, procs and
# somo. One that is missing is left out. Needs docker, gcc, musl-gcc, a built ./bproc and an idle machine with
# 8 cores and 8 GB. `ROUNDS="150 11 7"` are the rounds with a quiet system, many sockets and many processes.
set -eu
r=$(realpath "$1"); w=$(mktemp -d); active=
down() {
  [[ -n $active ]] || return 0
  # Docker also accepts names in place of IDs. Never remove a replacement by mistake.
  local identity
  identity=$(docker inspect --type container --format '{{.Id}} {{.Name}}' "$active") || return 1
  if [[ $identity != "$active /$name" ]]; then
    echo "refusing to remove a container other than $name" >&2
    return 1
  fi
  docker rm -f "$active" >/dev/null || return 1
  active=
}
trap 'trap "" HUP INT TERM; down || :; rm -rf "$w"' EXIT
trap 'exit 1' HUP INT TERM
read -r a b c <<< "${ROUNDS:-150 11 7}"
gcc -O2 -static -o "$w/turns" bench/turns.c; musl-gcc -O1 -static -s -o "$w/zoo-wait" test/wait.c
printf 'FROM debian:trixie\nRUN apt-get update -qq && apt-get install -y -qq --no-install-recommends procps iproute2 lsof psmisc util-linux util-linux-extra mount python3 >/dev/null 2>&1\n' | docker build -q -t bproc-bench - >/dev/null
up() { # NAME PROCESSES SOCKETS
  name="bproc-${w##*/}-$pass-$1"
  local created interrupted=
  # Defer cancellation until a successful start has been recorded for the exit trap.
  trap 'interrupted=yes' HUP INT TERM
  created=$(docker run -d --name "$name" --privileged --ulimit nofile=65536:65536 -v "$PWD:/w:ro" -v "$r:/rivals:ro" -v "$w:/bench:ro" bproc-bench sleep infinity)
  [[ $created =~ ^[0-9a-f]{64}$ ]] || { echo "invalid docker run ID for $name" >&2; exit 1; }
  active=$created
  trap 'exit 1' HUP INT TERM
  [[ -z $interrupted ]] || exit 1
  docker exec "$active" sh -c 'mkdir /t /r; cp /w/bproc /t/; cp /rivals/* /bench/turns /r/; cp /bench/zoo-wait /tmp/; for t in ps ss lsof free kill pgrep uptime mount; do ln -s bproc /t/$t; done'
  docker exec -d "$active" sh -c "exec python3 -B /w/bench/crowd.py $2 $3 > /tmp/log"
  for _ in $(seq 90); do docker exec "$active" grep -q ready /tmp/log 2>/dev/null && return; sleep 1; done; echo "the crowd never got ready" >&2; exit 1
}
run() { docker exec "$active" python3 -B /w/bench/run.py "$1" "$2" >> "$w/out"; }
for pass in 1 2; do
  up small 90 200; run small "$a"; down
  up net 200 10000; run net "$b"; down
  up crowd 10000 2000; run crowd "$c"; run one "$c"; down
done
python3 bench/page.py "$w/out"
mv "$w/out" docs/numbers.jsonl
