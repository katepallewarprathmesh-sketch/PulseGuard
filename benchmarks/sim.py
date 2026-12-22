"""Build a DUT with Verilator and run a testbench job."""
import json
import os
import sys
import time
from pathlib import Path

from cocotb_tools.runner import get_runner

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"


def sources_of(design, source=None):
    """RTL files of a design. `source` replaces the top file, or is a full list."""
    if isinstance(source, (list, tuple)):
        return list(source)
    deps = [ROOT / "rtl" / "pulse_pipeline.sv"] if design == "pulse_pipeline_jitter" else []
    return [*deps, source or ROOT / "rtl" / f"{design}.sv"]


class Sim:
    def __init__(self, design, source=None, tag="golden", sva=False):
        """sva=True also compiles verification/assertions (a violation aborts the run)."""
        extra = [ROOT / "verification" / "assertions" / f"{design}_sva.sv"] if sva else []
        self.design = design
        self.dir = BUILD / "sim" / f"{design}-{tag}"
        self.runner = get_runner("verilator")
        self.runner.build(sources=[*sources_of(design, source), *extra], hdl_toplevel=design,
                          build_dir=self.dir, build_args=["-Wno-fatal", *(["--assert"] if sva else [])], always=True,
                          log_file=BUILD / f"build-{design}-{tag}.log")

    def run(self, suites, checkers, minimize=None):
        job, out = self.dir / "job.json", self.dir / "out.json"
        job.write_text(json.dumps({"design": self.design, "suites": suites,
                                   "checkers": checkers, "minimize": minimize}))
        out.unlink(missing_ok=True)
        t0 = time.perf_counter()
        self.runner.test(hdl_toplevel=self.design, test_module="verification.cocotb.tb",
                         build_dir=self.dir, test_dir=self.dir,
                         extra_env={"PG_JOB": str(job), "PG_OUT": str(out),
                                    "PYTHONPATH": os.pathsep.join([str(ROOT), *sys.path])},
                         log_file=self.dir / "test.log")
        wall = time.perf_counter() - t0
        if not out.exists():
            raise RuntimeError((self.dir / "test.log").read_text()[-3000:])
        res = json.loads(out.read_text())
        res["wall"] = wall
        return res
