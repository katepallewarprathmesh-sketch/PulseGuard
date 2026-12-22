# Benchmarking method and limitations

Reproduce with `make bench report`. Numbers: `reports/REPORT.md` (raw: `reports/results.json`).

## Fairness controls
Same RTL, driver, sampling, simulator settings and functional contract. A 2×2 ablation
(stimulus × checker) attributes any gain. A control cuts the baseline to the guided suite's test count.

## Threats to validity
* **Small designs.** Three blocks of well under 200 lines each. A test simulates in microseconds, so
  generator overhead dominates closure time. Do not extrapolate either way to large designs.
* **Easy mutants.** The baseline already detects 31/32, leaving at most 3.1 points of headroom; the
  +20-point target cannot be reached with this mutant set. Harder, rarer-trigger mutants would be a new
  experiment and should be fixed before looking at results.
* **Hand-written mutants by the same author as the checkers.** Selection bias is possible.
* **The checker gain is a timing-check gain.** Any conventional cycle-exact scoreboard would also catch
  the latency mutant (P03). The baseline here is deliberately order-only, as the specification describes.
* **Ordering defects:** only three mutants, and the baseline catches them too.
* **Wall time** includes a fixed simulator start-up of a fraction of a second, on a shared 2-core VM;
  expect run-to-run noise of several percent. Verilator build time is excluded (identical for both).
* **Coverage bins are self-defined.**
* **No physical accuracy:** nothing here establishes Josephson-junction behaviour, process correctness,
  cryogenic performance, timing closure or tape-out readiness.
