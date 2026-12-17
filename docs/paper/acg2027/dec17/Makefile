# Use the official LNCS template (llncs.cls and splncs04.bst).
export SOURCE_DATE_EPOCH := 1797465600
export TZ := UTC
.PHONY: all clean
all:
	latexmk -pdf -interaction=nonstopmode -halt-on-error -outdir=build paper.tex

clean:
	latexmk -C -outdir=build paper.tex
