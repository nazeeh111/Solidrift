#!/bin/sh
# Use fresh, trusted, pinned checkouts. Keep user data outside the working tree.
set -eu
if [ "$#" != 4 ]; then
  echo 'usage: benchmarks/reproduce.sh AFFECTED_SOURCE CONTROL_SOURCE MESHOPTIMIZER_SOURCE NEW_OUTPUT' >&2
  exit 2
fi
old=$1
fixed=$2
opt=$3
out=$4
check_source() {
  if [ "$(git -C "$1" rev-parse HEAD)" != "$2" ] || [ -n "$(git -C "$1" status --short)" ]; then
    echo "expected clean source at $2 for $1" >&2
    exit 2
  fi
}
check_source "$old" 382a81fbf7681f920764ca98ec8f5403fc1935f9
check_source "$fixed" 2800e3b453e4c16b4c28530d8cdaa6451d423369
check_source "$opt" 6daea4695c48338363b08022d2fb15deaef6ac09
mkdir "$out"
tools/native/build.sh "$old" "$out/pre" operations
tools/native/build.sh "$fixed" "$out/post" operations
"${CXX:-c++}" -std=c++17 -O2 -ffp-contract=off -I"$opt/src" benchmarks/meshopt.cpp \
  "$opt/src/simplifier.cpp" -o "$out/meshopt"
a="$out/pre/operations"
b="$out/post/operations"
python3 -m benchmarks.run "$a" "$b" "$out/initial"
python3 -m benchmarks.run "$a" "$b" "$out/skew" --fresh
python3 -m benchmarks.run "$a" "$b" "$out/ripple" --ripple
python3 -m benchmarks.run "$a" "$b" "$out/barrel" --barrel
python3 -m benchmarks.models "$fixed" "$a" "$b" "$out/meshopt" "$out/models"
python3 -m benchmarks.compare "$out"
