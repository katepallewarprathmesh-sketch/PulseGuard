PY ?= python3
.PHONY: all lint test formal bench report clean
all: lint test formal bench report
lint:
	for f in rtl/*.sv; do verilator --lint-only -Wall $$f || exit 1; done
test:
	$(PY) -m pytest -q
formal:
	$(PY) -m formal.run_formal
bench:
	$(PY) -m benchmarks.run
report:
	$(PY) reports/make_report.py
clean:
	rm -rf build
