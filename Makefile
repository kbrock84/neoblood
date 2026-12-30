# Blood writes its local incremental store in .blood/. Keep it on local storage.
.DEFAULT_GOAL := full
.NOTPARALLEL:
.PHONY: deps build with-braki full full-test dev run test check smoke ci measure diagrams delivery-plan delivery-test demo install-user demo-clients demo-languages workflow-test agent-test

ifeq ($(origin BLOOD),undefined)
BLOOD := ./.blood/bin/blood
unexport BLOOD_TOOLCHAIN
.PHONY: toolchain
toolchain:
	bash tools/toolchain.sh
deps: toolchain
endif
BRAKI ?= $(if $(wildcard .blood/bin/braki),./.blood/bin/braki,braki)
PYTHON ?= python3

deps:
	$(BLOOD) pkg fetch

.PHONY: editor-tools
editor-tools:
	bash tools/blood-bin.sh bgrep
	bash tools/blood-bin.sh bdiff

build: deps editor-tools
	$(BLOOD) build --release -o neoblood

with-braki: build
	bash tools/build-tool.sh braki

full: with-braki
	bash tools/build-tool.sh drip
	@test -x .blood/bin/braki && test -x .blood/bin/drip || { echo "Incomplete build in $$PWD/.blood/bin" >&2; exit 1; }
	@echo "Ready  ./neoblood  ./.blood/bin/braki  ./.blood/bin/drip"

full-test: full workflow-test agent-test
	printf '%s\n' 'opencode("Review", "Preview only")' | .blood/bin/braki check - --safe
	$(PYTHON) tools/quick_runner.py --live
	$(PYTHON) tools/test_bundled.py

dev: deps editor-tools
	$(BLOOD) build --dev -o neoblood

demo: full
	bash tools/neoblood --demo

install-user: build
	mkdir -p "$(HOME)/.local/bin"
	@link="$(HOME)/.local/bin/neoblood"; target="$(CURDIR)/tools/neoblood"; \
	if test "$$(readlink "$$link")" != "$$target"; then \
		test ! -e "$$link" && test ! -L "$$link" && ln -s "$$target" "$$link"; \
	fi

demo-clients:
	bash tools/demo.sh install

demo-languages: build
	bash tools/languages.sh
	$(PYTHON) tools/test_languages.py

agent-test: build
	$(PYTHON) tools/test_parallel.py
	$(PYTHON) tools/test_builder.py
	$(PYTHON) tools/test_chat_workflow.py
	$(PYTHON) tools/test_workflow_inputs.py

workflow-test: build
	PATH="$$PWD/.blood/bin:$$PATH" $(PYTHON) tools/test_workflow.py

run: dev
	./neoblood

test: deps
	$(BLOOD) test

check: test
	$(BLOOD) check
	$(BLOOD) lint

smoke: build
	$(PYTHON) tools/adapter_contract.py
	$(PYTHON) tools/test_permissions.py
	$(PYTHON) tools/test_chat_controls.py
	$(PYTHON) tools/builder_contract.py
	$(PYTHON) tools/files.py
	$(PYTHON) tools/workspace.py
	$(PYTHON) tools/test_media.py
	$(PYTHON) tools/hunt.py
	$(PYTHON) tools/extensions.py
	$(PYTHON) tools/test_profiles.py
	$(PYTHON) tools/test_capabilities.py
	$(PYTHON) tools/test_surfaces.py
	$(PYTHON) tools/native_library.py
	$(PYTHON) tools/native_lsp.py
	$(PYTHON) tools/native_update.py
	$(PYTHON) tools/test_worktrees.py
	$(PYTHON) tools/test_library.py
	$(PYTHON) tools/braki.py
	$(PYTHON) tools/highlight.py
	$(PYTHON) tools/finder.py
	$(PYTHON) tools/test_registers.py
	$(PYTHON) tools/quick_runner.py
	$(PYTHON) tools/windows.py
	$(PYTHON) tools/test_tabs.py
	$(PYTHON) tools/test_terminal.py
	$(PYTHON) tools/test_cloud.py
	$(PYTHON) tools/vim.py
	$(PYTHON) tools/test_visual_block.py
	$(PYTHON) tools/test_substitute.py
	$(PYTHON) tools/integrations.py
	$(PYTHON) tools/chat_options.py
	$(PYTHON) tools/chat_context.py
	$(PYTHON) tools/test_chat_return.py
	$(PYTHON) tools/test_history.py
	$(PYTHON) tools/test_pulls.py
	$(PYTHON) tools/chat_feed.py
	$(PYTHON) tools/line_review.py
	$(PYTHON) tools/workflow_contract.py
	$(PYTHON) tools/parallel_contract.py
	$(PYTHON) tools/smoke.py
	$(PYTHON) tools/welcome.py

ci: check smoke

measure: build
	./neoblood --measure

# Validation only. Never start an agent or execute a workflow.
diagrams:
	$(BRAKI) check - --safe < docs/architecture.braki
	$(BRAKI) check - --safe < docs/agent-harness.braki
	$(BRAKI) check - --safe < docs/durable-worker.braki
	$(BRAKI) check - --safe < examples/review.braki
	$(BRAKI) check - --safe < examples/repair.braki
	$(BRAKI) check - --safe < workflows/deliver.braki
	$(BRAKI) check - --safe < workflows/quick-check.braki

delivery-plan:
	$(BRAKI) run workflows/deliver.braki --plan --agent gpt

delivery-test:
	PATH="$$PWD/.blood/bin:$$PATH" $(PYTHON) tools/test_delivery.py
