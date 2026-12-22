"""Golden-RTL regression, sharded and parallel.

  python -m benchmarks.regress                 all designs, shards run in parallel
  python -m benchmarks.regress --shard 2/4     this CI machine's quarter of every suite
"""
import argparse
import sys
import time

from benchmarks.baseline import suite as baseline
from benchmarks.parallel import default_jobs, parse_shard, shard
from benchmarks.sim import Sim
from generator.scenario_generator import DESIGNS, EXTENDED, phased_test


def tests_for(design, n):
    tests = baseline.build(design, seed=99, n=n)
    return tests + [{"name": "phased", "seed": i, "stim": phased_test(design, i)} for i in range(n)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shard", type=parse_shard, default=(1, 1))
    ap.add_argument("--jobs", type=int, default=default_jobs())
    ap.add_argument("--tests", type=int, default=1000, help="random and phased tests per design")
    a = ap.parse_args()
    failed, total, t0 = False, 0, time.time()
    for d in DESIGNS + EXTENDED:
        checkers = ["functional", "pulse"] + ([] if d == "pulse_pipeline_jitter" else ["cycle_exact"])
        tests = shard(tests_for(d, a.tests), a.shard)
        res = Sim(d).run_sharded(tests, checkers, a.jobs)
        bad = {c: f for c, f in res["first_failure"].items() if f}
        failed |= bool(bad) or res["executed"] != len(tests)
        total += res["executed"]
        print(f"{d:24} shard {a.shard[0]}/{a.shard[1]}  {res['executed']:5} tests  "
              f"{res['wall']:6.2f}s  {'FAIL ' + str(bad) if bad else 'PASS'}", flush=True)
    print(f"{total} tests in {time.time() - t0:.1f}s with {a.jobs} processes")
    sys.exit(failed)


if __name__ == "__main__":
    main()
