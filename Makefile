PY := .venv/bin/python
.PHONY: setup render-deps build test baselines oracle
setup:       ; python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
render-deps: ; scripts/install_deps.sh
build:       ; $(PY) -m benchmark.cli build
test:        ; $(PY) -m pytest
oracle:      ; $(PY) -m benchmark.cli run --model oracle --out /tmp/pdb_oracle
baselines:   ; $(PY) -m benchmark.cli run --model constant && $(PY) -m benchmark.cli run --model onset
