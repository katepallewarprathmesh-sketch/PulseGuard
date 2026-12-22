"""Baseline C: an independent cycle-exact scoreboard, as a conventional RTL engineer writes it.

Deliberately shares NO code with models/ or the pulse monitor: each design has its own small
per-tick golden model, and outputs are compared every tick. It assumes a fixed latency.
"""


def _pipeline(stim, latency):
    last, due = None, {}
    for t, inp in enumerate(stim):
        now = []
        if "in" in inp:
            if last is None or t - last >= 3:
                last = t
                due[t + latency] = ("out", inp["in"][0], inp["in"][1])
            else:
                now.append(("rej",))
        if t in due:
            now.append(due[t])
        yield now, {}


def _fifo(stim, depth):
    store = []
    for inp in stim:
        now = []
        had = len(store)
        popping = "pop" in inp and had > 0
        if popping:
            now.append(("out", store.pop(0)))
        elif "pop" in inp:
            now.append(("unf",))
        if "push" in inp:
            if had < depth or popping:
                store.append(inp["push"])
            else:
                now.append(("ovf",))
        yield now, {"count": len(store)}


def _arbiter(stim, n):
    waiting, head, hold = [False] * n, 0, False
    for inp in stim:
        now, chosen = [], None
        if not hold:
            for i in list(range(head, n)) + list(range(head)):
                if waiting[i]:
                    chosen = i
                    break
        if chosen is not None:
            now.append(("gnt", chosen))
        for i in inp.get("req", []):
            if waiting[i] and i != chosen:
                now.append(("drop", i))
        if chosen is not None:
            waiting[chosen] = False
            head = (chosen + 1) % n
        hold = chosen is not None          # one idle tick after each grant
        for i in inp.get("req", []):
            waiting[i] = True
        yield now, {}


GOLDEN = {
    "pulse_pipeline": lambda s: _pipeline(s, 5),
    "pulse_pipeline_jitter": lambda s: _pipeline(s, 7),     # nominal (middle) latency
    "pulse_fifo": lambda s: _fifo(s, 4),
    "pulse_fifo64": lambda s: _fifo(s, 64),
    "pulse_arbiter": lambda s: _arbiter(s, 4),
    "pulse_arbiter16": lambda s: _arbiter(s, 16),
}


def check(design, stimulus, trace):
    for t, ((pulses, state), seen) in enumerate(zip(GOLDEN[design](stimulus), trace)):
        if sorted(pulses) != sorted(tuple(p) for p in seen["pulses"]) or state != seen["state"]:
            return {"kind": "CYCLE_MISMATCH", "t": t}
    return None
