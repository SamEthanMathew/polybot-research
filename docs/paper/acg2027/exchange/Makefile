# Stock LNCS class and style. Build in an isolated output directory.
export SOURCE_DATE_EPOCH := 1798070400
export TZ := UTC
OUT ?= build

.PHONY: all clean
all:
	latexmk -pdf -halt-on-error -interaction=nonstopmode -outdir="$(OUT)" paper.tex

clean:
	latexmk -C -outdir="$(OUT)" paper.tex
