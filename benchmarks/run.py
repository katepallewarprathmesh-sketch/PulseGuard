"""Run the full baseline-vs-PulseGuard experiment and write reports/results.json."""
import argparse
import json
import platform
import statistics as st
import subprocess
import time
from pathlib import Path

from benchmarks.baseline import suite as baseline
from benchmarks.pulseguard import suite as pulseguard
from benchmarks.sim import BUILD, ROOT, Sim
from covtools.coverage_database import CoverageDB
from covtools.coverage_engine import curve, tests_to_reach
from formal.mutant_check import catches
from generator.scenario_generator import DESIGNS
from mutation import equivalence
from mutation.mutation_engine import MUTANTS, apply

REPORTS = ROOT / "reports"
CONFIGS = {"baseline": ("base", "functional"), "baseline_stim+pulse_checker": ("base", "pulse"),
           "guided_stim+functional_checker": ("guided", "functional"), "pulseguard": ("guided", "pulse")}


def cmd(*a):
    try:
        return subprocess.run(a, capture_output=True, text=True).stdout.strip().splitlines()[0]
    except (OSError, IndexError):
        return "unknown"


def environment():
    cpu = next((l.split(":")[1].strip() for l in open("/proc/cpuinfo") if "model name" in l), "?")
    mem = int(open("/proc/meminfo").readline().split()[1]) // 1024
    import cocotb
    return {"cpu": cpu, "cores": __import__("os").cpu_count(), "mem_mb": mem,
            "os": platform.platform(), "python": platform.python_version(), "cocotb": cocotb.__version__,
            "verilator": cmd("verilator", "--version"), "yosys": cmd("yosys", "-V"),
            "sby": cmd("sby", "--version")}


def coverage_study(seeds, db):
    """Model-only: tests needed to reach the bins that BOTH approaches reach within 200 tests."""
    out = {}
    for d in DESIGNS:
        rows, curves = [], []
        for s in seeds:
            b = baseline.build(d, s)
            g, gen = pulseguard.build(d, s, patience=50)
            (bc, bbins), (gc, gbins) = curve(d, b), curve(d, g)
            goal = bbins & gbins
            rows.append({"seed": s, "goal_bins": len(goal),
                         "base_bins": len(bbins), "guided_bins": len(gbins),
                         "only_base": sorted(bbins - gbins), "only_guided": sorted(gbins - bbins),
                         "base_tests": tests_to_reach(d, b, goal), "guided_tests": tests_to_reach(d, g, goal),
                         "guided_generation_s": gen})
            curves.append((bc, gc))
            if s <= 5:
                db.record(d, "baseline", s, b)
                db.record(d, "guided", s, g)
        out[d] = {"per_seed": rows, "curve_seed1": {"baseline": curves[0][0], "guided": curves[0][1]}}
    return out


def closure_time(design, sim, study, seeds):
    """Measured in-simulator time (plus generation time) to reach the coverage goal."""
    rows = []
    for r in study[design]["per_seed"]:
        s = r["seed"]
        if s not in seeds:
            continue
        g, _ = pulseguard.build(design, s, patience=50)
        gen = g[r["guided_tests"] - 1]["selected_at"]    # time spent until the goal test was chosen
        suites = {"base": baseline.build(design, s)[:r["base_tests"]], "guided": g[:r["guided_tests"]]}
        times = {k: [] for k in suites}
        for _ in range(3):
            for k, checker in (("base", baseline.CHECKER), ("guided", pulseguard.CHECKER)):
                su = sim.run({k: suites[k]}, [checker])["suites"][k]
                assert su["executed"] == len(suites[k]), "timing run stopped early"
                times[k].append(su["seconds"])
        rows.append({"seed": s, "base_s": st.median(times["base"]),
                     "guided_sim_s": st.median(times["guided"]), "guided_gen_s": gen})
    return rows


def regression_runtime(design, sim, seed, reps):
    """Golden-RTL regression: full suite + its own checker. Simulator already built."""
    rows = {"baseline": [], "pulseguard": [], "pulseguard_frozen": []}
    for _ in range(reps):
        res = sim.run({"s": pulseguard.load_frozen(design)}, [pulseguard.CHECKER])
        su = res["suites"]["s"]
        rows["pulseguard_frozen"].append({"wall_s": res["wall"], "check_and_sim_s": su["seconds"],
                                          "tests": su["executed"], "ticks": su["ticks"], "gen_s": 0.0})
        res = sim.run({"s": baseline.build(design, seed)}, [baseline.CHECKER])
        su = res["suites"]["s"]
        rows["baseline"].append({"wall_s": res["wall"], "check_and_sim_s": su["seconds"],
                                 "tests": su["executed"], "ticks": su["ticks"], "gen_s": 0.0})
        g, gen = pulseguard.build(design, seed)
        res = sim.run({"s": g}, [pulseguard.CHECKER])
        su = res["suites"]["s"]
        rows["pulseguard"].append({"wall_s": res["wall"] + gen, "check_and_sim_s": su["seconds"] + gen,
                                   "tests": su["executed"], "ticks": su["ticks"], "gen_s": gen})
    return {k: {f: st.median(r[f] for r in v) for f in v[0]} for k, v in rows.items()}


