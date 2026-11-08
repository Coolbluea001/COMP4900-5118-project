PY=python3
.PHONY: help euro2024 all360 all sanity cluster teams dossier test clean paper
help:     ; @echo "targets: euro2024 all360 all sanity cluster teams dossier test paper clean   (TAG=55_282|all360|all)"
euro2024: ; $(PY) scripts/build.py 55 282
all360:   ; $(PY) scripts/build.py --all-360
all:      ; $(PY) scripts/build.py --all
sanity:   ; $(PY) scripts/sanity.py corners_55_282
cluster:  ; $(PY) scripts/cluster_setups.py corners_$(TAG)
teams:    ; $(PY) scripts/team_signatures.py corners_$(TAG) 3
dossier:  ; $(PY) scripts/dossier.py corners_$(TAG) --top 3
TAG?=55_282
test:     ; $(PY) -m pytest -q tests
clean:    ; rm -rf data/interim/* data/processed/* reports/*
paper:    ; cd paper && pandoc draft.md -f markdown+pipe_tables+implicit_figures -t html5 -s --css style.css --metadata pagetitle="P6-a paper draft" -o draft.html && wkhtmltopdf --quiet --enable-local-file-access --page-size Letter --margin-top 15mm --margin-bottom 15mm --margin-left 15mm --margin-right 15mm draft.html draft.pdf
