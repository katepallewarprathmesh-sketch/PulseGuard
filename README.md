# PulseGuard

Pulse-aware verification of behavioural abstractions of superconducting (SFQ) digital blocks:
temporal event checking, formal proofs, coverage-guided tests, mutation assessment and failure-trace
minimization, compared against a conventional baseline.

> Educational behavioural abstraction. Not a Josephson-junction simulator or an EDA signoff tool.

## Measured results (summary)
| Target | Result |
|---|---|
| Regression wall time ≤70% | **63% met** with the saved suite; 72% (not met) if regenerated every run |
| Mutation detection +20 pp | **not met**: +3.1 pp (hand-written mutants), +6.0 pp (mechanical mutants) |
| Test executions for equal coverage ≤70% | **32%: met** |
| Coverage closure time ≤75% | **60% met** in total; not met on every design (see report) |
| Automated failure reproduction | **met**: 32/32 reduced traces replay |
| Ordering defects detected 100% | **met** (baseline also 100%, n=3) |

+20 pp is out of reach here: the baseline already detects 94–97%. The gain comes from the pulse-aware
checker, not from guided stimulus. Full tables: [reports/REPORT.md](reports/REPORT.md).
Timing figures vary between runs.

## Run
Needs the [OSS CAD Suite](https://github.com/YosysHQ/oss-cad-suite-build/releases) on PATH and Python ≥3.11.
```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
export PATH="$PATH:/path/to/oss-cad-suite/bin"   # append, so the venv python stays first
make all            # lint, tests, formal, both mutation experiments, benchmark (~30 min on 2 cores), report
```

## Layout
`rtl/` DUTs · `models/` reference · `verification/` testbench and checkers · `formal/` properties ·
`generator/`, `covtools/` · `mutation/` · `debug/` · `benchmarks/` · `reports/` · `docs/`
