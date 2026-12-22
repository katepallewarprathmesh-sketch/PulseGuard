"""PulseGuard checker: every expected event must arrive once, on its channel, in order,
inside its arrival window. Returns the FIRST violation, classified."""
from models.pulse_reference import simulate


LATE = 4    # ticks to look ahead when telling "late" from "missing"


def check(design, stimulus, trace):
    model = simulate(design, stimulus)
    open_ev = {}                                   # channel -> expected, not yet matched
    for ev in model.sched.events:
        open_ev.setdefault(ev.dest, []).append(ev)
    done = {}                                      # channel -> values already consumed

    def fail(kind, t, **kw):
        return {"kind": kind, "t": t, **kw}

    for t, tick in enumerate(trace):
        seen = set()
        for port, *val in tick["pulses"]:
            val = tuple(val)
            if port == "gnt" and port in seen:
                return fail("ILLEGAL_SIMULTANEOUS", t, port=port)
            seen.add(port)
            queue = open_ev.get(port, [])
            hit = next((e for e in queue if e.value == val and e.t_min <= t <= e.t_max), None)
            if hit:
                if hit is not queue[0]:
                    return fail("ORDER", t, port=port)
                queue.pop(0)
                done.setdefault(port, []).append((t, val))
                continue
            if any(e.value == val for e in queue):
                return fail("TIMING_WINDOW", t, port=port)
            if queue and queue[0].t_min <= t <= queue[0].t_max:
                return fail("PROPAGATION", t, port=port)    # wrong payload / destination
            if any(v == val for _, v in done.get(port, [])):
                return fail("DUPLICATE", t, port=port)
            return fail("SPURIOUS", t, port=port)
        for port, queue in open_ev.items():
            if queue and queue[0].t_max <= t:
                # deadline passed: late (shows up shortly after) or really lost?
                late = any([port, *queue[0].value] in later["pulses"]
                           for later in trace[t + 1:t + 1 + LATE])
                return fail("TIMING_WINDOW" if late else "MISSING", t, port=port)
        if t < len(model.state) and tick["state"] != model.state[t]:
            return fail("STATE", t, got=tick["state"], expected=model.state[t])
    for port, queue in open_ev.items():
        if queue:
            return fail("MISSING", len(trace), port=port)
    return None
