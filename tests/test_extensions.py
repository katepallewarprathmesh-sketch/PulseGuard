"""Jitter, scaled designs and the independent cycle-exact scoreboard, on the golden RTL."""
import pytest

from benchmarks.baseline import suite as baseline
from benchmarks.sim import Sim
from generator.scenario_generator import DESIGNS, EXTENDED, phased_test
from models.pulse_reference import simulate
from verification.scoreboards import cycle_exact


def stimuli(design, n):
    tests = baseline.build(design, seed=99, n=n)
    return tests + [{"name": "phased", "seed": i, "stim": phased_test(design, i)} for i in range(n)]


@pytest.mark.parametrize("design", DESIGNS + EXTENDED)
def test_golden_rtl_passes_all_applicable_checkers(design):
    checkers = ["functional", "pulse"]
    if design != "pulse_pipeline_jitter":       # fixed-latency scoreboard cannot model jitter
        checkers.append("cycle_exact")
    tests = stimuli(design, 100)
    res = Sim(design).run({"all": tests}, checkers)["suites"]["all"]
    assert res["executed"] == len(tests)
    assert res["first_failure"] == {c: None for c in checkers}


def test_cycle_exact_false_alarms_under_jitter():
    res = Sim("pulse_pipeline_jitter").run({"all": stimuli("pulse_pipeline_jitter", 20)}, ["cycle_exact"])
    assert res["suites"]["all"]["first_failure"]["cycle_exact"] is not None


@pytest.mark.parametrize("design", DESIGNS + EXTENDED[1:])
def test_two_independent_models_agree(design):
    """Differential test of the reference model against the separately written scoreboard."""
    for seed in range(200):
        stim = phased_test(design, seed)
        trace = [{"pulses": [], "state": s} for s in simulate(design, stim).state]
        for e in simulate(design, stim).sched.events:
            trace[e.t]["pulses"].append([e.dest, *e.value])
        assert cycle_exact.check(design, stim, trace) is None, seed
