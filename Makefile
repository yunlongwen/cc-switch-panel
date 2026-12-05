PYTHON ?= python3
NODE ?= node

.PHONY: build test check doctor source

build:
	$(PYTHON) scripts/build_frontend.py

test:
	PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 $(PYTHON) -m pytest -q tests/
	$(NODE) --test tests/frontend.test.cjs

check: build test
	$(NODE) --check static/app.js
	$(PYTHON) -m py_compile app.py panel_settings.py runtime_info.py model_catalog.py models_json_manager.py skill_marketplace.py codex_diagnostics.py codex_connection_validation.py

doctor:
	$(PYTHON) scripts/doctor.py

source:
	$(PYTHON) scripts/export_source.py
