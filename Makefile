PY=python3
.PHONY: help euro2024 all360 all sanity cluster features lateral teams dossier holdout audit audit_score checks proposal test clean paper
help:     ; @echo "targets: euro2024 all360 all sanity cluster features lateral teams dossier holdout audit audit_score checks proposal test paper clean   (TAG=55_282|all360|all)"
euro2024: ; $(PY) scripts/build.py 55 282
all360:   ; $(PY) scripts/build.py --all-360
all:      ; $(PY) scripts/build.py --all
sanity:   ; $(PY) scripts/sanity.py corners_$(TAG)
cluster:  ; $(PY) scripts/cluster_setups.py corners_$(TAG)
features: ; $(PY) scripts/feature_sets.py corners_55_282
lateral:  ; $(PY) scripts/lateral_bins.py corners_all360
teams:    ; $(PY) scripts/team_signatures.py corners_$(TAG) 3
dossier:  ; $(PY) scripts/dossier.py corners_$(TAG) --top 3
TAG?=55_282
holdout:  ; $(PY) scripts/team_holdout.py
audit:    ; $(PY) scripts/audit_sample.py
audit_score: ; $(PY) scripts/audit_score.py
checks:   ; $(PY) scripts/definition_checks.py --workers 2
proposal: ; cd proposal && pdflatex -interaction=nonstopmode p6a-proposal-revised.tex >/dev/null && bibtex p6a-proposal-revised >/dev/null && pdflatex -interaction=nonstopmode p6a-proposal-revised.tex >/dev/null && pdflatex -interaction=nonstopmode p6a-proposal-revised.tex >/dev/null && rm -f *.aux *.bbl *.blg *.log *.out
test:     ; $(PY) -m pytest -q tests
clean:    ; rm -rf data/interim/* && find data/processed reports -type f ! -name README.md -delete
paper:    ; cd paper && pandoc draft.md -f markdown+pipe_tables+implicit_figures -t html5 -s --css style.css --metadata pagetitle="P6-a paper draft" -o draft.html && wkhtmltopdf --quiet --enable-local-file-access --page-size Letter --margin-top 15mm --margin-bottom 15mm --margin-left 15mm --margin-right 15mm draft.html draft.pdf
