"""Baseline A: directed tests + N uniform-random tests; functional scoreboard."""
from generator.scenario_generator import directed_tests, random_test

N_RANDOM = 200
CHECKER = "functional"


def build(design, seed, n=N_RANDOM):
    suite = [{"name": f"directed{i}", "seed": None, "stim": s}
             for i, s in enumerate(directed_tests(design))]
    return suite + [{"name": "random", "seed": seed * 1_000_000 + i,
                     "stim": random_test(design, seed * 1_000_000 + i)} for i in range(n)]
