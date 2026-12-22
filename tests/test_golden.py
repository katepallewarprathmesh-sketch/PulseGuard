"""RTL vs. reference models: the unmutated design must satisfy BOTH checkers."""
import pytest

from benchmarks.baseline import suite as baseline
from benchmarks.sim import Sim
from generator.scenario_generator import DESIGNS, phased_test


@pytest.mark.parametrize("design", DESIGNS)
def test_golden_rtl_passes(design):
    tests = baseline.build(design, seed=99, n=300)
    tests += [{"name": "phased", "seed": i, "stim": phased_test(design, i, 80)} for i in range(500)]
    res = Sim(design).run({"all": tests}, ["functional", "pulse"])["suites"]["all"]
    assert res["first_failure"] == {"functional": None, "pulse": None}
    assert res["executed"] == len(tests)
