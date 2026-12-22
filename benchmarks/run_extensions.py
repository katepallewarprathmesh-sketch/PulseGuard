"""Extension experiments -> reports/extensions.json
  1. scaling      4 vs 64-entry FIFO, 4 vs 16-way arbiter (runtime, measured first)
  2. coverage     convergence over many seeds, all six designs (model only)
  3. mutation     three checkers, incl. the independent cycle-exact baseline C
"""
import argparse
import functools
import json
import statistics as st
import time

from benchmarks.baseline import suite as baseline
from benchmarks.parallel import default_jobs, parse_shard, pmap, read_shards, shard, write_shard
from benchmarks.run import BUILD, REPORTS, ROOT, environment
from benchmarks.sim import Sim, sources_of
from covtools.coverage_engine import curve, tests_to_reach
from generator.freeze import SEED, prune
from generator.prioritizer import guided_suite
from generator.scenario_generator import DESIGNS, EXTENDED
from mutation import equivalence
from mutation.mutation_engine import MUTANTS, apply
from mutation.systematic import generate, generate_extra

ALL = DESIGNS + EXTENDED
SCALES = [("pulse_fifo", "pulse_fifo64"), ("pulse_arbiter", "pulse_arbiter16")]


def guided(design, seed=SEED):
    return prune(design, guided_suite(design, seed)[0])


def scaling(reps):
    out = {}
    for design in [d for pair in SCALES for d in pair]:
        sim = Sim(design)
        row = {}
        for name, suite, checker in (("baseline", baseline.build(design, 1), "functional"),
                                     ("cycle_exact", baseline.build(design, 1), "cycle_exact"),
                                     ("pulseguard", guided(design), "pulse")):
            times = []
            for _ in range(reps):
                res = sim.run({"s": suite}, [checker])
                assert res["suites"]["s"]["executed"] == len(suite)
                times.append((res["wall"], res["suites"]["s"]["seconds"]))
            row[name] = {"tests": len(suite), "ticks": sum(len(t["stim"]) for t in suite),
                         "wall_s": st.median(t[0] for t in times), "sim_s": st.median(t[1] for t in times)}
        out[design] = row
        print("scaling", design, flush=True)
    return out


def _coverage_row(item):
    d, s = item
    b, g = baseline.build(d, s), guided_suite(d, s, patience=50)[0]
    (bc, bb), (gc, gb) = curve(d, b), curve(d, g)
    goal = bb & gb
    return {"seed": s, "baseline": bc, "guided": gc, "goal": len(goal),
            "baseline_tests": tests_to_reach(d, b, goal), "guided_tests": tests_to_reach(d, g, goal)}


def coverage(seeds, jobs):
    """Model only, no timing involved, so safe to run in parallel."""
    items = [(d, s) for d in ALL for s in seeds]
    out = {d: [] for d in ALL}
    for (d, s), row in zip(items, pmap(_coverage_row, items, jobs)):
        out[d].append(row)
    print("coverage done", flush=True)
    return out


def known_equivalence():
    r = json.loads((REPORTS / "results.json").read_text())["mutants"]
    s = json.loads((REPORTS / "systematic.json").read_text())["mutants"]
    return {m["id"]: m["equivalence"] for m in r + s}


def mutant_plan():
    """(group, design, id, operator, RTL source list, known equivalence | "screen" | "unscreened")."""
    known = known_equivalence()

    def written(design, mid, text):
        path = BUILD / "ext" / mid / f"{design}.sv"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    for d in DESIGNS:
        for mid, op, *_ in MUTANTS[d]:
            yield "handwritten", d, mid, op, sources_of(d, apply(d, mid, BUILD / "mutants")), known[mid]
        for m in generate(d):
            yield "mechanical", d, m["id"], m["op"], sources_of(d, written(d, m["id"], m["src"])), known[m["id"]]
        for m in generate_extra(d):
            yield "new_operators", d, m["id"], m["op"], sources_of(d, written(d, m["id"], m["src"])), "screen"
    for d in EXTENDED[1:]:
        for m in generate(d) + generate_extra(d):
            yield "scaled", d, m["id"], m["op"], sources_of(d, written(d, m["id"], m["src"])), "unscreened"
    d = "pulse_pipeline_jitter"
    wrapper = ROOT / "rtl" / f"{d}.sv"
    for mid, op, *_ in MUTANTS["pulse_pipeline"]:        # defective core inside the jittery system
        core = apply("pulse_pipeline", mid, BUILD / "mutants")
        yield "jitter", d, f"{mid}+J", op, [core, wrapper], known[mid]
    for m in generate(d) + generate_extra(d):            # defects in the jitter stage itself
        src = sources_of(d, written(d, m["id"], m["src"]))
        yield "jitter", d, m["id"], m["op"], src, "unscreened"


