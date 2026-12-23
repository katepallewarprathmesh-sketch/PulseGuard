"""The side-by-side comparison on all eight designs.

  A  functional scoreboard, random tests (baseline)
  C  cycle-exact scoreboard (window-aware where timing jitters), same random tests
  B  PulseGuard: pulse monitor, cost-aware optimized tests
  F  PulseGuard full budget: B's tests, then more generated tests up to the baseline's tick count

--part measure  serial timing: coverage closure and full-suite runtime
--part mutants  every existing defect set plus interface faults and FIFO/arbiter jitter (sharded)
--part merge    shards -> reports/priorities.json and CSV files in reports/data/
  X  checker swap: C's scoreboard on F's tests (separates what the tests add from what the monitor adds)
Reported seeds start at 1; the optimizer was tuned on seeds 101-120 only. F was designed after the
misses of seeds 1-3 were known, so seeds 4-6 are reported separately as held out.
"""
import argparse
import csv
import functools
import hashlib
import json
import os
import statistics as st
import time

from benchmarks.baseline import suite as baseline
from benchmarks.parallel import default_jobs, parse_shard, pmap, read_shards, shard, write_shard
from benchmarks.run import BUILD, REPORTS, ROOT, environment
from benchmarks.run_extensions import mutant_plan as earlier_plan
from benchmarks.sim import Sim, sources_of
from covtools.coverage_engine import curve, tests_to_reach
from generator.optimizer import full_budget_suite, optimized_suite
from generator.prioritizer import guided_suite
from generator.scenario_generator import ADDED, ALL_DESIGNS, JITTERED, family
from mutation.faults import fault_mutants
from mutation.mutation_engine import MUTANTS, apply

DATA, LOGS, SHARDS = REPORTS / "data", REPORTS / "logs", REPORTS / "shards"
METHODS = ("baseline", "cycle_exact", "previous", "optimized")
JITTER_DEFECTS = [          # (operator, golden text, defective text) in rtl/pulse_jitter.sv
    ("no_clamp", "(jit == 2'd3) ? 2'd2 : jit", "jit"),
    ("overtaking", "busy[1] ? 2'd2 : (busy[0]", "(busy[0]"),
    ("merge_with_waiting", "want == 2'd0) ? 2'd1", "want == 2'd0) ? 2'd0"),
    ("lost_zero_delay", "out_p <= busy[0] || (in_p && place == 2'd0);", "out_p <= busy[0];"),
    ("ignores_order", "out_p <= busy[0] || (in_p && place == 2'd0);", "out_p <= busy[0] || (in_p && want == 2'd0);"),
    ("wrong_payload_slot", "out_v <= v1;", "out_v <= v2;"),
    ("lost_shift", "busy[0] <= busy[1] || (in_p && place == 2'd1);", "busy[0] <= in_p && place == 2'd1;"),
    ("stale_payload", "v1 <= v2;", "v1 <= v1;"),
    ("duplicate_slot", "busy[1] <= in_p && place == 2'd2;", "busy[1] <= in_p && place == 2'd2 || busy[1] && !busy[0];"),
]


def exact_checker(design):
    return "window" if design in JITTERED else "cycle_exact"


def log_to(name):
    LOGS.mkdir(parents=True, exist_ok=True)
    handle = open(LOGS / f"{name}.log", "w")
    def log(text):
        line = f"{time.strftime('%H:%M:%S')} {text}"
        print(line, flush=True)
        handle.write(line + "\n")
        handle.flush()
    log("environment " + json.dumps(environment()))
    return log


def suites_for(design, seed):
    """{method: (suite, checker, generation)}; A and C run the identical tests."""
    base = baseline.build(design, seed)
    previous = guided_suite(design, seed, patience=50)[0]
    optimized = optimized_suite(design, seed)
    return {"baseline": (base, "functional"), "cycle_exact": (base, exact_checker(design)),
            "previous": (previous, "pulse"), "optimized": (optimized, "pulse")}


def full_for(design, seed, base, short):
    return full_budget_suite(design, seed, sum(len(t["stim"]) for t in base), short)


def closure(design, sim, seed, reps):
    """Time to the common coverage goal = generation spent + time inside the simulator."""
    suites = suites_for(design, seed)
    bins = {m: curve(design, s)[1] for m, (s, _) in suites.items()}
    goal = set.intersection(*bins.values())
    n = {m: tests_to_reach(design, s, goal) for m, (s, _) in suites.items()}
    times, gen = {m: [] for m in METHODS}, {m: [] for m in METHODS}
    for _ in range(reps):
        again = suites_for(design, seed)            # re-generate so generation time is re-measured
        for m, (s, checker) in again.items():
            run = sim.run({m: s[:n[m]]}, [checker])["suites"][m]
            assert run["executed"] == n[m] and not run["first_failure"][checker], (design, seed, m)
            gen[m].append(s[n[m] - 1].get("selected_at", 0.0))
            times[m].append(run["seconds"] + gen[m][-1])
    return [{"design": design, "seed": seed, "method": m, "goal_bins": len(goal),
             "bins_missed_of_baseline": len(bins["baseline"] - bins[m]), "tests": n[m],
             "ticks": sum(len(t["stim"]) for t in suites[m][0][:n[m]]),
             "generation_s": st.median(gen[m]), "closure_s": st.median(times[m])} for m in METHODS]


