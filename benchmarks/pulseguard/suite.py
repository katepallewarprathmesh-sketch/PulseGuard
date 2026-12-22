"""System B: coverage-guided suite (prioritized order) with the pulse-aware monitor."""
import json
from pathlib import Path

from generator.prioritizer import guided_suite

CHECKER = "pulse"


def build(design, seed, **kw):
    return guided_suite(design, seed, **kw)     # (suite, generation_seconds)


def load_frozen(design):
    """The saved regression suite (see generator/freeze.py)."""
    path = Path(__file__).resolve().parent / "frozen" / f"{design}.json"
    return json.loads(path.read_text())
