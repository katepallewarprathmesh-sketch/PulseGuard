"""Formal equivalence screen: is a mutant observably different from the golden RTL?

FAIL of the miter = a reachable difference exists (non-equivalent).
PASS of induction = provably equivalent (excluded from the mutation score).
Payload outputs are compared only when their pulse is present.
"""
import re
import subprocess
from pathlib import Path

from benchmarks.cache import cached, tool_version

PORTS = {
    "pulse_pipeline": ([("in_p", 1), ("in_id", 4), ("in_dst", 2)],
                       [("out_p", 1, None), ("out_id", 4, "out_p"), ("out_dst", 2, "out_p"), ("rej_p", 1, None)]),
    "pulse_fifo": ([("push_p", 1), ("push_data", 4), ("pop_p", 1)],
                   [("out_p", 1, None), ("out_data", 4, "out_p"), ("ovf_p", 1, None), ("unf_p", 1, None), ("count", 3, None)]),
    "pulse_arbiter": ([("req_p", 4)], [("gnt_p", 4, None), ("drop_p", 4, None)]),
}


def miter(design):
    ins, outs = PORTS[design]
    decl = "".join(f"    input logic [{w-1}:0] {n},\n" for n, w in ins)
    wires = "".join(f"    logic [{w-1}:0] g_{n}, m_{n};\n" for n, w, _ in outs)
    conn = lambda p: ", ".join([".clk(clk)", ".rst(rst)"] + [f".{n}({n})" for n, _ in ins]
                               + [f".{n}({p}_{n})" for n, _, _ in outs])
    checks = "".join(
        f"        {'if (g_' + q + ') ' if q else ''}assert (g_{n} == m_{n});\n" for n, _, q in outs)
    return f"""module miter (
    input logic clk,
{decl}    input logic rst
);
    logic f_past = 1'b0;
    always_ff @(posedge clk) f_past <= 1'b1;
    always_comb assume (rst == !f_past);
{wires}    golden u_g ({conn('g')});
    mutant u_m ({conn('m')});
    always @(posedge clk) if (f_past && !rst) begin
{checks}    end
endmodule
"""


def screen(design, golden, mutant, work, depth=30):
    """Cached verdict: same sources, miter, engines and tools give the same answer."""
    key = [design, Path(golden).read_bytes(), Path(mutant).read_bytes(), miter(design), depth,
           Path(__file__).read_bytes(), tool_version("yosys", "-V"), tool_version("sby", "--version")]
    return cached("equivalence", key, lambda: _screen(design, golden, mutant, work, depth))


def _screen(design, golden, mutant, work, depth):
    work = Path(work).resolve()
    work.mkdir(parents=True, exist_ok=True)
    for name, path in (("golden", golden), ("mutant", mutant)):
        src = Path(path).read_text()
        (work / f"{name}.sv").write_text(re.sub(rf"\bmodule\s+{design}\b", f"module {name}", src))
    (work / "miter.sv").write_text(miter(design))
    for mode, d in (("bmc", depth), ("prove", 20)):
        (work / f"{mode}.sby").write_text(
            f"[options]\nmode {mode}\ndepth {d}\n[engines]\nsmtbmc yices\n[script]\n"
            "read_verilog -sv golden.sv mutant.sv\nread_verilog -sv -formal miter.sv\nprep -top miter -flatten\n"
            f"[files]\n{work}/golden.sv\n{work}/mutant.sv\n{work}/miter.sv\n")
        p = subprocess.run(["sby", "-f", "-d", str(work / mode), str(work / f"{mode}.sby")],
                           capture_output=True, text=True)
        if mode == "bmc":
            if "DONE (FAIL" in p.stdout:
                return "non_equivalent"
            if p.returncode:
                raise RuntimeError(p.stdout[-2000:])
        else:
            if p.returncode == 0:
                return "equivalent"
            return "equivalent" if _register_matching(work) else "unknown"


def _register_matching(work):
    """Second engine: Yosys equiv_induct, which pairs same-named registers of both designs."""
    script = ("read_verilog -sv golden.sv mutant.sv; proc; memory -nomap; memory_map; opt_clean; "
              "equiv_make golden mutant eq; hierarchy -top eq; equiv_simple -seq 5; "
              "equiv_induct -seq 10; equiv_status -assert")
    return subprocess.run(["yosys", "-q", "-p", script], cwd=work, capture_output=True).returncode == 0
