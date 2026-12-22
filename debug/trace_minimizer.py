"""Delta debugging of failing stimuli. `still_fails(stim)` replays on the DUT."""


def _idle(n):
    return [{} for _ in range(n)]


def _atoms(stim):
    """Smallest removable units: single input pulses (arbiter: one channel each)."""
    out = []
    for t, inp in enumerate(stim):
        for port, val in inp.items():
            if port == "req":
                out += [(t, port, ch) for ch in val]
            else:
                out.append((t, port, val))
    return out


def _build(atoms, length):
    stim = _idle(length)
    for t, port, val in atoms:
        if port == "req":
            stim[t].setdefault("req", []).append(val)
        else:
            stim[t][port] = val
    return stim


def minimize(stim, still_fails, drain=16):
    """ddmin over input pulses, then squeeze out idle ticks.

    The last `drain` ticks are idle and are never removed: without them an expected pulse
    could be cut off and look "missing" even on a correct design."""
    core = len(stim) - drain
    assert core >= 0 and not any(stim[core:]), "stimulus must end with an idle drain"
    fails = lambda s: still_fails(s + _idle(drain))
    length = core
    atoms, n = _atoms(stim), 2
    while len(atoms) >= 2:
        size = max(1, len(atoms) // n)
        for start in range(0, len(atoms), size):
            trial = atoms[:start] + atoms[start + size:]
            if fails(_build(trial, length)):
                atoms, n = trial, max(n - 1, 2)
                break
        else:
            if size == 1:
                break
            n = min(n * 2, len(atoms))
    best = _build(atoms, length)
    t = 0
    while t < len(best):              # remove idle ticks while the failure persists
        if not best[t] and fails(best[:t] + best[t + 1:]):
            best = best[:t] + best[t + 1:]
        else:
            t += 1
    return best + _idle(drain)
