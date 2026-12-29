# Build from this directory. The verification target needs the full repository.
export SOURCE_DATE_EPOCH := 1797465600
export TZ := UTC
PYTHON ?= python3
OUT ?= build

.PHONY: all check artifacts clean
all:
	latexmk -pdf -interaction=nonstopmode -halt-on-error -outdir="$(OUT)" paper.tex

check:
	$(PYTHON) ../../../tools/acg_verify.py --strict --complete

artifacts:
	$(PYTHON) ../../../tools/acg_package.py

clean:
	latexmk -C -outdir="$(OUT)" paper.tex
