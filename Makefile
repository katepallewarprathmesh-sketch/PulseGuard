PY ?= python3
.PHONY: all lint test regress formal bench systematic extensions priorities freeze report clean
all: lint test formal bench systematic extensions priorities report
lint:
	for f in rtl/*.sv; do verilator --lint-only -Wall -y rtl $$f || exit 1; done
test:
	$(PY) -m pytest -q -n auto
regress:
	$(PY) -m benchmarks.regress
formal:
	$(PY) -m formal.run_formal
bench:
	$(PY) -m benchmarks.run
systematic:
	$(PY) -m benchmarks.run_systematic
extensions:
	$(PY) -m benchmarks.run_extensions
priorities:
	$(PY) -m benchmarks.run_priorities
freeze:
	$(PY) -m generator.freeze
report:
	$(PY) reports/make_report.py
	$(PY) reports/make_extensions.py
	$(PY) reports/make_priorities.py
clean:
	rm -rf build
