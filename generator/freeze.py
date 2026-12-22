"""Generate the guided suite ONCE, prune it (greedy set cover, same coverage) and save it.
Fixed generation seed 1; the order is the regression priority (most new bins per tick first)."""
import json
import time
from pathlib import Path

from generator.prioritizer import guided_suite
from generator.scenario_generator import DESIGNS
from models.pulse_reference import simulate

OUT = Path(__file__).resolve().parent.parent / "benchmarks" / "pulseguard" / "frozen"
SEED = 1


def prune(design, suite):
    bins = [simulate(design, t["stim"]).cov for t in suite]
    todo, left, picked = set().union(*bins), list(range(len(suite))), []
    while todo:
        best = max(left, key=lambda i: len(bins[i] & todo) / len(suite[i]["stim"]))
        picked.append(suite[best])
        todo -= bins[best]
        left.remove(best)
    return picked


def main():
    OUT.mkdir(exist_ok=True)
    for d in DESIGNS:
        t0 = time.perf_counter()
        full, _ = guided_suite(d, SEED)
        small = prune(d, full)
        tests = [{k: t[k] for k in ("name", "seed", "stim")} for t in small]
        (OUT / f"{d}.json").write_text(json.dumps(tests, separators=(",", ":")) + "\n")
        print(f"{d}: {len(full)} -> {len(small)} tests, one-off {time.perf_counter()-t0:.3f}s")


if __name__ == "__main__":
    main()
