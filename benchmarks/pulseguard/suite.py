"""System B: coverage-guided suite (prioritized order) with the pulse-aware monitor."""
from generator.prioritizer import guided_suite

CHECKER = "pulse"


def build(design, seed, **kw):
    return guided_suite(design, seed, **kw)     # (suite, generation_seconds)
