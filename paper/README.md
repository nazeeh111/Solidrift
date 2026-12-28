# Reducing triangle meshes while preserving a measured geometry failure

[Paper](paper.pdf) · [LaTeX source archive](source.zip) · [Benchmarks](../benchmarks/README.md) · [Native cases](../docs/REDUCTION.md)

The archive contains `main.tex` with an inline bibliography, six generated table fragments and two vector figures. Extract it to a clean directory and run `pdflatex -no-shell-escape -halt-on-error main.tex` three times. No external file downloads, generated bibliography or shell escape are required by the manuscript.

From the repository root, use `python3 paper/tables.py --check` to compare the tables against the benchmark and matching records. To regenerate the figures, run `python3 paper/draw.py` with ReportLab 4.4.10. Use `--check` for a byte comparison. The figure inputs are the trial curves, the tetrahedral coordinates and the measured output bounds.

Run `paper/build.sh /absolute/path/to/new-directory` with Python, unzip, pdfLaTeX and Poppler to assemble the archive, compile an extraction from scratch and render every page for inspection. The included PDF was checked page by page. Confirm authorship and disclosures before any submission. No arXiv submission or peer review is claimed.
