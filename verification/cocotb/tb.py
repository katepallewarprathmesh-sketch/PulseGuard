"""cocotb testbench shared by BOTH approaches (same DUT, driver and sampling).

PG_JOB = JSON file {design, suites:{name:[tests]}, checkers:[...], minimize:{suite, path}|null}
Writes PG_OUT with first-failure index per (suite, checker), timings and minimization data.
"""
import json
import os
import time

import cocotb
from cocotb.triggers import Timer

from debug.trace_capture import capture
from debug.trace_minimizer import minimize, _atoms
from generator.scenario_generator import JITTERED, channels, family
from verification.scoreboards import cycle_exact, functional
from verification.temporal_monitors import pulse_monitor

CHECKERS = {"functional": functional.check, "cycle_exact": cycle_exact.check,
            "window": cycle_exact.check_window,
            "pulse": pulse_monitor.check}


def pins(design, inp):
    """{input port name: value} for one tick."""
    kind = family(design)
    if kind == "pipeline":
        i = inp.get("in")
        out = {"in_p": 1 if i else 0, "in_id": i[0] if i else 0, "in_dst": i[1] if i else 0}
    elif kind == "fifo":
        out = {"push_p": int("push" in inp), "push_data": inp.get("push", 0), "pop_p": int("pop" in inp)}
    else:
        out = {"req_p": sum(1 << i for i in inp.get("req", ()))}
    if design in JITTERED:
        out["jit"] = inp.get("jit", 0)
    return out


def sample(design, dut):
    u = lambda s: int(s.value)
    p, state = [], {}
    kind = family(design)
    if kind == "pipeline":
        if u(dut.out_p):
            p.append(["out", u(dut.out_id), u(dut.out_dst)])
        if u(dut.rej_p):
            p.append(["rej"])
    elif kind == "fifo":
        if u(dut.out_p):
            p.append(["out", u(dut.out_data)])
        if u(dut.ovf_p):
            p.append(["ovf"])
        if u(dut.unf_p):
            p.append(["unf"])
        state = {"count": u(dut.count)}
    else:
        g, d = u(dut.gnt_p), u(dut.drop_p)
        p += [["gnt", i] for i in range(channels(design)) if g >> i & 1]
        p += [["drop", i] for i in range(channels(design)) if d >> i & 1]
    return {"pulses": p, "state": state}


async def cycle(dut):
    await Timer(1, unit="ns")
    dut.clk.value = 1
    await Timer(1, unit="ns")          # registered outputs are now stable
    dut.clk.value = 0


async def execute(design, dut, stim):
    for n in pins(design, {}):
        getattr(dut, n).value = 0
    dut.rst.value = 1
    await cycle(dut)
    dut.rst.value = 0
    trace = []
    for inp in stim:
        for n, v in pins(design, inp).items():
            getattr(dut, n).value = v
        await cycle(dut)
        trace.append(sample(design, dut))
    return trace


@cocotb.test()
async def run_job(dut):
    with open(os.environ["PG_JOB"]) as fh:
        job = json.load(fh)
    design = job["design"]
    dut.clk.value = 0
    out = {"suites": {}, "minimized": None}
    for name, tests in job["suites"].items():
        first = {c: None for c in job["checkers"]}
        ticks = executed = 0
        fail_case = None
        t0 = time.perf_counter()
        for idx, test in enumerate(tests):
            trace = await execute(design, dut, test["stim"])
            executed += 1
            ticks += len(test["stim"])
            for c in job["checkers"]:
                if first[c] is None:
                    v = CHECKERS[c](design, test["stim"], trace)
                    if v:
                        first[c] = {"test": idx + 1, "seed": test["seed"], **v}
                        if c == "pulse" and fail_case is None:
                            fail_case = (test, v)
            if first and all(first.values()):   # no checkers = run everything
                break
        out["suites"][name] = {"first_failure": first, "executed": executed, "ticks": ticks,
                               "seconds": time.perf_counter() - t0}
        mz = job.get("minimize")
        if mz and name == mz["suite"] and fail_case:
            test, v = fail_case
            replays = 0

            async def fails(stim):
                nonlocal replays
                replays += 1
                got = pulse_monitor.check(design, stim, await execute(design, dut, stim))
                return bool(got) and got["kind"] == v["kind"]   # no failure slippage

            t1 = time.perf_counter()
            small = await minimize_async(test["stim"], fails)
            trace = await execute(design, dut, small)
            final = pulse_monitor.check(design, small, trace)
            out["minimized"] = {
                "kind": v["kind"], "pulses_before": len(_atoms(test["stim"])),
                "pulses_after": len(_atoms(small)), "ticks_before": len(test["stim"]),
                "ticks_after": len(small), "replays": replays,
                "reproduced": bool(final) and final["kind"] == v["kind"],
                "seconds": time.perf_counter() - t1, "stim": small}
            capture(mz["path"], design, test["seed"], small, trace, final,
                    mutant=mz["mutant"], original_length=len(test["stim"]))
    with open(os.environ["PG_OUT"], "w") as fh:
        json.dump(out, fh)


async def minimize_async(stim, fails):
    """Drive the synchronous ddmin from async code: replay it, answering one query at a time."""
    known = {}

    class Need(Exception):
        pass

    def oracle(s):
        k = json.dumps(s)
        if k not in known:
            raise Need(k)
        return known[k]

    while True:
        try:
            return minimize(stim, oracle)
        except Need as n:
            known[n.args[0]] = await fails(json.loads(n.args[0]))
