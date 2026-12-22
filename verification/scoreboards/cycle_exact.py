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
    "pulse_fifo_jitter": lambda s: _fifo(s, 4),           # core timing; see check_window
    "pulse_arbiter_jitter": lambda s: _arbiter(s, 4),
}

# Window-aware variant for jittered designs: {design: {delayed port: (earliest, latest)}},
# relative to the golden model below. Ports not listed must be on time.
WINDOWS = {
    "pulse_pipeline_jitter": {"out": (-1, 1)},            # around the nominal latency of 7
    "pulse_fifo_jitter": {"out": (1, 3)},
    "pulse_arbiter_jitter": {"gnt": (1, 3)},
}


def check_window(design, stimulus, trace):
    """Baseline C under jitter: what a conventional engineer writes when timing varies. Pulses
    are matched per port in order; the n-th observed must equal the n-th expected and arrive
    inside its window; the counts must agree; levels are compared every tick."""
    windows = WINDOWS.get(design, {})
    expected, seen = {}, {}
    for t, ((pulses, state), tick) in enumerate(zip(GOLDEN[design](stimulus), trace)):
        for p in pulses:
            expected.setdefault(p[0], []).append((t, p))
        for p in tick["pulses"]:
            seen.setdefault(p[0], []).append((t, tuple(p)))
        if state != tick["state"]:
            return {"kind": "WINDOW_STATE", "t": t}
    for port in sorted(set(expected) | set(seen)):
        lo, hi = windows.get(port, (0, 0))
        e, a = expected.get(port, []), seen.get(port, [])
        for (te, pe), (ta, pa) in zip(e, a):
            if pe != pa or not te + lo <= ta <= te + hi:
                return {"kind": "WINDOW_MISMATCH", "t": ta, "port": port}
        if len(e) != len(a):
            return {"kind": "WINDOW_COUNT", "port": port}
    return None


def check(design, stimulus, trace):
    for t, ((pulses, state), seen) in enumerate(zip(GOLDEN[design](stimulus), trace)):
        if sorted(pulses) != sorted(tuple(p) for p in seen["pulses"]) or state != seen["state"]:
            return {"kind": "CYCLE_MISMATCH", "t": t}
    return None
