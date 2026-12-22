"""Build a DUT with Verilator (once per unique source set) and run testbench jobs.

* incremental/cached: the build directory is keyed on a hash of all inputs; unchanged = reused.
* parallel safe: builds are locked, every run gets its own directory.
* sharding: run_sharded() splits one suite across several simulator processes.
"""
import json
import os
import shutil
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cocotb
from cocotb_tools.runner import get_runner

from benchmarks.cache import CACHE, ENABLED, digest, locked, tool_version

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"

# Incremental compilation: every build shares the same Verilator/cocotb runtime sources, so with
# ccache only the few files generated from the RTL are really compiled.
if shutil.which("ccache"):
    os.environ.setdefault("OBJCACHE", "ccache")
    os.environ.setdefault("CCACHE_BASEDIR", str(ROOT))      # paths differ per build directory
    os.environ.setdefault("CCACHE_NOHASHDIR", "true")
    if not ENABLED:
        os.environ.setdefault("CCACHE_RECACHE", "true")     # NO_CACHE also means recompile


DEPENDS = {"pulse_pipeline_jitter": ("pulse_pipeline",),
           "pulse_fifo_jitter": ("pulse_fifo", "pulse_jitter"),
           "pulse_arbiter_jitter": ("pulse_arbiter", "pulse_jitter")}


def sources_of(design, source=None):
    """RTL files of a design. `source` replaces the top file, or is a full list."""
    if isinstance(source, (list, tuple)):
        return list(source)
    deps = [ROOT / "rtl" / f"{n}.sv" for n in DEPENDS.get(design, ())]
    return [*deps, source or ROOT / "rtl" / f"{design}.sv"]


class Sim:
    def __init__(self, design, source=None, tag="golden", sva=False):
        """sva=True also compiles verification/assertions (a violation aborts the run)."""
        self.design, self.tag = design, tag
        sources = sources_of(design, source)
        if sva:
            sources.append(ROOT / "verification" / "assertions" / f"{design}_sva.sv")
        args = ["-Wno-fatal", *(["--assert"] if sva else [])]
        key = digest(design, args, tool_version("verilator", "--version"), cocotb.__file__,
                     cocotb.__version__, *[Path(s).read_bytes() for s in sources])
        self.dir = CACHE / "sim" / f"{design}-{key[:20]}"
        done = self.dir / ".complete"
        with locked(self.dir):
            self.reused = ENABLED and done.exists()
            if not self.reused:
                shutil.rmtree(self.dir, ignore_errors=True)
                get_runner("verilator").build(sources=sources, hdl_toplevel=design, build_dir=self.dir,
                                              build_args=args, always=True, log_file=self.dir / "build.log")
                done.touch()
        self.last_log = None

    def run(self, suites, checkers, minimize=None):
        run_dir = BUILD / "run" / f"{self.design}-{self.tag}-{uuid.uuid4().hex[:10]}"
        run_dir.mkdir(parents=True)
        job, out = run_dir / "job.json", run_dir / "out.json"
        self.last_log = run_dir / "test.log"
        job.write_text(json.dumps({"design": self.design, "suites": suites,
                                   "checkers": checkers, "minimize": minimize}))
        t0 = time.perf_counter()
        try:
            get_runner("verilator").test(
                hdl_toplevel=self.design, hdl_toplevel_lang="verilog",
                test_module="verification.cocotb.tb", build_dir=self.dir, test_dir=run_dir,
                results_xml=str(run_dir / "results.xml"),
                extra_env={"PG_JOB": str(job), "PG_OUT": str(out),
                           "PYTHONPATH": os.pathsep.join([str(ROOT), *sys.path])},
                log_file=self.last_log)
        except SystemExit as e:                  # must not kill a worker process
            raise RuntimeError(f"simulation failed, see {self.last_log}") from e
        wall = time.perf_counter() - t0
        if os.environ.get("PG_LOGS"):                # keep the simulator log (last run per tag)
            Path(os.environ["PG_LOGS"]).mkdir(parents=True, exist_ok=True)
            shutil.copy(self.last_log, Path(os.environ["PG_LOGS"]) / f"{self.design}-{self.tag}.log")
        if not out.exists():
            raise RuntimeError(self.last_log.read_text()[-3000:])
        res = json.loads(out.read_text())
        res["wall"] = wall
        shutil.rmtree(run_dir, ignore_errors=True)
        return res

    def run_sharded(self, tests, checkers, shards):
        """Same first-failure answer as a serial run, using `shards` simulator processes."""
        shards = max(1, min(shards, len(tests)))
        t0 = time.perf_counter()
        with ThreadPoolExecutor(shards) as pool:
            parts = list(pool.map(lambda i: self.run({"s": tests[i::shards]}, checkers)["suites"]["s"],
                                  range(shards)))
        first = {c: None for c in checkers}
        for i, part in enumerate(parts):
            for c, f in part["first_failure"].items():
                if f:
                    test = (f["test"] - 1) * shards + i + 1          # local -> global index
                    if first[c] is None or test < first[c]["test"]:
                        first[c] = {**f, "test": test}
        return {"first_failure": first, "executed": sum(p["executed"] for p in parts),
                "wall": time.perf_counter() - t0}
