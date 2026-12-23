#!/bin/bash
# Builds bproc, one small static program for all names.   usage: ./build.sh [OUT]
#
# Blood emits LLVM IR, clang and lld link it against musl as one piece. Most calls last less than half
# a millisecond, so the start is what counts, and the rest of this file is about that. Needs blood
# 0.0.20, clang 16 or newer, lld and musl's development files (musl-tools on Debian and Ubuntu).
set -eu
cd "$(dirname "$0")"; out=$(realpath -m "${1:-./bproc}")
w=$(mktemp -d); trap 'rm -rf "$w"' EXIT
blood build bproc.main --emit ir -o "$w/ir"
cflags=$(sed -n 's/^cflags: //p' "$w/ir/MANIFEST.txt" | sed 's/-fPIC/-fno-pic/')
# The runtime's crash reporter costs seven system calls per start. A crash still ends the program.
sed -i '/^@llvm.global_ctors = /d' "$w"/ir/*.ll
# Blood's block cache reads /proc/self/environ and maps 2 MiB before the first allocation. Start with
# it settled as BLOOD_RT_NOCACHE=1 would leave it (0x80000000 | 0x20000000), so blocks are malloc's.
grep -q '^@__blood_rt_tls = .*{ i64 4294967296, ' "$w"/ir/*-rt.ll || { echo "the runtime's thread state moved; check build.sh" >&2; exit 1; }
sed -i '/^@__blood_rt_tls = /s/{ i64 4294967296, /{ i64 6979321856, /' "$w"/ir/*-rt.ll
mkdir "$w/o"
ls "$w"/ir/*.ll | xargs -P "$(nproc)" -I{} sh -c 'clang -c '"$cflags"' -flto=full "$1" -o "$2/$(basename "$1").o"' _ {} "$w/o"
# Runs first, and hands over to the original on a processor without AVX2.
clang -c -O2 -march=x86-64 -mno-sse -ffreestanding -fno-builtin -fno-stack-protector -fno-pic -fno-jump-tables build/start.c -o "$w/o/start.o"
m=${MUSL:-/usr/lib/x86_64-linux-musl}
clang -O2 -march=x86-64-v3 -flto=full -fuse-ld=lld -static -nostdlib -Wl,--gc-sections -Wl,-O2 -Wl,-s -Wl,--build-id=none \
  -Wl,-z,norelro -Wl,-z,noseparate-code -Wl,-e,kit_start "$m/crt1.o" "$m/crti.o" "$w"/o/*.o "$m/libc.a" "$(clang --print-libgcc-file-name)" "$m/crtn.o" -o "$w/bproc"
# Both lists of names have to be the same.
[ "$(grep -o '" ps ss [^"]*"' build/start.c)" = "$(grep -o '" ps ss [^"]*"' src/main.blood)" ] || { echo "build/start.c and src/main.blood name different tools" >&2; exit 1; }
# Our tools know themselves and each other by the note in build/start.c. Without it, two of them could start
# each other for ever.
head -c 1024 "$w/bproc" | tr '\0' ' ' | grep -aq 'blood-tool  bproc' || { echo "the mark isn't at the start of the file; check build.sh" >&2; exit 1; }
mv "$w/bproc" "$out"
