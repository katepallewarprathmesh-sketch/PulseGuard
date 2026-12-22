# Implementation status (against the 30-day roadmap)

| Phase | Deliverable | Status |
|---|---|---|
| 1 Baseline | pulse events, RTL, Verilator+cocotb, baseline regression | done |
| 2 Pulse-aware | reference model, temporal monitor, ordering/boundary checks | done |
| 3 Formal | BMC + k-induction + cover on all three DUTs | done |
| 4 Coverage-guided | SQLite coverage, prioritizer, convergence study | done |
| 5 Mutation/debug | 35 mutants, equivalence screen, trace minimizer | done |
| 6 Benchmarking | measured report, limitations | done |
| Repository | GitHub remote, first CI run | **open** (needs your GitHub account) |

## Next experiments
1. Pre-register a harder mutant set (rare-trigger, multi-condition) before running it.
2. Scale the designs (deeper pipeline, 64-entry FIFO, 16-way arbiter) to find the break-even for guided generation.
3. Add a cycle-exact conventional scoreboard as baseline C.
4. Model arrival jitter so windows have non-zero width.
