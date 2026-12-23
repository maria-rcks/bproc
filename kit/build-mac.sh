#!/bin/bash
# Build for Apple silicon in two halves, so that the Mac needs nothing but clang.
#   build-mac.sh emit DIR FOLDER ENTRY   on Linux: writes LLVM IR to DIR
#   build-mac.sh link DIR OUT            on a Mac: compiles and links it
set -eu
case "${1:-}" in
emit) out=$(realpath -m "$2"); cd "$3" && blood build "$4" --target macos-arm64 --emit ir -o "$out" ;;
link)
  dir=$(cd "$2" && pwd); out=$3; w=$(mktemp -d); trap 'rm -rf "$w"' EXIT; min=-mmacosx-version-min=${MACOS_MIN:-15.0}
  cflags="$(sed -n 's/^cflags: //p' "$dir/MANIFEST.txt") $min -Wno-override-module"
  ls "$dir"/*.ll | xargs -P "$(getconf _NPROCESSORS_ONLN)" -I{} sh -c 'clang -c '"$cflags"' "$1" -o "$2/$(basename "$1").o"' _ {} "$w"
  clang -O2 "$min" -Wl,-dead_strip "$w"/*.o -o "$out" ;;
*) sed -n 3,4p "$0" >&2; exit 2 ;;
esac
