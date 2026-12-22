# PulseGuard

Pulse-aware verification of behavioural abstractions of superconducting (SFQ) digital blocks:
temporal event checking, formal proofs, coverage-guided tests, mutation assessment and failure-trace
minimization, compared against a conventional baseline.

> Educational behavioural abstraction. Not a Josephson-junction simulator or an EDA signoff tool.

## Measured results (summary)
| Target | Result |
|---|---|
| Regression wall time ≤70% | **76–79% across two runs: not met** (about 27% excluding simulator start-up) |
| Mutation detection +20 pp | **+3.1 pp (96.9% → 100%): not met** |
| Test executions for equal coverage ≤70% | **32%: met** |
| Coverage closure time ≤75% | **about 2600–2800%: not met** (generation costs far more than simulating these tiny designs) |
| Automated failure reproduction | **met**: 32/32 reduced traces replay |
| Ordering defects detected 100% | **met** (baseline also 100%, n=3) |

The mutation gain comes entirely from the pulse-aware checker, not from guided stimulus.
Full tables: [reports/REPORT.md](reports/REPORT.md). Timing figures vary a few percent between runs.

## Run
Needs the [OSS CAD Suite](https://github.com/YosysHQ/oss-cad-suite-build/releases) on PATH and Python ≥3.11.
```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
export PATH="$PATH:/path/to/oss-cad-suite/bin"   # append, so the venv python stays first
make all            # lint, tests, formal, benchmark (~8 min on a 2-core VM), report
```

## Layout
`rtl/` DUTs · `models/` reference · `verification/` testbench and checkers · `formal/` properties ·
`generator/`, `covtools/` · `mutation/` · `debug/` · `benchmarks/` · `reports/` · `docs/`
