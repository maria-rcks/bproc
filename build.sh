#!/bin/sh
# Builds ./bproc, one static program for all names.   usage: build.sh [OUT]
set -eu
cd "$(dirname "$0")"
kit/build.sh "${1:-./bproc}" . bproc.main
