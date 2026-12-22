"""Concurrent SVA in simulation: silent on the golden RTL, fires on a broken one."""
import pytest

from benchmarks.baseline import suite as baseline
from benchmarks.sim import Sim
from generator.scenario_generator import DESIGNS
from mutation.mutation_engine import apply



@pytest.mark.parametrize("design", DESIGNS)
def test_sva_silent_on_golden(design):
    res = Sim(design, tag="sva", sva=True).run({"a": baseline.build(design, 7)}, ["functional"])
    assert res["suites"]["a"]["executed"] == 205


def test_sva_fires_on_mutant(tmp_path):
    rtl = apply("pulse_pipeline", "P03", tmp_path)          # output one tick early
    sim = Sim("pulse_pipeline", rtl, "sva-mutant", sva=True)
    with pytest.raises(BaseException):
        sim.run({"a": baseline.build("pulse_pipeline", 7)}, [])
    assert "a_latency" in (sim.dir / "test.log").read_text()


def test_timing_runs_execute_every_test():
    tests = baseline.build("pulse_fifo", 1)
    assert Sim("pulse_fifo").run({"a": tests}, [])["suites"]["a"]["executed"] == len(tests)
