"""Pulse-aware reference models, written from the interface contract (not from the RTL).

A *stimulus* is a list with one dict per tick. step(t, inp) consumes one tick of input,
schedules expected output events and records coverage bins. Coverage is derived only
from the stimulus and the model, so every verification approach is measured identically.
"""
from collections import deque
from .event_scheduler import EventScheduler

DRAIN = 16   # idle ticks appended to every test so all expected events can arrive


class Model:
    name = ""
    state_ports = ()    # level signals compared tick by tick (not pulses)

    def __init__(self):
        self.sched = EventScheduler()
        self.cov = set()
        self.state = []

    def run(self, stimulus):
        for t, inp in enumerate(stimulus):
            self.step(t, inp)
            self.state.append(self.snapshot())
        return self

    def snapshot(self):
        return {}


class PipelineModel(Model):
    """Contract: accepted pulse appears 5 ticks later; MIN_SEP=3; rejects flagged same tick."""
    name, LATENCY, MIN_SEP = "pulse_pipeline", 5, 3

    def __init__(self):
        super().__init__()
        self.last_acc = None
        self.last_off = None
        self.prev_gap = "first"
        self.rejects = 0
        self.inflight = deque()
        self.prev_dst = None

    def step(self, t, inp):
        while self.inflight and self.inflight[0] < t:
            self.inflight.popleft()
        if "in" not in inp:
            if self.last_off is not None and t - self.last_off == 9:
                self.cov.add("long_gap(missing)")
            return
        ident, dst = inp["in"]
        gap = None if self.last_off is None else t - self.last_off
        g = "first" if gap is None else str(min(gap, 7))
        self.cov.add(f"gap:{g}")
        self.cov.add(f"gap_pair:{self.prev_gap}>{g}")
        self.prev_gap, self.last_off = g, t
        since = None if self.last_acc is None else t - self.last_acc
        if since is None or since >= self.MIN_SEP:
            if since == self.MIN_SEP:
                self.cov.add(f"boundary:min_sep_exact:inflight{len(self.inflight)}")
            if self.rejects:
                self.cov.add(f"recovery_after_rejects:{min(self.rejects, 3)}")
            self.rejects = 0
            self.last_acc = t
            self.inflight.append(t + self.LATENCY)
            if self.prev_dst is not None:
                self.cov.add(f"order_dst:{self.prev_dst}>{dst}")
            self.prev_dst = dst
            self.sched.schedule("in", "out", (ident, dst), t + self.LATENCY)
        else:
            self.rejects += 1
            self.cov.add(f"collision:since{since}:inflight{len(self.inflight)}")
            self.sched.schedule("in", "rej", (), t)


class FifoModel(Model):
    """Contract: DEPTH=4, pop result/flags visible the same tick, no empty bypass."""
    name, DEPTH, state_ports = "pulse_fifo", 4, ("count",)

    def __init__(self):
        super().__init__()
        self.q = deque()
        self.prev_op = "idle"
        self.streak = 0
        self.filled = False
        self.pushes = 0

    def step(self, t, inp):
        push, pop = "push" in inp, "pop" in inp
        op = "both" if push and pop else "push" if push else "pop" if pop else "idle"
        n = len(self.q)
        self.cov.add(f"op_occ:{op}@{n}")
        self.streak = self.streak + 1 if op == self.prev_op else 1
        if n in (0, self.DEPTH):
            self.cov.add(f"seq_at_limit:{self.prev_op}>{op}@{n}")
            if op != "idle":
                self.cov.add(f"streak_at_limit:{op}x{min(self.streak, 3)}@{n}")
        self.prev_op = op
        if pop:
            if self.q:
                self.sched.schedule("fifo", "out", (self.q.popleft(),), t)
                if self.filled and not self.q:
                    self.cov.add("filled_then_drained")
                    self.filled = False
            else:
                self.sched.schedule("fifo", "unf", (), t)
        if push:
            if len(self.q) < self.DEPTH:
                self.q.append(inp["push"])
                self.cov.add(f"write_slot:{self.pushes % self.DEPTH}@{len(self.q)}")
                self.pushes += 1
                if len(self.q) == self.DEPTH:
                    self.filled = True
            else:
                self.sched.schedule("fifo", "ovf", (), t)

    def snapshot(self):
        return {"count": len(self.q)}


class ArbiterModel(Model):
    """Contract: round robin, request grantable from the next tick, grant spacing 2."""
    name, GAP = "pulse_arbiter", 2

    def __init__(self):
        super().__init__()
        self.pending = set()
        self.ptr = 0
        self.cool = 0
        self.last = "none"
        self.dropped = set()

    def step(self, t, inp):
        req = set(inp.get("req", ()))
        mask = sum(1 << i for i in req)
        self.cov.add(f"req_mask:{mask}")
        if req:
            self.cov.add(f"mask_after_winner:{mask}/{self.last}")
        win = None
        if self.cool == 0 and self.pending:
            win = next((self.ptr + k) % 4 for k in range(4) if (self.ptr + k) % 4 in self.pending)
            pm = sum(1 << i for i in self.pending)
            self.cov.add(f"arbitrate:pending{pm}:ptr{self.ptr}")
            self.sched.schedule("arb", "gnt", (win,), t)
        for i in sorted(req):
            if i in self.pending and i != win:
                self.cov.add(f"duplicate_request:ch{i}:pending{len(self.pending)}")
                self.sched.schedule("arb", "drop", (i,), t)
                self.dropped.add(i)
            elif i == win:
                self.cov.add(f"request_while_granted:ch{i}")
        if win is not None:
            self.pending.discard(win)
            if win in self.dropped:
                self.cov.add(f"recovery_after_drop:ch{win}")
                self.dropped.discard(win)
            self.ptr, self.cool, self.last = (win + 1) % 4, self.GAP - 1, win
        elif self.cool:
            self.cool -= 1
        self.pending |= req


MODELS = {m.name: m for m in (PipelineModel, FifoModel, ArbiterModel)}


def simulate(design, stimulus):
    return MODELS[design]().run(stimulus)
