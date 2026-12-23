# Blood writes its local incremental store in .blood/. Keep it on Linux storage.
.DEFAULT_GOAL := build
.NOTPARALLEL:
.PHONY: deps build dev run test check smoke ci measure diagrams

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
	$(PYTHON) tools/smoke.py

ci: check smoke

measure: build
	./neoblood --measure

# Validation only. Never start an agent or execute a workflow.
diagrams:
	$(BRAKI) check - --safe < docs/architecture.braki
	$(BRAKI) check - --safe < examples/review.braki
