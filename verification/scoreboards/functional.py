"""Baseline A checker: conventional functional scoreboard plus basic assertions.

A trace is a list with one dict per tick: {"pulses": [[port, value...]], "state": {...}}.
It compares, per output channel, the ORDERED SEQUENCE of values (timestamps ignored),
and the final value of level signals.
"""
from models.pulse_reference import simulate


def check(design, stimulus, trace):
    model = simulate(design, stimulus)
    exp, got = {}, {}
    for ev in model.sched.events:          # creation order == expected per-channel order
        exp.setdefault(ev.dest, []).append(ev.value)
    for tick in trace:
        gnts = 0
        for port, *val in tick["pulses"]:
            got.setdefault(port, []).append(tuple(val))
            gnts += port == "gnt"
        # basic assertions
        if gnts > 1:
            return {"kind": "ASSERT_GRANT_ONEHOT"}
        if tick["state"].get("count", 0) > getattr(model, "DEPTH", 4):
            return {"kind": "ASSERT_COUNT_BOUND"}
    for port in sorted(set(exp) | set(got)):
        if exp.get(port, []) != got.get(port, []):
            return {"kind": "SCOREBOARD_MISMATCH", "port": port}
    if trace and model.state and trace[-1]["state"] != model.state[-1]:
        return {"kind": "FINAL_STATE_MISMATCH"}
    return None
