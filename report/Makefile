MAIN = report
OPTS = -synctex=1 -interaction=nonstopmode -file-line-error

# MacTeX and BasicTeX install in TEXBIN; a terminal opened before the install does not have it on PATH yet.
TEXBIN = /Library/TeX/texbin
RUN = PATH="$(TEXBIN):$$PATH"
LATEXMK := $(shell PATH="$(TEXBIN):$$PATH"; command -v latexmk)

all: $(MAIN).pdf

$(MAIN).pdf: $(MAIN).tex references.bib IEEEtran.cls IEEEtran.bst $(wildcard figures/*)
ifneq ($(LATEXMK),)
	$(RUN) latexmk -pdf $(OPTS) $(MAIN).tex
else
	# No latexmk (e.g. BasicTeX): run pdflatex and bibtex by hand.
	$(RUN) pdflatex $(OPTS) $(MAIN).tex
	-$(RUN) bibtex $(MAIN)
	$(RUN) pdflatex $(OPTS) $(MAIN).tex
	$(RUN) pdflatex $(OPTS) $(MAIN).tex
endif

clean:
	rm -f $(MAIN).aux $(MAIN).bbl $(MAIN).blg \
		$(MAIN).log $(MAIN).out $(MAIN).toc \
		$(MAIN).lof $(MAIN).lot $(MAIN).fls \
		$(MAIN).fdb_latexmk $(MAIN).synctex.gz $(MAIN).pdf

.PHONY: all clean
