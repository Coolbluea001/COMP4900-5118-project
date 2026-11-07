PY=python3
.PHONY: euro2024 all360 all sanity test clean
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
