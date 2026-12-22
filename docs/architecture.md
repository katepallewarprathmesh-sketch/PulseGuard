# Architecture

```
 stimulus (list of per-tick inputs) <- generator/  (directed, random, phased + greedy prioritizer)
        |                                   ^
        v                                   | coverage bins
 cocotb driver (verification/cocotb/tb.py)  |
        |                              models/pulse_reference.py (expected events + bins)
        v                                   |
 RTL under Verilator ---> event trace ---> checkers
                                            |- scoreboards/functional.py      (baseline A)
                                            '- temporal_monitors/pulse_monitor.py (PulseGuard)
 mutation/  -> mutant RTL -> formal equivalence screen -> same testbench
 debug/     -> capture failing trace -> ddmin + replay on the mutant
 formal/    -> SymbiYosys BMC / k-induction / cover
```

## Time and event abstraction
One clock cycle is one discrete tick; a pulse is a signal high for one sampled tick. This is a
digital abstraction of SFQ pulses. There are no Josephson junctions, analog pulse shapes,
jitter or process variation.

## Interface contracts
| DUT | Contract |
|---|---|
| `pulse_pipeline` | Pulse carries `id[3:0]`, `dst[1:0]`. Accepted if ≥3 ticks after the last accepted pulse; appears 5 ticks later. Otherwise `rej_p` the same tick. |
| `pulse_fifo` | Depth 4. Pop data/flags visible the same tick. Push+pop on full: both succeed. On empty: pop underflows, push succeeds. |
| `pulse_arbiter` | 4 requesters, round robin, grantable from the next tick, grants ≥2 ticks apart, repeated pending request reported on `drop_p`. |

## Deviations from the proposed structure
* `coverage/` is named `covtools/` (the original name clashes with coverage-tool output folders, which are commonly ignored).
* SVA is written as immediate assertions + `$past`, included from `formal/properties/*.svh`, because open-source Yosys does not support concurrent SVA. Concurrent SVA for simulation is in `verification/assertions/` (Verilator, `tests/test_sva.py`); the baseline's basic assertions live in its scoreboard.
* `mutation/operators/` is folded into `mutation_engine.py` (operators are one table).
