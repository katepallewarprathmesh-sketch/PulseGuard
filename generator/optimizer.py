"""Cost-aware coverage-guided generation (second generation of the prioritizer).

Differences from prioritizer.guided_suite:
  * directed tests are not forced to run first; they compete with generated ones,
  * every test is TRIMMED after the last tick that adds a new coverage bin,
  * tests are ranked by new bins per simulated tick, from a small candidate batch,
  * candidates that lost a round stay in a pool while they can still add a bin.
Candidates are scored on the reference model only.
"""
import time

from models.pulse_reference import DRAIN, MODELS
from .scenario_generator import directed_tests, phased_test

# Chosen on tuning seeds 101-120 (never used for reported numbers). The batch starts at one
# candidate (cheap while new bins are easy) and doubles each time a whole batch adds nothing.
CANDIDATES = 1
MAX_BATCH = 8
PATIENCE = 24


class _CoverageOnly:
    """Stands in for the event scheduler: scoring candidates needs bins, not expected events."""
    def schedule(self, *args, **kwargs):
        pass


def _first_hits(design, stim):
    """{bin: number of leading ticks needed to hit it}. One model pass per stimulus, ever."""
    model = MODELS[design]()
    model.sched = _CoverageOnly()
    step, cov, hits, size = model.step, model.cov, {}, 0
    for t, inp in enumerate(stim):
        step(t, inp)
        if len(cov) != size:
            hits.update(dict.fromkeys(cov.difference(hits), t + 1))
            size = len(cov)
    return hits


def _trim(stim, keep):
    keep = min(keep, len(stim) - DRAIN)
    return stim[:keep] + [{} for _ in range(DRAIN)]


def optimized_suite(design, seed, candidates=CANDIDATES, patience=PATIENCE, max_tests=200,
                    max_batch=MAX_BATCH):
    t0 = time.perf_counter()
    covered, suite, stale, k, size = set(), [], 0, 0, candidates
    pool = [(f"directed{i}", None, d, _first_hits(design, d))
            for i, d in enumerate(directed_tests(design))]
    while len(suite) < max_tests and stale < patience:
        for _ in range(size):
            s = seed * 1_000_000 + k
            k += 1
            stim = phased_test(design, s)
            pool.append(("guided", s, stim, _first_hits(design, stim)))
        best, keep = None, []
        for cand in pool:
            name, s, stim, hits = cand
            new = hits.keys() - covered
            if not new:
                continue                         # can never help again
            keep.append(cand)
            short = _trim(stim, max(hits[b] for b in new))
            score = len(new) / len(short)
            if best is None or score > best[0]:
                best = (score, cand, short, new)
        pool = keep
        if best is None:
            stale += 1
            size = min(size * 2, max(max_batch, candidates))
            continue
        stale = 0
        _, cand, short, new = best
        # trimming keeps every bin in `new`; its idle drain can add bins the full test did not
        covered |= new | _first_hits(design, short).keys()
        pool.remove(cand)
        suite.append({"name": cand[0], "seed": cand[1], "stim": short,
                      "selected_at": time.perf_counter() - t0})
    return suite


def full_budget_suite(design, seed, budget, short=None):
    """Regression mode: the optimized suite first, then fresh phased tests until `budget` ticks.

    The short suite answers "is everything covered?" quickly. Rare and data-dependent defects
    need more traffic than that, so this mode spends the same simulated ticks as the baseline."""
    suite = list(short if short is not None else optimized_suite(design, seed))
    used, i = sum(len(t["stim"]) for t in suite), 0
    while True:
        s = seed * 1_000_000 + 500_000 + i          # a seed range the optimizer never draws from
        stim = phased_test(design, s)
        if used + len(stim) > budget:
            return suite
        suite.append({"name": "fill", "seed": s, "stim": stim})
        used, i = used + len(stim), i + 1
