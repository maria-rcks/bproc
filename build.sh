#!/bin/bash
# Builds bproc, one small static program for all names.   usage: ./build.sh [OUT]
#
# Blood emits LLVM IR, clang and lld link it against musl as one piece. Most calls last less than half
# a millisecond, so the start is what counts, and the rest of this file is about that. Needs blood
# 0.0.22, clang 16 or newer, lld and musl's development files (musl-tools on Debian and Ubuntu).
set -eu
cd "$(dirname "$0")"; out=$(realpath -m "${1:-./bproc}")
w=$(mktemp -d); trap 'rm -rf "$w"' EXIT
blood build bproc.main --emit ir -o "$w/ir"
cflags=$(sed -n 's/^cflags: //p' "$w/ir/MANIFEST.txt" | sed 's/-fPIC/-fno-pic/')
# The runtime's crash reporter costs seven system calls per start. A crash still ends the program.
sed -i '/^@llvm.global_ctors = /d' "$w"/ir/*.ll
# Blood's block cache reads /proc/self/environ and maps 2 MiB before the first allocation. Start with
# it settled as BLOOD_RT_NOCACHE=1 would leave it (0x80000000 | 0x20000000), so blocks are malloc's.
rt=("$w"/ir/*-rt.ll)
if grep -q '^@__blood_rt_tls = .*{ i64 4294967296, ' "${rt[@]}"; then
  sed -i '/^@__blood_rt_tls = /s/{ i64 4294967296, /{ i64 6979321856, /' "${rt[@]}"
elif grep -Fxq '@__blood_rt_tls = hidden thread_local(initialexec) global [512 x i8] zeroinitializer, align 16' "${rt[@]}"; then
  # In 0.0.23 the flags still occupy the low 32 bits of slot zero, but the rest starts at zero.
  printf -v zeros '\\\\00%.0s' {1..508}
  sed -i '/^@__blood_rt_tls = /s/zeroinitializer/c"\\00\\00\\00\\A0'"$zeros"'"/' "${rt[@]}"
else
  echo "the runtime's thread state moved; check build.sh" >&2; exit 1
fi
# There are no threads here, so what the runtime keeps per thread is ordinary data. That saves the C library
# from mapping a block for it at each start.
sed -i 's/ thread_local(initialexec) / /; s/call ptr @llvm.threadlocal.address.p0(ptr \(@[A-Za-z0-9_.]*\))/getelementptr i8, ptr \1, i64 0/; /^declare ptr @llvm.threadlocal.address/d' "$w"/ir/*.ll
! grep -q 'thread_local\|@llvm.threadlocal' "$w"/ir/*.ll || { echo "the runtime's thread state is written in a new way; check build.sh" >&2; exit 1; }
# Without memory the original takes over, or it says so: build/heap.c has the runtime's function for that.
grep -q '^define hidden void @__blood_trap_arena_out_of_memory(' "$w"/ir/*.ll || { echo "the runtime ends in another way without memory; check build.sh" >&2; exit 1; }
sed -i 's/^define hidden void @__blood_trap_arena_out_of_memory(\(.*\)$/declare hidden void @__blood_trap_arena_out_of_memory(ptr) cold noreturn nounwind\ndefine hidden void @bproc_unused_trap(\1/' "$w"/ir/*.ll
# Ask LLVM to limit code growth across the applets, including during link-time optimization.
sed -i '/^attributes #0 = /s/{ nounwind/{ optsize nounwind/; /^define /s/ align 64 #0/ align 16 #0/' "$w"/ir/*.ll
mkdir "$w/o"
ls "$w"/ir/*.ll | xargs -P "$(nproc)" -I{} sh -c 'clang -c '"$cflags"' -flto=full "$1" -o "$2/$(basename "$1").o"' _ {} "$w/o"
# Runs first, and hands over to the original on a processor without AVX2.
clang -c -O2 -march=x86-64 -mno-sse -ffreestanding -fno-builtin -fno-stack-protector -fno-pic -fno-jump-tables build/start.c -o "$w/o/start.o"
clang -c -O2 -march=x86-64-v3 -fno-builtin -fno-stack-protector -fno-pic --target=x86_64-unknown-linux-gnu -flto=full build/heap.c -o "$w/o/heap.o"
# What the usual calls run comes first and close together, as build/order.txt lists it: a start then needs few
# pages of the program. The compiler ends names with a sum, so each is looked up. An old list only costs time.
grep -hoE '^define[^@]*@"?[^"(]+' "$w"/ir/*.ll | sed 's/.*@"\?//' | awk 'NR == FNR { n = $0; sub(/\$[0-9a-f]+$/, "", n); full[n] = $0; next } { print ($0 in full ? full[$0] : $0) }' - build/order.txt > "$w/order"
clang -c -O2 -march=x86-64-v3 -fno-builtin -fno-stack-protector -fno-pic build/hands.c -o "$w/o/hands.o"
m=${MUSL:-/usr/lib/x86_64-linux-musl}
clang -O2 -march=x86-64-v3 -flto=full -fuse-ld=lld -static -nostdlib -Wl,--gc-sections -Wl,-O2 -Wl,-s -Wl,--build-id=none \
  -Wl,--symbol-ordering-file="$w/order" -Wl,--no-warn-symbol-ordering -Wl,-z,norelro -Wl,-z,noseparate-code -Wl,-e,kit_start "$m/crt1.o" "$w"/o/*.o "$m/libc.a" "$(clang --print-libgcc-file-name)" -o "$w/bproc"
# Both lists of names have to be the same.
[ "$(grep -o '" ps ss [^"]*"' build/start.c)" = "$(grep -o '" ps ss [^"]*"' src/main.blood)" ] || { echo "build/start.c and src/main.blood name different tools" >&2; exit 1; }
# Our tools know themselves and each other by the note in build/start.c. Without it, two of them could start
# each other for ever.
head -c 1024 "$w/bproc" | tr '\0' ' ' | grep -aq 'blood-tool  bproc' || { echo "the mark isn't at the start of the file; check build.sh" >&2; exit 1; }
mv "$w/bproc" "$out"
