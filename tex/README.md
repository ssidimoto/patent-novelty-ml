# Report (LaTeX)

Two-column IEEE conference format. The main text is limited to 4 pages. The references start on a new page and are
followed by the appendix (ethical risk assessment, use of AI); neither counts toward the limit.

## Build

- **Locally:** run `make` in this folder, or `make report` from the repository root. It needs a LaTeX distribution,
  and uses `latexmk` when installed, otherwise `pdflatex` and `bibtex`.
- **On Overleaf:** upload this folder and compile `report.tex`.

## Files

| File / folder                  | Content                                                                                       |
| ------------------------------ | --------------------------------------------------------------------------------------------- |
| `report.tex`                   | the report                                                                                    |
| `references.bib`               | bibliography                                                                                  |
| `generated/`                   | tables and number macros written by `scripts/report/make_ladder_numbers.py` and `scripts/report/make_tables_figures.py` from `results/`; do not edit by hand |
| `figures/`                     | the two figures, written by `scripts/report/make_tables_figures.py`                                    |
| `IEEEtran.cls`, `IEEEtran.bst` | IEEE class and bibliography style (from CTAN), so the build does not depend on the installed distribution |
| `Makefile`                     | build with `latexmk`, or with `pdflatex` + `bibtex`                                           |

To regenerate `generated/` and `figures/` from the result files, run `make tables` from the repository root. Then
`git status tex/` should show no change.
