# Benchmarking method and limitations

Reproduce with `make bench systematic extensions report`. Extensions: `reports/EXTENSIONS.md`. Numbers: `reports/REPORT.md` (raw: `reports/results.json`).

## Fairness controls
Same RTL, driver, sampling, simulator settings and functional contract. A 2×2 ablation
(stimulus × checker) attributes any gain. A control cuts the baseline to the guided suite's test count.

## Threats to validity
* **Small designs.** Three blocks of well under 200 lines each. Do not extrapolate to large designs.
* **Easy mutants.** The baseline detects 94–97% in both mutant sets, so a +20-point gain is impossible
  with these designs and this baseline. The target is recorded as not met.
* **Hand-written mutants by the same author as the checkers.** Selection bias is possible.
* **The checker gain is a timing-check gain.** Any conventional cycle-exact scoreboard would also catch
  the latency mutant (P03). The baseline here is deliberately order-only, as the specification describes.
* **Ordering defects:** only three mutants, and the baseline catches them too.
* **Changes made after the first results** (disclose when quoting): timing-harness bug fixed; a saved,
  set-cover-pruned regression suite (generation seed 1, not tuned) added for the runtime target; the
  mechanical mutant experiment added. The baseline was not changed. The pruned suite kept the same
  mutation score, but it was pruned by coverage bins, not by mutant results.
* **Closure time** is a total dominated by the pipeline; the FIFO alone does not meet 75%.
* **Wall time** includes a fixed simulator start-up of a fraction of a second, on a shared 2-core VM;
  expect run-to-run noise of several percent. Verilator build time is excluded (identical for both).
* **Coverage bins are self-defined.**
* **No physical accuracy:** nothing here establishes Josephson-junction behaviour, process correctness,
  cryogenic performance, timing closure or tape-out readiness.

## Extensions: what they show and what they do not
* **Cycle-exact baseline C ties PulseGuard on the core circuits** (100% on all three mutant sets) and is
  slightly ahead on the scaled designs (96.1% vs 95.8%). PulseGuard's detection advantage is over an
  order-only scoreboard, not over a cycle-exact one.
* **Jitter** is where windows matter: a fixed-latency scoreboard cannot accept the correct design. A
  scoreboard that is told the delay, or written with windows, could.
* Scaled and jitter-stage mutants are not screened for equivalence. `XJ007` appears equivalent
  (`wait_q` is zero whenever it is loaded, see `i_spacing`) but is counted as a miss.
* Scaled misses include data-dependent stuck bits that a small suite may not excite (`XF64-011`).
* The 64-entry FIFO's bounded model check is shallow (depth 5); its unbounded result comes from k-induction.
* Scaled coverage bins differ from the small designs' bins.

## Side-by-side comparison (`benchmarks/run_priorities.py`)

All eight designs, three methods, one runner. Results: `reports/PRIORITIES.md`.

**Controls**
* Functional and cycle-exact scoreboards run the identical random tests.
* The cycle-exact scoreboard shares no code with PulseGuard's models. Under jitter it matches order and value
  exactly and accepts arrival anywhere in the window.
* The optimizer's two parameters (`MAX_BATCH`, `PATIENCE`) were chosen on seeds 101-120. Reported seeds start at 1.
* Closure time includes test generation. Timing runs are serial.

**What produces the detection lead**
* The test generator, not the pulse monitor. On identical tests, the cycle-exact (or window-aware) scoreboard
  and the pulse monitor give the same verdict for every scored defect and seed.
* The monitor adds diagnosis (it names the violation, which minimization uses), not detection.
* The random baseline uses one fixed input density. A hand-tuned constrained-random environment with varied
  densities would likely close much of the gap; that was not measured.

**Two PulseGuard modes**
* *Short*: the optimized suite. Fast, but with all their random tests the cycle-exact scoreboard detects more
  (97.3% against 96.6%).
* *Full*: the short suite, then generated tests up to the random suite's tick count. 98.3% against 97.3%.
  It costs about the same regression time as the baseline, so it buys detection, not speed.

**Limitations**
* The full mode was designed after the misses of seeds 1-3 were known. It is a generic fill that targets no
  particular defect, and seeds 4-6 (not looked at beforehand) give the same 98.25%. Held out are the *seeds*
  only: the defect set is the same.
* The mutation target of +20 points over the baseline cannot be met: the functional baseline already detects
  94.4%, so at most 5.6 points are available. The baseline was not weakened to create room.
* The 16-way arbiter's median closure ratio moved from 78% to 65% through output-identical speedups of the
  generator, so reported seeds played no part in tuning. Single seeds on small designs can still exceed 100%.
* A few coverage bins the random tests reach are not reached by the optimized suite; the common goal excludes
  them, and they are counted in the report.
* The interface faults and jitter-stage defects are not screened for equivalence. They and the optimizer were
  written by the same author.
* Millisecond-scale timings come from a shared 2-core virtual machine.

**Reproduce:** `make priorities`, then `python reports/make_priorities.py`. CI splits the defects over six
machines and checks every verdict and test count against the committed results.
