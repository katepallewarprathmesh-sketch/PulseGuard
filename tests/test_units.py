"""Fast checks of models, checkers, mutation operators and the minimizer (no simulator)."""
import pytest

from debug.trace_minimizer import minimize
from generator.scenario_generator import DESIGNS, phased_test
from models.pulse_reference import simulate
from mutation.mutation_engine import MUTANTS, apply
from verification.scoreboards import functional
from verification.temporal_monitors import pulse_monitor


def ideal_trace(design, stim):
    m = simulate(design, stim)
    trace = [{"pulses": [], "state": dict(s)} for s in m.state]
    for e in m.sched.events:
        trace[e.t]["pulses"].append([e.dest, *e.value])
    return trace


@pytest.mark.parametrize("design", DESIGNS)
def test_checkers_accept_ideal_trace(design):
    for seed in range(50):
        s = phased_test(design, seed)
        assert functional.check(design, s, ideal_trace(design, s)) is None
        assert pulse_monitor.check(design, s, ideal_trace(design, s)) is None


STIM = [{"in": [0, 1]}, {}, {}, {"in": [1, 2]}] + [{} for _ in range(16)]


def _mutate(kind):
    tr = ideal_trace("pulse_pipeline", STIM)
    a, b = tr[5]["pulses"], tr[8]["pulses"]
    if kind == "MISSING":
        a.clear()
    if kind == "DUPLICATE":
        tr[6]["pulses"] = list(a)
    if kind == "TIMING_WINDOW":
        tr[6]["pulses"], tr[5]["pulses"] = list(a), []
    if kind == "PROPAGATION":
        a[0] = ["out", 0, 3]
    if kind == "SPURIOUS":
        tr[2]["pulses"] = [["out", 9, 0]]
    return tr


@pytest.mark.parametrize("kind", ["MISSING", "DUPLICATE", "TIMING_WINDOW", "PROPAGATION", "SPURIOUS"])
def test_monitor_classifies(kind):
    assert pulse_monitor.check("pulse_pipeline", STIM, _mutate(kind))["kind"] == kind


def test_monitor_order_and_simultaneity():
    stim = [{"req": [0, 1]}] + [{} for _ in range(8)]
    tr = ideal_trace("pulse_arbiter", stim)
    tr[1]["pulses"] = [["gnt", 0], ["gnt", 1]]
    assert pulse_monitor.check("pulse_arbiter", stim, tr)["kind"] == "ILLEGAL_SIMULTANEOUS"
    fifo = [{"push": 1}, {"push": 2}, {"pop": 1}, {"pop": 1}, {}]
    tr = ideal_trace("pulse_fifo", fifo)
    tr[2]["pulses"], tr[3]["pulses"] = [["out", 2]], [["out", 1]]
    assert pulse_monitor.check("pulse_fifo", fifo, tr) is not None
    assert functional.check("pulse_fifo", fifo, tr)["kind"] == "SCOREBOARD_MISMATCH"


def test_functional_scoreboard_ignores_timing():
    assert functional.check("pulse_pipeline", STIM, _mutate("TIMING_WINDOW")) is None


@pytest.mark.parametrize("design", DESIGNS)
def test_every_mutation_operator_applies(design, tmp_path):
    for mid, *_ in MUTANTS[design]:
        assert apply(design, mid, tmp_path).exists()


def test_minimizer_is_minimal():
    stim = [{"push": i} for i in range(20)]
    fails = lambda s: sum("push" in x for x in s) >= 3
    out = minimize(stim, fails, drain=0)
    assert len(out) == 3 and fails(out)


def test_minimizer_keeps_drain():
    stim = [{"in": [0, 1]}, {}, {}, {"in": [1, 2]}] + [{} for _ in range(16)]
    out = minimize(stim, lambda s: any("in" in x for x in s))
    assert len(out) == 17 and not any(out[1:])


def test_generation_is_reproducible():
    for d in DESIGNS:
        assert phased_test(d, 7) == phased_test(d, 7)
