"""Compare the deterministic fields of a fresh run with a reference copy of reports/.
Timings are excluded. Usage: python -m benchmarks.verify_reproduction REFERENCE_DIR NEW_DIR"""
import json
import sys
from pathlib import Path


def fingerprint(folder):
    load = lambda name: json.loads((Path(folder) / name).read_text())
    e = load("extensions.json")
    p = load("priorities.json")
    verdicts = lambda rows: {m["id"]: [m["equivalence"], m["formal_detects"], m["runs"]] for m in rows}
    return {
        "main_experiment": verdicts(load("results.json")["mutants"]),
        "mechanical_experiment": verdicts(load("systematic.json")["mutants"]),
        "mutants": {m["id"] + m["group"]: [m["equivalence"], m.get("runs")] for m in e["mutants"]},
        "coverage": {d: [[r["goal"], r["baseline_tests"], r["guided_tests"]] for r in rows]
                     for d, rows in e["coverage"].items()},
        "side_by_side_mutants": {m["group"] + m["id"]: [m["equivalence"], m["runs"]] for m in p["mutants"]},
        "closure": {f"{r['design']} {r['seed']} {r['method']}": [r["goal_bins"], r["tests"], r["ticks"]]
                    for r in p["closure"]},
        "suites": {d: {k: [v["tests"], v["ticks"]] for k, v in r.items()} for d, r in e["scaling"].items()},
    }


def main(reference, new):
    a, b = fingerprint(reference), fingerprint(new)
    bad = []
    for section in a:
        for key in sorted(set(a[section]) | set(b[section])):
            if a[section].get(key) != b[section].get(key):
                bad.append(f"{section}: {key}")
    total = sum(len(v) for v in a.values())
    print(f"reproduction check: {total - len(bad)}/{total} deterministic items identical")
    for line in bad[:40]:
        print("  differs:", line)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main(*sys.argv[1:3])
