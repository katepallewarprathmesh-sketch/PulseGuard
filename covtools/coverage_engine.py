"""Coverage computation over a suite of tests (model-derived bins)."""
from models.pulse_reference import simulate


def curve(design, suite):
    """Cumulative number of distinct bins after each test, and the final bin set."""
    covered, points = set(), []
    for test in suite:
        covered |= simulate(design, test["stim"]).cov
        points.append(len(covered))
    return points, covered


def tests_to_reach(design, suite, goal_bins):
    """How many tests until every goal bin is hit (None if never)."""
    missing = set(goal_bins)
    for i, test in enumerate(suite, 1):
        missing -= simulate(design, test["stim"]).cov
        if not missing:
            return i
    return None
