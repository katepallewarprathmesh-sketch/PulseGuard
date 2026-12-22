"""Second mutation experiment on mechanically generated mutants -> reports/systematic.json."""
import argparse
import functools
import json
import time

from benchmarks.parallel import default_jobs, parse_shard, pmap, read_shards, shard, write_shard
from benchmarks.run import BUILD, REPORTS, build_suites, evaluate
from generator.scenario_generator import DESIGNS
from mutation.systematic import generate

SEEDS = [1, 2, 3, 4, 5]


@functools.lru_cache(maxsize=1)
def _suites(design):
    return build_suites(design, SEEDS)


def _job(item):
    design, m = item
    rtl = BUILD / "systematic" / m["id"] / f"{design}.sv"
    rtl.parent.mkdir(parents=True, exist_ok=True)
    rtl.write_text(m["src"])
    row = {"id": m["id"], "op": m["op"], "line": m["line"], "design": design}
    try:
        row.update(evaluate(design, rtl, m["id"], _suites(design), SEEDS))
        row.pop("minimized")
    except Exception as e:                      # reported, never silently dropped
        row.update({"equivalence": "tool_error", "error": str(e)[-600:]})
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shard", type=parse_shard)
    ap.add_argument("--merge", action="store_true")
    ap.add_argument("--jobs", type=int, default=default_jobs())
    a = ap.parse_args()
    t0 = time.time()
    plan = [(d, m) for d in DESIGNS for m in generate(d)]
    if a.merge:
        rows = read_shards(REPORTS / "shards", "systematic", [m["id"] for _, m in plan])
    else:
        rows = []
        for row in pmap(_job, shard(plan, a.shard) if a.shard else plan, a.jobs):
            rows.append(row)
            print(row["id"], row["op"], row["equivalence"], flush=True)
        if a.shard:
            write_shard(REPORTS / "shards", "systematic", a.shard, rows)
            return
    (REPORTS / "systematic.json").write_text(
        json.dumps({"seeds": SEEDS, "mutants": rows, "seconds": time.time() - t0}, indent=1))
    print("done", round(time.time() - t0))


if __name__ == "__main__":
    main()
