#!/bin/sh
# For a fresh CI scratch directory. Do not update an existing tree.
set -eu
mkdir "$1"
git init "$1"
git -C "$1" fetch --depth=1 https://github.com/zeux/meshoptimizer.git 6daea4695c48338363b08022d2fb15deaef6ac09
git -C "$1" checkout --detach FETCH_HEAD
src="$1/src"
"${CXX:-c++}" -std=c++17 -O2 -ffp-contract=off -I"$src" benchmarks/meshopt.cpp "$src/simplifier.cpp" -o "$1/meshopt"
