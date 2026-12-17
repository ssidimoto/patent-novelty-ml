
# Report (LaTeX)

Format: two-column IEEE conference. The main text is at most 4 pages; acknowledgements,
references and the appendix may go on extra pages.

## Build

Needs a LaTeX distribution, e.g. BasicTeX (`brew install --cask basictex`) or MacTeX
(`brew install --cask mactex-no-gui`). `make` uses `latexmk` when it is installed, and otherwise
runs `pdflatex` and `bibtex` directly (BasicTeX has no `latexmk`; add it with `sudo tlmgr install latexmk`).

```bash
make         # builds report.pdf
make clean   # removes build files and report.pdf
```

On Overleaf: upload this folder and compile `report.tex`.

## Files

| File                             | Content                                                                                     |
| -------------------------------- | ------------------------------------------------------------------------------------------- |
| `report.tex`                     | The report                                                                                  |
| `references.bib`                 | Bibliography, cited with `\cite{key}`                                                       |
| `generated/`                     | Number macros (`numbers.tex`, `short_numbers.tex`, `r6b.tex`) and the two tables (`tab_ladder.tex`, `tab_robust.tex`), written by `make tables` |
| `figures/`                       | The two figures, written by `make tables`                                                   |
| `IEEEtran.cls`, `IEEEtran.bst`   | IEEE class and bibliography style (from CTAN), so the build does not rely on the installed TeX distribution |
| `Makefile`                       | Build with `latexmk`, or `pdflatex` and `bibtex` when `latexmk` is missing                   |

Do not edit `generated/` or `figures/` by hand: run `make tables` from the repository root.
