"""Coverage-guided selection. Candidates are scored on the reference model only
(no DUT simulation); the one adding most new bins is scheduled next."""
import time
from models.pulse_reference import simulate
from .scenario_generator import directed_tests, phased_test


def guided_suite(design, seed, max_tests=200, candidates=12, patience=4):
    """Directed tests, then greedy picks until `patience` rounds add no new bin."""
    covered, suite, stale, k = set(), [], 0, 0
    t0 = time.perf_counter()
    for i, stim in enumerate(directed_tests(design)):
        covered |= simulate(design, stim).cov
        suite.append({"name": f"directed{i}", "seed": None, "stim": stim,
                      "selected_at": time.perf_counter() - t0})
    while len(suite) < max_tests and stale < patience:
        best = None
        for _ in range(candidates):
            s = seed * 1_000_000 + k
            k += 1
            stim = phased_test(design, s)
            gain = simulate(design, stim).cov - covered
            if best is None or len(gain) > len(best[0]):
                best = (gain, s, stim)
        if not best[0]:
            stale += 1
            continue
        stale = 0
        covered |= best[0]
        suite.append({"name": "guided", "seed": best[1], "stim": best[2],
                      "selected_at": time.perf_counter() - t0})
    return suite, time.perf_counter() - t0
