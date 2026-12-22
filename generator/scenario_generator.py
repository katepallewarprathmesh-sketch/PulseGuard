"""Stimulus generation. A test is a list of per-tick input dicts (+ idle drain)."""
import random
from models.pulse_reference import DRAIN

LENGTH = 40
DESIGNS = ("pulse_pipeline", "pulse_fifo", "pulse_arbiter")


def _finish(design, ticks):
    """Assign rolling payload ids so ordering errors are observable, then add drain."""
    n = 0
    for inp in ticks:
        if design == "pulse_pipeline" and "in" in inp:
            inp["in"] = [n % 16, inp["in"]]
            n += 1
        if design == "pulse_fifo" and "push" in inp:
            inp["push"] = n % 16
            n += 1
    return ticks + [{} for _ in range(DRAIN)]


def random_test(design, seed, length=LENGTH, profile=(0.5, 0.5)):
    """profile = (input density a, density b). The baseline always uses its default."""
    r = random.Random(seed)
    a, b = profile
    ticks = []
    for _ in range(length):
        inp = {}
        if design == "pulse_pipeline":
            if r.random() < a:
                inp["in"] = r.randrange(4)
        elif design == "pulse_fifo":
            if r.random() < a:
                inp["push"] = 0
            if r.random() < b:
                inp["pop"] = 1
        else:
            req = [i for i in range(4) if r.random() < a * b]      # default p=0.25
            if req:
                inp["req"] = req
        ticks.append(inp)
    return _finish(design, ticks)


def phased_test(design, seed, length=LENGTH):
    """Scenario used by PulseGuard: piecewise-constant densities (bursts, gaps, fill, drain)."""
    r = random.Random(seed)
    ticks, i = [], 0
    while len(ticks) < length:
        seg = r.randint(3, 12)
        prof = (r.choice([0.05, 0.3, 0.6, 1.0]), r.choice([0.05, 0.3, 0.6, 1.0]))
        ticks += random_test(design, seed * 31 + i, seg, prof)[:seg]
        i += 1
    ticks = [dict(x) for x in ticks[:length]]
    for inp in ticks:                       # strip ids, _finish reassigns them
        if design == "pulse_pipeline" and "in" in inp:
            inp["in"] = inp["in"][1]
    return _finish(design, ticks)


def directed_tests(design):
    def t(spec, n=LENGTH):
        return _finish(design, [spec(i) for i in range(n)])
    if design == "pulse_pipeline":
        return [t(lambda i: {"in": i % 4} if i == 0 else {}),           # single pulse
                t(lambda i: {"in": i % 4} if i % 6 == 0 else {}),       # sparse stream
                t(lambda i: {"in": 1} if i % 3 == 0 else {}),           # exact min separation
                t(lambda i: {"in": 2} if i % 2 == 0 else {}),           # too close
                t(lambda i: {"in": 3})]                                 # saturation
    if design == "pulse_fifo":
        return [t(lambda i: {"push": 0} if i < 4 else {"pop": 1} if 8 <= i < 12 else {}),
                t(lambda i: {"push": 0} if i < 6 else {"pop": 1} if 8 <= i < 14 else {}),  # ovf/unf
                t(lambda i: {"push": 0, "pop": 1}),                                        # simultaneous
                t(lambda i: {"push": 0} if i < 4 else {"push": 0, "pop": 1} if i < 10 else {}),
                t(lambda i: {"push": 0} if i % 2 == 0 else {"pop": 1})]
    return [t(lambda i: {"req": [i // 4]} if i % 4 == 0 and i < 16 else {}),   # one at a time
            t(lambda i: {"req": [0, 1, 2, 3]} if i == 0 else {}),             # collision
            t(lambda i: {"req": [0, 1, 2, 3]}),                               # saturation
            t(lambda i: {"req": [0]} if i < 8 else {}),                       # duplicates
            t(lambda i: {"req": [1, 3]} if i % 4 == 0 else {})]
