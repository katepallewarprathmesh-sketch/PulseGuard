# Implementation status (against the 30-day roadmap)

| Phase | Deliverable | Status |
|---|---|---|
| 1 Baseline | pulse events, RTL, Verilator+cocotb, baseline regression | done |
| 2 Pulse-aware | reference model, temporal monitor, ordering/boundary checks | done |
| 3 Formal | BMC + k-induction + cover on all three DUTs | done |
| 4 Coverage-guided | SQLite coverage, prioritizer, convergence study | done |
| 5 Mutation/debug | 35 hand-written + 85 mechanical mutants, equivalence screen, trace minimizer | done |
| 6 Benchmarking | measured report, limitations | done |
| 1 (remainder) | GitHub repository, CI | done (first run passed on b4c01fb) |

## Targets
5 of 6 met (runtime only with the saved suite). Mutation detection +20 pp: **not met** (+3.1 / +6.0 pp).

## Improvements (second round)
| Item | Status |
|---|---|
| Non-zero timing jitter | done: `rtl/pulse_pipeline_jitter.sv`, arrival window 6 to 8 ticks, proved |
| 64-entry FIFO, 16-way arbiter | done, proved and benchmarked |
| Independent cycle-exact baseline | done: `verification/scoreboards/cycle_exact.py` |
| Expanded mutation operators | done: `generate_extra` in `mutation/systematic.py` |
| Coverage convergence graphs | done: `reports/coverage_convergence_all.png` |
| CI benchmark artifacts | done: `benchmark` job with reproduction check and manifest |

## Next experiments
1. Jitter on FIFO and arbiter outputs.
2. A window-aware conventional scoreboard as baseline D.
3. Independent authorship of mutants and checkers.
