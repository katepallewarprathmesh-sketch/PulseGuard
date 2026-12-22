"""Run SymbiYosys (BMC, k-induction, cover) on every benchmark and record results."""
import json, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DESIGNS = ["pulse_pipeline", "pulse_fifo", "pulse_arbiter"]
DEPTH = {"bmc": 30, "prove": 20, "cover": 40}


def sby_config(design, mode, rtl, props=None):
    props = props or f"{ROOT}/formal/properties/{design}_props.svh"
    return f"""[options]
mode {mode}
depth {DEPTH[mode]}

[engines]
smtbmc {'yices' if shutil.which('yices-smt2') else 'z3'}

[script]
read_verilog -sv -formal -I. {design}.sv
prep -top {design}

[files]
{rtl}
{props}
"""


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
    return {"design": design, "mode": mode, "status": status, "depth": DEPTH[mode],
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
