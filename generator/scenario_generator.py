"""Stimulus generation. A test is a list of per-tick input dicts (+ idle drain)."""
import functools
import random
from models.pulse_reference import DRAIN

LENGTH = 40
DESIGNS = ("pulse_pipeline", "pulse_fifo", "pulse_arbiter")
EXTENDED = ("pulse_pipeline_jitter", "pulse_fifo64", "pulse_arbiter16")
ADDED = ("pulse_fifo_jitter", "pulse_arbiter_jitter")
ALL_DESIGNS = DESIGNS + EXTENDED + ADDED
LENGTHS = {"pulse_fifo64": 240, "pulse_arbiter16": 80}


def channels(design):
    return 16 if design == "pulse_arbiter16" else 4


JITTERED = ("pulse_pipeline_jitter", "pulse_fifo_jitter", "pulse_arbiter_jitter")


@functools.lru_cache(maxsize=None)
def family(design):
    return design.split("_")[1].rstrip("0123456789")      # pipeline | fifo | arbiter


def _finish(design, ticks):
    """Assign rolling payload ids so ordering errors are observable, then add drain."""
    n, kind = 0, family(design)
    if kind == "pipeline":
        for inp in ticks:
            if "in" in inp:
                inp["in"] = [n % 16, inp["in"]]
                n += 1
    elif kind == "fifo":
        modulus = 256 if design == "pulse_fifo64" else 16
        for inp in ticks:
            if "push" in inp:
                inp["push"] = n % modulus
                n += 1
    return ticks + [{} for _ in range(DRAIN)]


def random_test(design, seed, length=None, profile=(0.5, 0.5)):
    """profile = (input density a, density b). The baseline always uses its default."""
    r = random.Random(seed)
    rnd = r.random
    length = length or LENGTHS.get(design, LENGTH)
    n = channels(design)
    a, b = profile
    kind, jittered = family(design), design in JITTERED
    jit = random.Random(seed ^ 0x5A17) if jittered else None   # separate stream: other inputs unchanged
    ticks = []
    for _ in range(length):
        inp = {}
        if kind == "pipeline":
            if rnd() < a:
                inp["in"] = r.randrange(4)
        elif kind == "fifo":
            if rnd() < a:
                inp["push"] = 0
            if rnd() < b:
                inp["pop"] = 1
        else:
            p = a * b * 4 / n                                       # default p=1/n
            req = [i for i in range(n) if rnd() < p]
            if req:
                inp["req"] = req
        if jittered:
            inp["jit"] = jit.randrange(4 if design in ADDED else 3)
        ticks.append(inp)
    return _finish(design, ticks)


def phased_test(design, seed, length=None):
    """Scenario used by PulseGuard: piecewise-constant densities (bursts, gaps, fill, drain)."""
    r = random.Random(seed)
    length = length or LENGTHS.get(design, LENGTH)
    scale = max(1, length // LENGTH)            # longer tests use longer phases
    ticks, i = [], 0
    while len(ticks) < length:
        seg = r.randint(3, 12) * scale
        prof = (r.choice([0.05, 0.3, 0.6, 1.0]), r.choice([0.05, 0.3, 0.6, 1.0]))
        ticks += random_test(design, seed * 31 + i, seg, prof)[:seg]
        i += 1
    ticks = [dict(x) for x in ticks[:length]]
    for inp in ticks:                       # strip ids, _finish reassigns them
        if family(design) == "pipeline" and "in" in inp:
            inp["in"] = inp["in"][1]
    return _finish(design, ticks)


def directed_tests(design):
    tests = _directed(design)
    if design in JITTERED:                   # fixed pattern over all three delays
        for test in tests:
            for i, inp in enumerate(test):
                inp["jit"] = (i // 3) % 3
    return tests


def _directed(design):
    def t(spec, n=None):
        return _finish(design, [spec(i) for i in range(n or LENGTHS.get(design, LENGTH))])
    if design == "pulse_fifo64":          # both approaches get explicit fill/drain tests
        return [t(lambda i: {"push": 0} if i < 70 else {"pop": 1} if 80 <= i < 150 else {}),
                t(lambda i: {"push": 0} if i < 64 else {"push": 0, "pop": 1} if i < 150 else {"pop": 1}),
                t(lambda i: {"push": 0, "pop": 1}),
                t(lambda i: {"push": 0} if i % 2 == 0 else {"pop": 1})]
    if design == "pulse_arbiter16":
        every = list(range(16))
        return [t(lambda i: {"req": [i // 3]} if i % 3 == 0 and i < 48 else {}),
                t(lambda i: {"req": every} if i == 0 else {}),
                t(lambda i: {"req": every}),
                t(lambda i: {"req": [15]} if i < 8 else {"req": [0, 15]} if i < 16 else {})]
    if family(design) == "pipeline":
        tests = [t(lambda i: {"in": i % 4} if i == 0 else {}),           # single pulse
                t(lambda i: {"in": i % 4} if i % 6 == 0 else {}),       # sparse stream
                t(lambda i: {"in": 1} if i % 3 == 0 else {}),           # exact min separation
                t(lambda i: {"in": 2} if i % 2 == 0 else {}),           # too close
                t(lambda i: {"in": 3})]                                 # saturation
        return tests
    if family(design) == "fifo":           # fifo64 returned above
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
