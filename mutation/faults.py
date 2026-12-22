"""Interface-level fault injection: intermittent, state-dependent and data-path defects that
the source-level operators cannot express. The DUT is renamed and wrapped; exactly one output
is corrupted. Applied mechanically to every output of every design.
"""
from generator.scenario_generator import JITTERED, channels, family
from mutation.mutation_engine import ROOT

INPUTS = {"pipeline": [("in_p", 1), ("in_id", 4), ("in_dst", 2)],
          "fifo": [("push_p", 1), ("push_data", 4), ("pop_p", 1)],
          "arbiter": [("req_p", 4)]}


def ports(design):
    """(inputs, outputs) as [(name, width)]; outputs carry a kind: pulse | data:<qualifier> | level."""
    kind = family(design)
    inputs = list(INPUTS[kind])
    if design == "pulse_fifo64":
        inputs[1] = ("push_data", 8)
    if kind == "arbiter":
        inputs = [("req_p", channels(design))]
    if design in JITTERED:
        inputs.append(("jit", 2))
    if kind == "pipeline":
        outputs = [("out_p", 1, "pulse"), ("out_id", 4, "data:out_p"), ("out_dst", 2, "data:out_p"), ("rej_p", 1, "pulse")]
    elif kind == "fifo":
        big = design == "pulse_fifo64"
        outputs = [("out_p", 1, "pulse"), ("out_data", 8 if big else 4, "data:out_p"),
                   ("ovf_p", 1, "pulse"), ("unf_p", 1, "pulse"), ("count", 7 if big else 3, "level")]
    else:
        n = channels(design)
        outputs = [("gnt_p", n, "pulse"), ("drop_p", n, "pulse")]
    return inputs, outputs


def catalogue(design):
    """[(defect class, signal)] for this design. Triggers that are structurally impossible
    (back-to-back on a signal with a guaranteed gap) are not generated."""
    out = []
    for name, width, kind in ports(design)[1]:
        if kind == "pulse":
            classes = ["lost_first", "lost_periodic", "lost_rare", "duplicate_echo", "late_periodic"]
            if name in ("rej_p", "ovf_p", "unf_p", "drop_p") or (name == "out_p" and family(design) == "fifo"):
                classes.append("lost_back_to_back")
            if width > 1:
                classes += ["misrouted_channel", "stuck_channel"]
        elif kind.startswith("data"):
            classes = ["bit_swap", "stale_data", "corrupt_rare"]
        else:
            classes = ["level_lag", "level_saturation"]
        out += [(c, name) for c in classes]
    return out


def _body(design, cls, sig, width, kind):
    """SystemVerilog producing `sig` from the golden `x_sig`."""
    W, x = width, f"x_{sig}"
    late = 3 if design in JITTERED and sig in ("out_p", "gnt_p") else 1   # outside the window
    ev = f"({x} != '0)"
    head = f"""    int unsigned n;                       // events seen so far since reset
    always_ff @(posedge clk) n <= rst ? 0 : n + 32'({ev});
"""
    delay = lambda k, src: f"""    logic [{W-1}:0] d [{k}];
    always_ff @(posedge clk)
        for (int i = 0; i < {k}; i++) d[i] <= rst ? '0 : (i == 0 ? {src} : d[i-1]);
"""
    if cls == "lost_first":
        return head + f"    assign {sig} = (n == 0) ? '0 : {x};\n"
    if cls == "lost_periodic":
        return head + f"    assign {sig} = (n % 4 == 3) ? '0 : {x};\n"
    if cls == "lost_rare":
        return head + f"    assign {sig} = (n % 16 == 15) ? '0 : {x};\n"
    if cls == "lost_back_to_back":
        return f"""    logic prev;
    always_ff @(posedge clk) prev <= !rst && {ev};
    assign {sig} = prev ? '0 : {x};
"""
    if cls == "duplicate_echo":
        return head + delay(2, f"(n % 3 == 2) ? {x} : '0") + f"    assign {sig} = {x} | d[1];\n"
    if cls == "late_periodic":
        return head + delay(late, f"(n % 4 == 1) ? {x} : '0") + \
            f"    assign {sig} = ((n % 4 == 1) ? '0 : {x}) | d[{late-1}];\n"
    if cls == "misrouted_channel":
        return head + f"    assign {sig} = (n % 4 == 2) ? {{{x}[{W-2}:0], {x}[{W-1}]}} : {x};\n"
    if cls == "stuck_channel":
        return f"    assign {sig} = {x} & ~{W}'(1);\n"
    if cls == "bit_swap":
        swapped = f"{{{x}[{W-1}:2], {x}[0], {x}[1]}}" if W > 2 else f"{{{x}[0], {x}[1]}}"
        return f"    assign {sig} = {swapped};\n"
    q = kind.split(":")[1] if ":" in kind else None
    if cls == "stale_data":          # every third delivery repeats the previous payload
        return f"""    int unsigned n;
    logic [{W-1}:0] last;
    always_ff @(posedge clk) begin
        n    <= rst ? 0 : n + 32'(x_{q});
        last <= rst ? '0 : x_{q} ? {x} : last;
    end
    assign {sig} = (n % 3 == 2) ? last : {x};
"""
    if cls == "corrupt_rare":
        return f"""    int unsigned n;
    always_ff @(posedge clk) n <= rst ? 0 : n + 32'(x_{q});
    assign {sig} = (n % 8 == 7) ? ({x} ^ {W}'(1)) : {x};
"""
    if cls == "level_lag":
        return delay(1, x) + f"""    int unsigned t;
    always_ff @(posedge clk) t <= rst ? 0 : t + 1;
    assign {sig} = (t % 8 == 7) ? d[0] : {x};
"""
    depth = 64 if design == "pulse_fifo64" else 4                 # level_saturation
    return f"    assign {sig} = ({x} == {W}'({depth})) ? {W}'({depth - 1}) : {x};\n"


def wrapper(design, cls, sig):
    inputs, outputs = ports(design)
    width = lambda w: f"[{w-1}:0] " if w > 1 else ""
    decl = ["input logic clk", "input logic rst"] + [f"input logic {width(w)}{n}" for n, w in inputs] \
        + [f"output logic {width(w)}{n}" for n, w, _ in outputs]
    nets = "".join(f"    logic {width(w)}x_{n};\n" for n, w, _ in outputs)
    conn = ", ".join([".clk(clk)", ".rst(rst)"] + [f".{n}({n})" for n, _ in inputs]
                     + [f".{n}(x_{n})" for n, _, _ in outputs])
    body = ""
    for n, w, kind in outputs:
        body += _body(design, cls, n, w, kind) if n == sig else f"    assign {n} = x_{n};\n"
    return (f"module {design} (\n    " + ",\n    ".join(decl) + "\n);\n" + nets
            + f"    {design}_dut u_dut ({conn});\n" + body + "endmodule\n")


def fault_mutants(design):
    """[{id, design, op (= class:signal), src (wrapper), dut (renamed design source)}]"""
    top = (ROOT / "rtl" / f"{design}.sv").read_text()
    dut = top.replace(f"module {design} ", f"module {design}_dut ").replace(
        f"module {design}(", f"module {design}_dut(")
    assert dut != top, design
    short = design.replace("pulse_", "")
    return [{"id": f"I-{short}-{i:02d}", "design": design, "op": f"{cls}:{sig}",
             "src": wrapper(design, cls, sig), "dut": dut}
            for i, (cls, sig) in enumerate(catalogue(design), 1)]
