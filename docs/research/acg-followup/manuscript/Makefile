# Stock LNCS class and style. Build in an isolated output directory.
export SOURCE_DATE_EPOCH := 1798502400
export TZ := UTC
OUT ?= build

.PHONY: all appendix both clean
all:
	latexmk -pdf -halt-on-error -interaction=nonstopmode -outdir="$(OUT)" paper.tex

appendix:
	latexmk -pdf -halt-on-error -interaction=nonstopmode -outdir="$(OUT)" appendix.tex

both: all appendix

clean:
	latexmk -C -outdir="$(OUT)" appendix.tex
	latexmk -C -outdir="$(OUT)" paper.tex
