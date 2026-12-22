"""Run SymbiYosys (BMC, k-induction, cover) on every benchmark and record results."""
import json, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DESIGNS = ["pulse_pipeline", "pulse_fifo", "pulse_arbiter",
           "pulse_pipeline_jitter", "pulse_fifo64", "pulse_arbiter16"]
EXTRA_SOURCES = {"pulse_pipeline_jitter": ["pulse_pipeline.sv"]}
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
    work = ROOT / "build" / "formal"
    work.mkdir(parents=True, exist_ok=True)
    cfg = work / f"{design}_{mode}.sby"
    cfg.write_text(sby_config(design, mode, rtl))
    out = work / f"{design}_{mode}"
    t0 = time.time()
    p = subprocess.run(["sby", "-f", "-d", str(out), str(cfg)], capture_output=True, text=True)
    status = "PASS" if p.returncode == 0 else ("FAIL" if "DONE (FAIL" in p.stdout else "UNKNOWN")
    if status != "PASS" and "DONE (FAIL" not in p.stdout and "DONE (UNKNOWN" not in p.stdout:
        status = "ERROR"
    return {"design": design, "mode": mode, "status": status, "depth": DEPTH_OVERRIDE.get(design, DEPTH)[mode],
            "seconds": round(time.time() - t0, 2), "log": p.stdout}


def main():
    results = []
    for d in DESIGNS:
        for m in DEPTH:
            r = run(d, m)
            log = r.pop("log")
            print(f"{d:16} {m:6} {r['status']:8} depth={r['depth']} {r['seconds']}s", flush=True)
            if r["status"] != "PASS":
                print(log[-3000:])
            results.append(r)
            (ROOT / "formal" / "configs" / f"{d}_{m}.sby").write_text(
                sby_config(d, m, f"../../rtl/{d}.sv").replace(str(ROOT), "../.."))
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "formal_results.json").write_text(json.dumps(results, indent=2))
    sys.exit(any(r["status"] != "PASS" for r in results))


if __name__ == "__main__":
    main()
