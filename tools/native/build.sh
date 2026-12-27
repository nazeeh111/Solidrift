#!/bin/sh
# Build only the serial core from an existing, trusted upstream checkout.
set -eu
root=$(cd "$1" && pwd)
dest=$2
mkdir "$dest"
source=$(cd "$(dirname "$0")" && pwd)/ingest.cpp
cd "$dest"
cxx=${CXX:-c++}
for unit in "$root"/src/*.cpp; do
  "$cxx" -std=c++20 -O2 -ffp-contract=off -DMANIFOLD_PAR=-1 -I"$root/include" -c "$unit"
done
ar rcs libmanifold.a ./*.o
"$cxx" -std=c++20 -DMANIFOLD_PAR=-1 -I"$root/include" "$source" libmanifold.a -o ingest
