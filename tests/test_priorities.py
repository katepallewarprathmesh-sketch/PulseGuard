"""New jitter designs, window-aware baseline, optimizer guarantees and interface faults."""
import pytest

from benchmarks.sim import Sim, sources_of
from covtools.coverage_engine import curve
from generator.optimizer import full_budget_suite, optimized_suite
from generator.scenario_generator import (ADDED, ALL_DESIGNS, JITTERED, directed_tests, family,
                                          phased_test)
from models.pulse_reference import simulate
from mutation.faults import fault_mutants
from verification.scoreboards import cycle_exact


@pytest.mark.parametrize("design", ADDED)
def test_new_jitter_designs_pass_every_checker(design):
    tests = [{"name": "phased", "seed": i, "stim": phased_test(design, i)} for i in range(200)]
    checkers = ["functional", "window", "pulse"]
    res = Sim(design).run({"all": tests}, checkers)["suites"]["all"]
    assert res["executed"] == len(tests)
    assert res["first_failure"] == {c: None for c in checkers}


def ideal_trace(design, stim):
    model = simulate(design, stim)
    trace = [{"pulses": [], "state": s} for s in model.state]
    for e in model.sched.events:
        trace[e.t]["pulses"].append([e.dest, *e.value])
    return trace


@pytest.mark.parametrize("design", JITTERED)
def test_window_baseline_agrees_with_reference_model(design):
    for seed in range(100):
        stim = phased_test(design, seed)
        assert cycle_exact.check_window(design, stim, ideal_trace(design, stim)) is None, seed


@pytest.mark.parametrize("design", JITTERED)
def test_window_baseline_rejects_lost_and_late_pulses(design):
    stim = phased_test(design, 3)
    port = "gnt" if "arbiter" in design else "out"
    for shift in (None, 4):                                  # lose it, or deliver it too late
        trace = ideal_trace(design, stim)
        t = next(t for t, tick in enumerate(trace) if any(p[0] == port for p in tick["pulses"]))
        pulse = next(p for p in trace[t]["pulses"] if p[0] == port)
        trace[t]["pulses"].remove(pulse)
        if shift:
            trace[t + shift]["pulses"].append(pulse)
        assert cycle_exact.check_window(design, stim, trace) is not None


@pytest.mark.parametrize("design", ALL_DESIGNS)
def test_optimizer_is_deterministic_and_every_test_adds_coverage(design):
    a, b = optimized_suite(design, 7), optimized_suite(design, 7)
    assert [t["stim"] for t in a] == [t["stim"] for t in b]
    points = curve(design, a)[0]
    assert all(x < y for x, y in zip([0] + points, points))


@pytest.mark.parametrize("design", ADDED)
def test_an_injected_interface_fault_is_detected(design, tmp_path):
    m = next(m for m in fault_mutants(design) if m["op"].startswith("lost_first"))
    dut, top = tmp_path / "dut.sv", tmp_path / "top.sv"
    dut.write_text(m["dut"])
    top.write_text(m["src"])
    res = Sim(design, [*sources_of(design)[:-1], dut, top], "fault").run(
        {"g": optimized_suite(design, 1)}, ["pulse"])
    assert res["suites"]["g"]["first_failure"]["pulse"] is not None


@pytest.mark.parametrize("design", ALL_DESIGNS)
def test_directed_tests_drive_the_designs_own_inputs(design):
    """A directed test written for another family is a silent no-op."""
    own = {"pipeline": {"in"}, "fifo": {"push", "pop"}, "arbiter": {"req"}}[family(design)]
    for test in directed_tests(design):
        used = set().union(*test) - {"jit"}
        assert used and used <= own


@pytest.mark.parametrize("design", ALL_DESIGNS)
def test_full_budget_mode_extends_the_short_suite_within_budget(design):
    short = optimized_suite(design, 5)
    budget = 200 * len(phased_test(design, 0))
    full = full_budget_suite(design, 5, budget, short)
    ticks = sum(len(t["stim"]) for t in full)
    assert full[:len(short)] == short
    assert budget - len(phased_test(design, 0)) < ticks <= budget
