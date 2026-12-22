"""Timestamped pulse events and a tick-ordered queue of expected events."""
from collections import defaultdict
from dataclasses import dataclass, asdict


@dataclass(frozen=True)
class PulseEvent:
    eid: int            # event identifier (order of creation)
    source: str
    dest: str           # output channel the event is observed on
    value: tuple        # logical payload
    t: int              # timestamp (tick)
    t_min: int = -1     # arrival window (expected events)
    t_max: int = -1
    valid: bool = True

    def to_dict(self):
        return asdict(self)


class EventScheduler:
    def __init__(self):
        self._due = defaultdict(list)
        self.events = []

    def schedule(self, source, dest, value, t, tol=0):
        ev = PulseEvent(len(self.events), source, dest, tuple(value), t, t - tol, t + tol)
        self.events.append(ev)
        self._due[t].append(ev)
        return ev

    def due(self, t):
        return self._due.pop(t, [])

    def pending(self):
        return sum(len(v) for v in self._due.values())
