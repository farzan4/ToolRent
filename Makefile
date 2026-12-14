.PHONY: paper clean

paper:
	latexmk -pdf -interaction=nonstopmode -outdir=paper/build paper/paper.tex

clean:
	latexmk -C -outdir=paper/build paper/paper.tex || rm -rf paper/build
