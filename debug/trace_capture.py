"""Persist a failing test: seed, stimulus, observed event trace, failing interval."""
import json
from pathlib import Path


def events(stimulus):
    return [(t, port, val) for t, inp in enumerate(stimulus) for port, val in inp.items()]


def capture(path, design, seed, stimulus, trace, violation, **extra):
    t = violation.get("t")
    rec = {"design": design, "seed": seed, "violation": violation,
           "failing_interval": None if t is None else [max(0, t - 8), t],
           "input_events": events(stimulus), "length": len(stimulus),
           "observed": [[i, *p] for i, tick in enumerate(trace) for p in tick["pulses"]], **extra}
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(rec, indent=1))
