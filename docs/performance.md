# Performance engineering

| Technique | Where |
|---|---|
| Python multiprocessing | mutation experiments, formal proofs, coverage study (`benchmarks/parallel.py`), `pytest -n auto` |
| Regression sharding | `Sim.run_sharded` (processes on one machine), `regress --shard i/n` and `--part mutants --shard i/n` (CI machines) |
| Parallel CI scheduling | tests, 4 regression shards, 8 formal designs, timing job, 14 mutation shards run side by side; `report` merges them |
| Incremental compilation | ccache: only C++ generated from the changed RTL is recompiled |
| Caching | compiled simulators, proof and equivalence verdicts, keyed on a hash of all inputs; kept between CI runs |

## Measured: all four experiments, 2-core / 2 GB VM
Measured before the side-by-side comparison (`benchmarks/run_priorities.py`) was added; it is not included.

| Step | Before (serial) | Now, empty cache | Now, warm cache |
|---|---|---|---|
| Formal proofs (18) | 370 s | 358 s | 16 s |
| Main benchmark | 509 s | 270 s | 156 s |
| Mechanical mutants | 972 s | 258 s | 60 s |
| Extensions | 3070 s | 672 s | 309 s |
| **Total** | **4921 s (82 min)** | **1558 s (26 min), 3.2×** | **541 s (9 min), 9.1×** |

All 467 deterministic verdicts were identical to the serial results in both runs.
One measurement per cell; expect some run-to-run variation. "Before" times come from the earlier serial runs.

* Most of the empty-cache gain is ccache (one simulator build: about 7.7 s → 1.9 s). With only 2 cores,
  multiprocessing without ccache gave little, because each compile already used both.
* Empty-cache formal time barely changes: one 64-entry FIFO bounded proof takes most of it.

## Rules that keep the numbers honest
* Timing experiments run **serially** (and on their own CI machine).
* Simulation results are never cached; only builds and proofs.
* `NO_CACHE=1` redoes everything; CI does so weekly and on request.
* `JOBS=n` sets the worker count.

Sharding only pays off for long suites: each simulator process has a start-up cost of roughly half a second.
