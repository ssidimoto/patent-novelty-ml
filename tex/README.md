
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

| File                               | Content                                                                                                     |
| ---------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| `report.tex`                     | The report. Title, authors and section text are placeholders to replace; comments say what each part covers |
| `references.bib`                 | Bibliography, cited with `\cite{key}`                                                                     |
| `IEEEtran.cls`, `IEEEtran.bst` | IEEE class and bibliography style (from CTAN), so the build does not rely on the installed TeX distribution |
| `figures/`                       | Figures, included with `\includegraphics{figures/...}` (create the folder when adding the first one)      |
| `Makefile`                       | Build with `latexmk`                                                                                      |

BibTeX warns "I found no \citation commands" until the report contains a `\cite`; ignore it until then.
