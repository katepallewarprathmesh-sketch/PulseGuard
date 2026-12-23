"""Run SymbiYosys (BMC, k-induction, cover) on every benchmark and record results."""
import argparse, json, os, shutil, subprocess, sys, time
from pathlib import Path

from benchmarks.cache import cached, tool_version
from benchmarks.parallel import default_jobs, pmap

ROOT = Path(__file__).resolve().parent.parent
DESIGNS = ["pulse_pipeline", "pulse_fifo", "pulse_arbiter",
           "pulse_pipeline_jitter", "pulse_fifo64", "pulse_arbiter16",
           "pulse_fifo_jitter", "pulse_arbiter_jitter"]
EXTRA_SOURCES = {"pulse_pipeline_jitter": ["pulse_pipeline.sv"],
                 "pulse_fifo_jitter": ["pulse_fifo.sv", "pulse_jitter.sv"],
                 "pulse_arbiter_jitter": ["pulse_arbiter.sv", "pulse_jitter.sv"]}
DEPTH = {"bmc": 30, "prove": 20, "cover": 40}
# The 64-entry memory makes deep unrolling expensive. k-induction is unbounded at any depth;
# only the bounded (bmc) run is correspondingly shallow for this design.
DEPTH_OVERRIDE = {"pulse_fifo64": {"bmc": 5, "prove": 4, "cover": 8}}


def sby_config(design, mode, rtl, props=None):
    props = props or f"{ROOT}/formal/properties/{design}_props.svh"
    deps = "".join(f"read_verilog -sv {n}\n" for n in EXTRA_SOURCES.get(design, []))
    extra = "".join(f"{Path(rtl).parent if str(rtl).startswith('..') else ROOT / 'rtl'}/{n}\n"
                    for n in EXTRA_SOURCES.get(design, []))
    return f"""[options]
mode {mode}
depth {DEPTH_OVERRIDE.get(design, DEPTH)[mode]}

[engines]
smtbmc {'yices' if shutil.which('yices-smt2') else 'z3'}

[script]
{deps}read_verilog -sv -formal -I. {design}.sv
prep -top {design}

[files]
{rtl}
{props}
{extra}"""


def run(design, mode, rtl=None):
    rtl = rtl or ROOT / "rtl" / f"{design}.sv"
    work = ROOT / "build" / "formal" / str(os.getpid())
    work.mkdir(parents=True, exist_ok=True)
    cfg = work / f"{design}_{mode}.sby"
    cfg.write_text(sby_config(design, mode, rtl))
    text = cfg.read_text()
    files = [Path(f) for f in text.split("[files]\n")[1].split()]
    key = [text.split("[files]")[0], *[f.name for f in files], *[f.read_bytes() for f in files],
           tool_version("yosys", "-V"), tool_version("sby", "--version"),
           Path(__file__).read_bytes()]     # a changed pass/fail rule must not reuse old verdicts
    return cached("formal", key, lambda: _execute(design, mode, cfg, work / f"{design}_{mode}"))


def _execute(design, mode, cfg, out):
    t0 = time.time()
    p = subprocess.run(["sby", "-f", "-d", str(out), str(cfg)], capture_output=True, text=True)
    status = "PASS" if p.returncode == 0 else ("FAIL" if "DONE (FAIL" in p.stdout else "UNKNOWN")
    if status != "PASS" and "DONE (FAIL" not in p.stdout and "DONE (UNKNOWN" not in p.stdout:
        status = "ERROR"
    # A property that names a signal which does not resolve checks a free wire and can pass vacuously.
    if "implicitly declared" in p.stdout or "is used but has no driver" in p.stdout:
        status = "ERROR"
    return {"design": design, "mode": mode, "status": status, "depth": DEPTH_OVERRIDE.get(design, DEPTH)[mode],
            "seconds": round(time.time() - t0, 2), "log": p.stdout}


def _job(item):
    return run(*item)


def main():
    """All proofs run in parallel. --design X proves one design (CI matrix); --merge combines."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--design", choices=DESIGNS)
    ap.add_argument("--merge", action="store_true")
    ap.add_argument("--jobs", type=int, default=default_jobs())
    a = ap.parse_args()
    shards = ROOT / "reports" / "shards"
    if a.merge:
        results = [r for d in DESIGNS for r in json.loads((shards / f"formal-{d}.json").read_text())]
    else:
        items = [(d, m) for d in ([a.design] if a.design else DESIGNS) for m in DEPTH]
        results = []
        for r in pmap(_job, items, a.jobs):
            log = r.pop("log")
            print(f"{r['design']:22} {r['mode']:6} {r['status']:8} depth={r['depth']} {r['seconds']}s", flush=True)
            if r["status"] != "PASS":
                print(log[-3000:])
            results.append(r)
    shards.mkdir(parents=True, exist_ok=True)
    if a.design:
        (shards / f"formal-{a.design}.json").write_text(json.dumps(results, indent=2))
    else:
        for r in results:
            d, m = r["design"], r["mode"]
            (ROOT / "formal" / "configs" / f"{d}_{m}.sby").write_text(
                sby_config(d, m, f"../../rtl/{d}.sv").replace(str(ROOT), "../.."))
        (ROOT / "reports" / "formal_results.json").write_text(json.dumps(results, indent=2))
    sys.exit(any(r["status"] != "PASS" for r in results))


if __name__ == "__main__":
    main()
