#!/bin/sh
# Compile a fresh extraction of the exact source offered for submission.
set -eu
cd "$(dirname "$0")"
mkdir "$1"
dest=$(cd "$1" && pwd)
python3 - <<'PY'
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
from pathlib import Path
with ZipFile('source.zip','w') as z:
    z.writestr(ZipInfo('main.tex'), Path('main.tex').read_bytes(), compress_type=ZIP_DEFLATED)
PY
unzip -q source.zip -d "$dest"
(
  cd "$dest"
  export SOURCE_DATE_EPOCH=1798329600
  for pass in 1 2 3; do
    pdflatex -no-shell-escape -interaction=nonstopmode -halt-on-error main.tex > "pass-$pass.log"
  done
  pdftoppm -scale-to 990 -png main.pdf page
)
cp "$dest/main.pdf" paper.pdf