@functools.lru_cache(maxsize=1)
def _suites(design, seeds):
    suites = {}
    for s in seeds:
        suites[f"base{s}"] = baseline.build(design, s)
        suites[f"guided{s}"] = guided(design, s)
    return suites


def _job(item):
    (group, d, mid, op, sources, eq), seeds = item
    if eq == "screen":
        eq = equivalence.screen(d, ROOT / "rtl" / f"{d}.sv", sources[-1], BUILD / "equiv" / mid)
    checkers = ["functional", "pulse"] + ([] if d == "pulse_pipeline_jitter" else ["cycle_exact"])
    row = {"group": group, "design": d, "id": mid, "op": op, "equivalence": eq}
    if eq != "equivalent":
        res = Sim(d, sources, mid.replace("+", "_")).run(_suites(d, seeds), checkers)["suites"]
        hit = lambda suite, c: res[suite]["first_failure"].get(c)
        row["runs"] = {str(s): {"A_functional": bool(hit(f"base{s}", "functional")),
                                "C_cycle_exact": bool(hit(f"base{s}", "cycle_exact")) if "cycle_exact" in checkers else None,
                                "B_pulseguard": bool(hit(f"guided{s}", "pulse"))} for s in seeds}
    return row


def mutation(items, seeds, jobs):
    rows = []
    for row in pmap(_job, [(i, tuple(seeds)) for i in items], jobs):
        print(row["group"], row["id"], row["op"], row["equivalence"],
              list(row.get("runs", {}).get(str(seeds[0]), {}).values()), flush=True)
        rows.append(row)
    return rows


def measure(a):
    """Scaling timings (serial, unloaded machine) and the model-only coverage study."""
    res = {"environment": environment(), "seeds": list(range(1, a.seeds + 1)), "coverage_seeds": a.cov_seeds}
    res["scaling"] = scaling(a.reps)
    res["coverage"] = coverage(range(1, a.cov_seeds + 1), a.jobs)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--cov-seeds", type=int, default=20)
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--part", choices=["all", "measure", "mutants", "merge"], default="all")
    ap.add_argument("--shard", type=parse_shard, default=(1, 1))
    ap.add_argument("--jobs", type=int, default=default_jobs())
    a = ap.parse_args()
    t0, shards = time.time(), REPORTS / "shards"
    seeds = list(range(1, a.seeds + 1))
    if a.part == "mutants":
        write_shard(shards, "extensions", a.shard,
                    mutation(shard(list(mutant_plan()), a.shard), seeds, a.jobs))
        return
    if a.part == "merge":
        res = json.loads((shards / "extensions-measure.json").read_text())
        res["mutants"] = read_shards(shards, "extensions", [p[2] for p in mutant_plan()])
    else:
        res = measure(a)
        if a.part == "measure":
            shards.mkdir(parents=True, exist_ok=True)
            (shards / "extensions-measure.json").write_text(json.dumps(res))
            return
        res["mutants"] = mutation(list(mutant_plan()), seeds, a.jobs)
    res["seconds"] = time.time() - t0
    (REPORTS / "extensions.json").write_text(json.dumps(res, separators=(",", ":")))
    print("done", round(res["seconds"]), "s")


if __name__ == "__main__":
    main()
