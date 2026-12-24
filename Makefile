# Blood writes its local incremental store in .blood/. Keep it on Linux storage.
.DEFAULT_GOAL := build
.NOTPARALLEL:
.PHONY: deps build dev run test check smoke ci measure diagrams delivery-plan delivery-test

BLOOD ?= blood
BRAKI ?= braki
PYTHON ?= python3

deps:
	$(BLOOD) pkg fetch

build: deps
	$(BLOOD) build --release -o neoblood

dev: deps
	$(BLOOD) build --dev -o neoblood

run: dev
	./neoblood

test: deps
	$(BLOOD) test

check: test
	$(BLOOD) check
	$(BLOOD) lint

smoke: build
	$(PYTHON) tools/files.py
	$(PYTHON) tools/workspace.py
	$(PYTHON) tools/adapter_contract.py
	$(PYTHON) tools/integrations.py
	$(PYTHON) tools/smoke.py
	$(PYTHON) tools/welcome.py

ci: check smoke

measure: build
	./neoblood --measure

# Validation only. Never start an agent or execute a workflow.
diagrams:
	$(BRAKI) check - --safe < docs/architecture.braki
	$(BRAKI) check - --safe < examples/review.braki
	$(BRAKI) check - --safe < workflows/deliver.braki

delivery-plan:
	$(BRAKI) run workflows/deliver.braki --plan --agent gpt

delivery-test:
	$(PYTHON) tools/test_delivery.py
