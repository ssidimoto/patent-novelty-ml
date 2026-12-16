# Re-run the analyses of the report from the replication package and compare them with the committed results.
# `make help` lists the targets. See README.md, section "Reproducing the results".
#
# Every re-run writes into reproduction/ (REPORTS_DIR), never into reports/, which holds the committed results.

PYTHON ?= python3
VENV   ?= .venv
PY     := $(VENV)/bin/python

FULL_OUT  ?= reproduction/reports
QUICK_OUT ?= reproduction/quick
TABLE1_OUT ?= reproduction/table1

.PHONY: help setup data test table1 quick reproduce reproduce-test check tables report analyses \
        rehearsal posthoc-val posthoc-test lgbm robustness variance hypotheses g3 g2

help:  ## list the targets
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | sed 's/:.*## /\t/' | awk -F'\t' '{printf "  make %-15s %s\n", $$1, $$2}'

setup:  ## create .venv and install the pinned packages (PYTHON=python3.11 to choose the interpreter)
	@if [ -x $(PY) ]; then echo "$(VENV) already exists: left as is (delete it to rebuild)"; else \
		$(PYTHON) -m venv $(VENV) && $(PY) -m pip install --upgrade pip && $(PY) -m pip install -r requirements.txt; fi

data:  ## extract replication/data.tar.gz into data/ and verify the checksums
	@if [ -f data/processed/slice.parquet ] && [ ! -f data/MANIFEST.sha256 ]; then \
		echo "data/ holds a full build: the replication package would overwrite it. Use a fresh clone."; exit 1; fi
	tar -xzf replication/data.tar.gz
	sha256sum -c data/MANIFEST.sha256 2>/dev/null || shasum -a 256 -c data/MANIFEST.sha256

test:  ## unit tests and leakage checks (about 1 min)
	$(PY) -m pytest -q

table1:  ## Table I of the report (groups vs M0, validation and test), 2,000 draws, exact check (about 3 min)
	$(MAKE) -j2 posthoc-val posthoc-test OUT=$(TABLE1_OUT) NB=2000
	$(PY) scripts/check_reproduction.py --reproduced $(TABLE1_OUT) --only posthoc_groups/

quick:  ## every analysis with 200 bootstrap draws; compares point estimates (about 40 min with -j4)
	$(MAKE) analyses OUT=$(QUICK_OUT) NB=200 NB_ROB=200
	$(PY) scripts/check_reproduction.py --reproduced $(QUICK_OUT) --quick

reproduce:  ## every analysis with the committed number of draws; compares everything (about 1 h with -j4)
	$(MAKE) analyses OUT=$(FULL_OUT) NB=2000 NB_ROB=1000
	$(PY) scripts/check_reproduction.py --reproduced $(FULL_OUT)

reproduce-test:  ## re-execute the pre-registered test run into reproduction/reports/test_run and check it (about 1 h)
	REPORTS_DIR=$(FULL_OUT) $(PY) scripts/reproduce_test.py --n-boot 2000
	$(PY) scripts/check_reproduction.py --reproduced $(FULL_OUT) --only test_run/

check:  ## compare reproduction/reports with reports (after `make reproduce` and/or `make reproduce-test`)
	$(PY) scripts/check_reproduction.py --reproduced $(FULL_OUT)

tables:  ## regenerate tex/generated/ and tex/figures/ from reports/ (seconds); `git diff tex/` should be empty
	$(PY) scripts/make_report_tables.py
	$(PY) scripts/make_short_report.py

report:  ## build tex/report.pdf (needs a LaTeX distribution with latexmk or pdflatex + bibtex)
	$(MAKE) -C tex

# ---------------------------------------------------------------- one target per analysis, so `make -j4` runs them in parallel
OUT    ?= $(FULL_OUT)
NB     ?= 2000
NB_ROB ?= 1000
RUN     = REPORTS_DIR=$(OUT) $(PY)

analyses: rehearsal posthoc-val posthoc-test lgbm robustness variance hypotheses g3 g2

rehearsal:     ; $(RUN) scripts/rehearse_test_run.py --n-boot $(NB)
posthoc-val:   ; $(RUN) scripts/posthoc_groups.py --split val --n-boot $(NB)
posthoc-test:  ; $(RUN) scripts/posthoc_groups.py --split test --n-boot $(NB)
lgbm:          ; $(RUN) scripts/run_ladder.py --model lgbm --no-text --n-boot $(NB)
robustness:    ; $(RUN) scripts/run_robustness.py --n-boot $(NB_ROB)
variance:      ; $(RUN) scripts/run_variance.py
hypotheses:    ; $(RUN) scripts/p23_hypotheses.py
g3:            ; $(RUN) scripts/p3_g3_r6b.py
g2:            ; $(RUN) scripts/g2_subsets.py
