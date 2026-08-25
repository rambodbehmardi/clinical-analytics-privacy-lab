PYTHON ?= python3

.PHONY: bootstrap test demo content-guard compile optional-up optional-down

bootstrap:
	$(PYTHON) -m pip install -e '.[dev]'

test:
	$(PYTHON) -m pytest

demo:
	$(PYTHON) -m clinical_privacy_lab.cli run \
		--db build/clinical_privacy_lab.sqlite \
		--output build/public_procedure_counts.csv \
		--audit build/privacy_audit_summary.json \
		--patients 240 --seed 2026 --k 5

content-guard:
	$(PYTHON) scripts/content_guard.py .

compile:
	$(PYTHON) -m compileall -q src tests optional_stack scripts

optional-up:
	docker compose up --build

optional-down:
	docker compose down --volumes
