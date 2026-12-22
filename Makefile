PY ?= python3
.PHONY: all lint test formal bench report clean
all: lint test formal systematic bench report
lint:
	for f in rtl/*.sv; do verilator --lint-only -Wall $$f || exit 1; done
test:
	$(PY) -m pytest -q
formal:
	$(PY) -m formal.run_formal
bench:
	$(PY) -m benchmarks.run
systematic:
	$(PY) -m benchmarks.run_systematic
freeze:
	$(PY) -m generator.freeze
report:
	$(PY) reports/make_report.py
clean:
	rm -rf build
