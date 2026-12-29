# Build from this directory. The verification target needs the full repository.
export SOURCE_DATE_EPOCH := 1797465600
export TZ := UTC
PYTHON ?= python3
OUT ?= build

.PHONY: all check artifacts clean
all:
	latexmk -pdf -interaction=nonstopmode -halt-on-error -outdir="$(OUT)" paper.tex

check:
	$(PYTHON) ../../../../tools/acg_verify.py --strict --complete
	$(PYTHON) ../../../../tools/acg_penalty_analysis.py --dev-only
	$(PYTHON) ../../../../tools/acg_split_analysis.py
	$(PYTHON) ../../../../tools/acg_time_analysis.py
	$(PYTHON) ../../../../tools/acg_weight_analysis.py
	$(PYTHON) ../../../../tools/acg_progress_analysis.py
	$(PYTHON) ../../../../tools/acg_progress_figure.py
	$(PYTHON) ../../../../tools/acg_score_explorer.py --snapshot
	$(PYTHON) ../../../../tools/acg_penalty_tables.py --dev-only
	$(PYTHON) ../../../../tools/acg_results_report.py --snapshot

artifacts:
	$(PYTHON) ../../../../tools/acg_extension_package.py --snapshot

clean:
	latexmk -C -outdir="$(OUT)" paper.tex
