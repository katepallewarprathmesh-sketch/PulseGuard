"""Second mutation experiment on mechanically generated mutants -> reports/systematic.json."""
import json
import time

from benchmarks.run import BUILD, REPORTS, build_suites, evaluate
from generator.scenario_generator import DESIGNS
from mutation.systematic import generate

SEEDS = [1, 2, 3, 4, 5]


def main():
    t0, rows = time.time(), []
    for d in DESIGNS:
        suites = build_suites(d, SEEDS)
        for m in generate(d):
            rtl = BUILD / "systematic" / m["id"] / f"{d}.sv"
            rtl.parent.mkdir(parents=True, exist_ok=True)
            rtl.write_text(m["src"])
            row = {"id": m["id"], "op": m["op"], "line": m["line"], "design": d}
            try:
                row.update(evaluate(d, rtl, m["id"], suites, SEEDS))
                row.pop("minimized")
            except (Exception, SystemExit) as e:       # reported, never silently dropped
                row.update({"equivalence": "tool_error", "error": str(e)[-600:]})
            rows.append(row)
            print(m["id"], m["op"], row["equivalence"], flush=True)
            (REPORTS / "systematic.json").write_text(
                json.dumps({"seeds": SEEDS, "mutants": rows, "seconds": time.time() - t0}, indent=1))
    print("done", round(time.time() - t0))


if __name__ == "__main__":
    main()
