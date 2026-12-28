#!/bin/sh
# Build the serial core from a trusted pinned checkout, in a fresh directory.
set -eu
root=$(cd "$1" && pwd)
dest=$2
case "${3:-ingest}" in
  ingest|operations|mirror) target=${3:-ingest} ;;
  *) echo 'expected ingest, operations or mirror' >&2; exit 2 ;;
esac
mkdir "$dest"
source=$(cd "$(dirname "$0")" && pwd)/$target.cpp
cd "$dest"
cxx=${CXX:-c++}
if test -f "$root/cmake/version.h.in"; then
  mkdir manifold
  python3 - "$root" <<'PY'
from pathlib import Path
import re
import sys
root = Path(sys.argv[1])
cmake = (root/'CMakeLists.txt').read_text()
header = (root/'cmake/version.h.in').read_text()
numbers = []
for key in ('MAJOR', 'MINOR', 'PATCH'):
    token = 'MANIFOLD_VERSION_' + key
    version = re.search(r'set\(' + token + r' (\d+)\)', cmake)[1]
    header = header.replace('@' + token + '@', version)
    numbers.append(version)
header = header.replace('@MANIFOLD_VERSION@', '.'.join(numbers)).replace('@MANIFOLD_VERSION_SUFFIX@', '')
Path('manifold/version.h').write_text(header)
PY
fi
for unit in "$root"/src/*.cpp; do
  "$cxx" -std=c++20 -O2 -ffp-contract=off -DMANIFOLD_PAR=-1 -I. -I"$root/include" -c "$unit"
done
ar rcs libmanifold.a ./*.o
"$cxx" -std=c++20 -DMANIFOLD_PAR=-1 -I. -I"$root/include" "$source" libmanifold.a -o "$target"

if test "$target" = ingest; then
  "$cxx" -std=c++20 -DMANIFOLD_PAR=-1 -I. -I"$root/include" "$(dirname "$source")/roundtrip.cpp" libmanifold.a -o roundtrip
fi