def runtime(design, sim, reps):
    """Full-suite regression on the correct design (seed 1), suites already generated."""
    rows = []
    suites = suites_for(design, 1)
    suites["full"] = (full_for(design, 1, suites["baseline"][0], suites["optimized"][0]), "pulse")
    for m, (suite, checker) in suites.items():
        res = []
        for _ in range(reps):
            r = sim.run({m: suite}, [checker])
            assert r["suites"][m]["executed"] == len(suite) and not r["suites"][m]["first_failure"][checker]
            res.append((r["wall"], r["suites"][m]["seconds"]))
        rows.append({"design": design, "method": m, "tests": len(suite),
                     "ticks": sum(len(t["stim"]) for t in suite), "bins": len(curve(design, suite)[1]),
                     "wall_s": st.median(x[0] for x in res), "sim_s": st.median(x[1] for x in res)})
    return rows


def measure(seeds, reps):
    log = log_to("priorities-measure")
    log(f"seeds {seeds} reps {reps}")
    os.environ["PG_LOGS"] = str(LOGS / "sim")
    out = {"seeds": seeds, "reps": reps, "environment": environment(), "closure": [], "runtime": []}
    for d in ALL_DESIGNS:
        sim = Sim(d)
        for s in seeds:
            rows = closure(d, sim, s, reps)
            out["closure"] += rows
            log(f"closure {d} seed {s} " + " ".join(
                f"{r['method']}={r['tests']}t/{r['closure_s']:.4f}s" for r in rows))
        out["runtime"] += runtime(d, sim, reps)
        log(f"runtime {d} done")
    del os.environ["PG_LOGS"]
    return out


def plan():
    """(group, design, id, operator, RTL source list, known equivalence | "screen" | "unscreened")."""
    yield from earlier_plan()

    def written(mid, name, text):
        path = BUILD / "ext" / mid / f"{name}.sv"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    for d in ADDED:
        deps = sources_of(d)                                   # core, jitter stage, wrapper
        core = f"pulse_{family(d)}"
        for mid, op, *_ in MUTANTS[core]:                      # defective core inside the jittery system
            yield ("jitter_added", d, f"{mid}+J", op,
                   [apply(core, mid, BUILD / "mutants"), *deps[1:]], "core")
        for m in jitter_stage_mutants(d):
            yield ("jitter_added", d, m["id"], m["op"],
                   [deps[0], written(m["id"], "pulse_jitter", m["src"]), deps[2]], "unscreened")
    for d in ALL_DESIGNS:
        for m in fault_mutants(d):
            yield ("interface_faults", d, m["id"], m["op"],
                   [*sources_of(d)[:-1], written(m["id"], f"{d}_dut", m["dut"]),
                    written(m["id"], d, m["src"])], "unscreened")


def jitter_stage_mutants(design):
    """Hand-written defects of the shared output jitter stage."""
    text = (ROOT / "rtl" / "pulse_jitter.sv").read_text()
    out = []
    for i, (op, old, new) in enumerate(JITTER_DEFECTS, 1):
        assert text.count(old) >= 1, op
        out.append({"id": f"JS-{design.split('_')[1]}-{i:02d}", "op": op, "src": text.replace(old, new, 1)})
    return out


@functools.lru_cache(maxsize=1)
def _suites(design, seed):
    return suites_for(design, seed)


def _job(item):
    (group, d, mid, op, sources, eq), seeds = item
    sim = Sim(d, sources, mid)
    exact = exact_checker(d)
    row = {"group": group, "design": d, "id": mid, "op": op, "equivalence": eq,
           "source_sha1": hashlib.sha1(b"".join(open(p, "rb").read() for p in sources)).hexdigest(),
           "runs": {}}
    for s in seeds:
        suites = _suites(d, s)
        a = sim.run({"r": suites["baseline"][0]}, ["functional", exact])["suites"]["r"]["first_failure"]
        b = sim.run({"g": suites["optimized"][0]}, ["pulse"])["suites"]["g"]["first_failure"]
        first = lambda f: f["test"] if f else 0                # 0 = not detected
        found = first(b["pulse"])
        short = suites["optimized"][0]
        full = found
        tests = full_for(d, s, suites["baseline"][0], short)
        swapped = first(sim.run({"x": tests}, [exact])["suites"]["x"]["first_failure"][exact])
        if not found:                 # F starts with B's tests, so only the fill is left to run
            fill = full_for(d, s, suites["baseline"][0], short)[len(short):]
            later = first(sim.run({"f": fill}, ["pulse"])["suites"]["f"]["first_failure"]["pulse"])
            full = len(short) + later if later else 0
        row["runs"][str(s)] = {"A": first(a["functional"]), "C": first(a[exact]), "B": found, "F": full, "X": swapped}
    return row