def build_suites(design, seeds):
    suites = {}
    for s in seeds:
        suites[f"base{s}"] = baseline.build(design, s)
        g = pulseguard.build(design, s)[0]
        suites[f"guided{s}"] = g
        # equal-budget control: baseline cut to as many tests as the guided suite
        suites[f"basecut{s}"] = suites[f"base{s}"][:len(g)]
    suites["frozen"] = pulseguard.load_frozen(design)
    return suites


def evaluate(design, rtl, mid, suites, seeds, minimize=None):
    """Equivalence screen, formal properties and all simulation configurations for one mutant."""
    eq = equivalence.screen(design, ROOT / "rtl" / f"{design}.sv", rtl, BUILD / "equiv" / mid)
    formal = catches(design, rtl, BUILD / "formal_mut" / mid)
    res = Sim(design, rtl, mid).run(suites, ["functional", "pulse"], minimize)
    runs = {}
    for s in seeds:
        f = lambda n, c: (res["suites"][n]["first_failure"][c] or {}).get("test")
        runs[s] = {name: f(f"{stim}{s}", chk) for name, (stim, chk) in CONFIGS.items()}
        runs[s]["baseline_equal_budget"] = f(f"basecut{s}", "functional")
        runs[s]["pulseguard_frozen"] = f("frozen", "pulse")
    return {"equivalence": eq, "formal_detects": formal, "runs": runs, "minimized": res["minimized"]}


def mutation_study(design, seeds):
    suites = build_suites(design, seeds)
    rows = []
    for mid, klass, old, new in MUTANTS[design]:
        rtl = apply(design, mid, BUILD / "mutants")
        trace = REPORTS / "traces" / f"{mid}.json"
        trace.unlink(missing_ok=True)
        row = {"id": mid, "class": klass, "design": design, "original": old, "mutated": new,
               **evaluate(design, rtl, mid, suites, seeds,
                          {"suite": f"guided{seeds[0]}", "path": str(trace), "mutant": mid})}
        rows.append(row)
        hit = {k: sum(row["runs"][s][k] is not None for s in seeds) for k in row["runs"][seeds[0]]}
        print(f"{mid} {klass:16} {row['equivalence']:15} formal={row['formal_detects']!s:5} detected/seeds={list(hit.values())}", flush=True)
    return rows


def replay_minimized(mutants):
    """Every reduced trace must PASS on the golden RTL (no false alarm introduced by reduction)."""
    for d in DESIGNS:
        suites = {m["id"]: [{"seed": None, "stim": m["minimized"]["stim"]}]
                  for m in mutants if m["design"] == d and m["minimized"]}
        res = Sim(d).run(suites, ["pulse"])
        for m in mutants:
            if m["id"] in suites:
                m["minimized"]["passes_on_golden"] = res["suites"][m["id"]]["first_failure"]["pulse"] is None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=5, help="seeds for simulation experiments")
    ap.add_argument("--cov-seeds", type=int, default=20)
    ap.add_argument("--reps", type=int, default=7)
    a = ap.parse_args()
    seeds = list(range(1, a.seeds + 1))
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / "coverage.sqlite").unlink(missing_ok=True)
    t0 = time.time()
    res = {"environment": environment(), "seeds": seeds, "coverage_seeds": a.cov_seeds,
           "reps": a.reps, "random_tests": baseline.N_RANDOM}
    res["coverage"] = coverage_study(range(1, a.cov_seeds + 1), CoverageDB(REPORTS / "coverage.sqlite"))
    res["closure"], res["regression"], res["mutants"] = {}, {}, []
    for d in DESIGNS:
        sim = Sim(d)
        res["closure"][d] = closure_time(d, sim, res["coverage"], seeds)
        res["regression"][d] = regression_runtime(d, sim, seeds[0], a.reps)
        res["mutants"] += mutation_study(d, seeds)
    replay_minimized(res["mutants"])
    res["total_seconds"] = time.time() - t0
    (REPORTS / "results.json").write_text(json.dumps(res, indent=1))
    print("done", round(res["total_seconds"]), "s")


if __name__ == "__main__":
    main()
