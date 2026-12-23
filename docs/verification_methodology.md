# Verification methodology

## Checkers
| Check | Baseline scoreboard | Pulse monitor |
|---|---|---|
| Per-channel value sequence | yes | yes |
| Grant one-hot, FIFO count bound | yes | yes |
| Level signals | final value | every tick |
| Arrival window | no | yes |
| Classification | mismatch / assert | MISSING, DUPLICATE, ORDER, TIMING_WINDOW, PROPAGATION, SPURIOUS, ILLEGAL_SIMULTANEOUS, STATE |

The arrival window has zero tolerance: the behavioural contracts are exact to the tick. A design with
legal jitter would set `tol` in `EventScheduler.schedule`.

## Coverage
Bins come only from the stimulus and the reference model (gap/gap-pair, min-separation boundary,
collisions, recovery, FIFO occupancy × operation, limit sequences, request masks × last winner,
arbitration state, duplicates). Every approach is measured with the same bins. **The bins were defined
by this project**, so coverage results are only as meaningful as that choice.

The guided generator scores 12 candidate scenarios on the model and keeps the best; it stops after 4
rounds with no gain. It never looks at mutants or DUT results.

## Formal properties and assumptions
Assumption for all proofs: `rst` high in the first tick only; parameters fixed at defaults; inputs otherwise unconstrained.

| DUT | Behavioural (`a_*`) | Invariants for induction (`i_*`) |
|---|---|---|
| pipeline | exact latency, payload integrity, minimum separation, rejection iff in dead time | shadow shift register equals state, cooldown value |
| fifo | count bound, order/consume-once via a tracked token, overflow/underflow/out conditions, count update | pointer difference, token position and content |
| arbiter | one-hot grant, bounded response (wait ≤7), spacing, grant only if pending, request latching, work conserving, drop condition | cooldown, rank function `wait + 2·distance + cool ≤ 7` |

Proof limits: safety only (no unbounded liveness); "eventually responds" is proved as a bounded response.
Results are about this RTL abstraction, not any physical circuit.

## Mutation
Single exact text substitutions, hand-written to cover the six defect classes. Equivalence screen:
(1) miter BMC, depth 30: a counterexample means non-equivalent; (2) miter k-induction; (3) if that is
inconclusive, Yosys `equiv_induct` register matching. Only proven results are used to include/exclude.

## Trace minimization
ddmin over input pulses, then idle-tick removal, replaying on the mutant each step. The same failure
class must be preserved, the 16-tick drain is never removed, and every reduced trace is replayed on
the golden RTL (must pass).

## Window-aware baseline, optimizer and interface faults

* **Window-aware scoreboard** (`cycle_exact.check_window`): n-th observed pulse per port must equal the n-th
  expected one and arrive inside its window; counts must agree; levels are compared every tick.
* **Jitter** (`rtl/pulse_jitter.sv`): FIFO data and arbiter grants leave 1-3 ticks after the core, order
  preserved. The testbench drives the delay; checkers never see it. Proven with the `*_jitter_props.svh` files.
* **Optimizer** (`generator/optimizer.py`): ranks candidates by new bins per tick, trims each test after its
  last new bin, keeps useful candidates for later rounds. Scored on the reference model only.
* **Full-budget mode** (`optimizer.full_budget_suite`): the optimized suite, then phased tests from unused
  seeds until the baseline's tick count is reached. For rare and data-dependent defects.
* **Interface faults** (`mutation/faults.py`): a wrapper corrupts one output (lost, duplicated, late,
  misrouted, stale or swapped data, lagging or saturating level).
