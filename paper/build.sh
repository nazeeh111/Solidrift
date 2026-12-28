#!/bin/sh
# Compile a fresh extraction of the exact source offered for submission.
set -eu
cd "$(dirname "$0")"
python3 tables.py --check
mkdir "$1"
dest=$(cd "$1" && pwd)
python3 - <<'PY'
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
from pathlib import Path
with ZipFile('source.zip','w') as z:
    for name in ('main.tex', 'panels.tex', 'models.tex', 'cpu.tex', 'development.tex',
                 'reflection.tex', 'matchings.tex', 'curves.pdf', 'tetrahedra.pdf'):
        z.writestr(ZipInfo(name), Path(name).read_bytes(), compress_type=ZIP_DEFLATED)
PY
unzip -q source.zip -d "$dest"
(
  cd "$dest"
  export SOURCE_DATE_EPOCH=1798329600
  for pass in 1 2 3; do
    pdflatex -no-shell-escape -interaction=nonstopmode -halt-on-error main.tex > "pass-$pass.log"
  done
  if grep -Eq 'Overfull|undefined references|Citation .* undefined' main.log; then
    grep -E 'Overfull|undefined references|Citation .* undefined' main.log
    exit 1
  fi
  pdftoppm -scale-to 1100 -png main.pdf page
)
cp "$dest/main.pdf" paper.pdf