def mutation(items, seeds, jobs, log):
    rows = []
    for i, row in enumerate(pmap(_job, [(p, tuple(seeds)) for p in items], jobs), 1):
        rows.append(row)
        log(f"mutant {i}/{len(items)} {row['group']} {row['design']} {row['id']} {row['op']} "
            + " ".join(f"seed{s}:" + ",".join(f"{k}={v}" for k, v in r.items()) for s, r in row["runs"].items()))
    return rows


def resolve_equivalence(rows):
    """Use the formal verdicts already produced for the earlier defect sets."""
    ext = json.loads((REPORTS / "extensions.json").read_text())["mutants"]
    known = {(m["group"], m["id"]): m["equivalence"] for m in ext}
    core = {m["id"]: m["equivalence"] for m in json.loads((REPORTS / "results.json").read_text())["mutants"]}
    for m in rows:
        if m["equivalence"] == "screen":
            m["equivalence"] = known[m["group"], m["id"]]
        elif m["equivalence"] == "core":
            m["equivalence"] = core[m["id"].removesuffix("+J")]
    return rows


def write_csv(name, rows):
    DATA.mkdir(parents=True, exist_ok=True)
    with open(DATA / f"{name}.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def equal_budget(seeds):
    """{design: {seed: n}}: the first n baseline tests cost no more simulated ticks than the whole
    optimized suite. A baseline detection at test index <= n would have happened on an equal budget."""
    out = {}
    for d in ALL_DESIGNS:
        out[d] = {}
        for s in seeds:
            limit = sum(len(t["stim"]) for t in optimized_suite(d, s))
            used, n = 0, 0
            for t in baseline.build(d, s):
                used += len(t["stim"])
                if used > limit:
                    break
                n += 1
            out[d][str(s)] = n
    return out


def short_sizes(seeds):
    """{design: {seed: tests in the short suite}}: an X index up to this is a short-suite detection."""
    return {d: {str(s): len(optimized_suite(d, s)) for s in seeds} for d in ALL_DESIGNS}


def export(res):
    write_csv("closure", res["closure"])
    write_csv("runtime", res["runtime"])
    write_csv("detection", [
        {"group": m["group"], "design": m["design"], "id": m["id"], "operator": m["op"],
         "equivalence": m["equivalence"], "seed": s, "functional_first_test": r["A"],
         "cycle_exact_first_test": r["C"], "pulseguard_first_test": r["B"], "pulseguard_full_first_test": r["F"],
         "cycle_exact_on_pulseguard_tests_first_test": r["X"], "source_sha1": m["source_sha1"]}
        for m in res["mutants"] for s, r in m["runs"].items()])
    tests = []
    for d in ALL_DESIGNS:
        for s in res["mutation_seeds"]:
            suites = suites_for(d, s)
            suites["full"] = (full_for(d, s, suites["baseline"][0], suites["optimized"][0]), "pulse")
            for method, (suite, _) in suites.items():
                if method == "cycle_exact":            # same tests as the baseline
                    continue
                tests += [{"design": d, "seed": s, "method": method, "order": i, "test": t["name"],
                           "test_seed": "" if t["seed"] is None else t["seed"], "ticks": len(t["stim"]),
                           "stimulus_sha1": hashlib.sha1(json.dumps(t["stim"], sort_keys=True).encode()).hexdigest()}
                          for i, t in enumerate(suite, 1)]
    write_csv("seeds", tests)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=10, help="timing seeds")
    ap.add_argument("--mutation-seeds", type=int, default=6)
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--part", choices=["all", "measure", "mutants", "merge"], default="all")
    ap.add_argument("--shard", type=parse_shard, default=(1, 1))
    ap.add_argument("--jobs", type=int, default=default_jobs())
    a = ap.parse_args()
    mseeds = list(range(1, a.mutation_seeds + 1))
    SHARDS.mkdir(parents=True, exist_ok=True)
    if a.part in ("all", "measure"):
        res = measure(list(range(1, a.seeds + 1)), a.reps)
        (SHARDS / "priorities-measure.json").write_text(json.dumps(res))
    if a.part in ("all", "mutants"):
        log = log_to(f"priorities-mutants-{a.shard[0]}of{a.shard[1]}")
        log(f"seeds {mseeds}")
        rows = mutation(shard(list(plan()), a.shard), mseeds, a.jobs, log)
        write_shard(SHARDS, "priorities", a.shard, rows)
    if a.part in ("all", "merge"):
        res = json.loads((SHARDS / "priorities-measure.json").read_text())
        res["mutants"] = resolve_equivalence(read_shards(SHARDS, "priorities", [p[2] for p in plan()]))
        res["mutation_seeds"] = mseeds
        res["budget"] = equal_budget(mseeds)
        res["short_tests"] = short_sizes(mseeds)
        (REPORTS / "priorities.json").write_text(json.dumps(res, separators=(",", ":")))
        export(res)


if __name__ == "__main__":
    main()
