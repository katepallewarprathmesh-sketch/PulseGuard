# Implementation status (against the 30-day roadmap)

| Phase | Deliverable | Status |
|---|---|---|
| 1 Baseline | pulse events, RTL, Verilator+cocotb, baseline regression | done |
| 2 Pulse-aware | reference model, temporal monitor, ordering/boundary checks | done |
| 3 Formal | BMC + k-induction + cover on all three DUTs | done |
| 4 Coverage-guided | SQLite coverage, prioritizer, convergence study | done |
| 5 Mutation/debug | 35 hand-written + 85 mechanical mutants, equivalence screen, trace minimizer | done |
| 6 Benchmarking | measured report, limitations | done |
| 1 (remainder) | GitHub repository, first CI run | **open**: needs your GitHub account |

## Targets
5 of 6 met (runtime only with the saved suite). Mutation detection +20 pp: **not met** (+3.1 / +6.0 pp).

## Next experiments
1. Larger designs (deeper pipeline, 64-entry FIFO, 16-way arbiter), with mutant rules fixed in advance.
2. Add a cycle-exact conventional scoreboard as baseline C.
3. Model arrival jitter so windows have non-zero width.
