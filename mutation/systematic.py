"""Mechanical mutant generation: fixed operators applied at EVERY matching site of the RTL.
No mutant is hand-picked or removed for its result. Fixed before the first run."""
import re

from mutation.mutation_engine import ROOT

# (operator name, regex, replacement)
OPERATORS = [
    ("and_to_or",  r"&&", "||"),
    ("or_to_and",  r"\|\|", "&&"),
    ("eq_to_ne",   r"==", "!="),
    ("ne_to_eq",   r"!=", "=="),
    ("drop_not",   r"!(?!=)", ""),
    ("drop_inv",   r"~", ""),
    ("plus_minus", r"(?<=[\w\]\)] )\+(?= )", "-"),
    ("minus_plus", r"(?<=[\w\]\)] )-(?= )", "+"),
    ("bitand_or",  r"(?<![&])&(?![&])", "|"),
    ("bitor_and",  r"(?<![|])\|(?![|])", "&"),
    ("const_inc",  r"(?<=- )1\b(?!')|(?<=\+ )1\b(?!')", "2"),
    ("param_dec",  r"\((?:MIN_SEP|GAP) - 1\)", "(1'b0)"),
]
# plus two statement operators on every non-blocking assignment: stuck_zero, delay_extra


def body_span(src):
    """Mutate only executable code: after the port list, before the FORMAL block."""
    start = src.index(");", src.index("module ")) + 2
    return start, src.index("`ifdef FORMAL")


def generate(design, operators=None, prefix="S"):
    src = (ROOT / "rtl" / f"{design}.sv").read_text()
    lo, hi = body_span(src)
    masked = re.sub(r"//[^\n]*", lambda m: " " * len(m.group()), src)
    reset = [m.span() for m in re.finditer(r"if \(rst\) begin.*?end else begin", masked, re.S)]
    loops = [m.span() for m in re.finditer(r"for \([^)]*\)", masked)]
    skip = lambda i: any(a <= i < b for a, b in reset + loops)
    out = []
    tag = design.split("_", 1)[1]
    short = {"pipeline": "P", "fifo": "F", "arbiter": "A",
             "pipeline_jitter": "J", "fifo64": "F64-", "arbiter16": "A16-"}[tag]

    def add(op, a, b, new):
        line = src.count("\n", 0, a) + 1
        out.append({"id": f"{prefix}{short}{len(out)+1:03d}", "op": op, "line": line,
                    "src": src[:a] + new + src[b:]})

    for name, rx, rep in OPERATORS:
        for m in re.finditer(rx, masked):
            if lo <= m.start() < hi and not skip(m.start()):
                add(name, m.start(), m.end(), rep)
    for m in re.finditer(r"(?<![\w\]])(\w+)(\[\w+\])?\s*<=\s*([^;]+);", masked):
        if not (lo <= m.start() < hi) or skip(m.start()):
            continue
        lhs = m.group(1) + (m.group(2) or "")
        rhs = src[m.start(3):m.end(3)]
        add("stuck_zero", m.start(3), m.end(3), "'0")
        # one extra register on this assignment: a pure one-tick timing defect
        out.append({"id": f"{prefix}{short}{len(out)+1:03d}", "op": "delay_extra",
                    "line": src.count("\n", 0, m.start()) + 1, "src": _delayed(src, masked, m, lhs, rhs)})
    return out


def _delayed(src, masked, m, lhs, rhs):
    name, index = m.group(1), m.group(2)
    width = re.search(rf"logic\s*(\[[^\]]+\])?\s*(?:\w+\s*,\s*)*\b{name}\b", masked).group(1) or ""
    head, ref, shape = "", "dly_q", ""
    if index == "[i]":       # inside a for loop: one helper per element, same loop bounds
        head = [h.group() for h in re.finditer(r"for \([^)]*\)", masked[:m.start()])][-1] + " "
        ref, shape = "dly_q[i]", " [N]"
    helper = (f"\n    logic {width} dly_q{shape};\n"
              f"    always_ff @(posedge clk) {head}{ref} <= rst ? '0 : {rhs};\n")
    port_end = src.index(");", src.index("module ")) + 2
    body = src[:m.start()] + f"{lhs} <= {ref};" + src[m.end():]
    # helpers go just before the first always block, after all signal declarations
    at = re.search(r"\n\s*always", body[port_end:]).start() + port_end
    return body[:at] + helper + body[at:]


# ---------------------------------------------------------------------------------------------
# Second operator family (added later, fixed before its first run). Separate so that the ids and
# results of the first family stay unchanged.
def generate_extra(design):
    src = (ROOT / "rtl" / f"{design}.sv").read_text()
    lo, hi = body_span(src)
    masked = re.sub(r"//[^\n]*", lambda m: " " * len(m.group()), src)
    reset = [m.span() for m in re.finditer(r"if \(rst\) begin.*?end else begin", masked, re.S)]
    loops = [m.span() for m in re.finditer(r"for \([^)]*\)", masked)]
    live = lambda i: lo <= i < hi and not any(a <= i < b for a, b in reset + loops)
    out = []
    short = {"pipeline": "P", "fifo": "F", "arbiter": "A", "pipeline_jitter": "J",
             "fifo64": "F64-", "arbiter16": "A16-"}[design.split("_", 1)[1]]

    def add(op, a, b, new):
        out.append({"id": f"X{short}{len(out)+1:03d}", "op": op,
                    "line": src.count("\n", 0, a) + 1, "src": src[:a] + new + src[b:]})

    for m in re.finditer(r"(?<![\w\]])(\w+)(\[\w+\])?\s*<=\s*([^;]+);", masked):
        if not live(m.start()):
            continue
        lhs, rhs = m.group(1) + (m.group(2) or ""), src[m.start(3):m.end(3)]
        add("duplicate_hold", m.start(3), m.end(3), f"({rhs}) | {lhs}")     # pulse/bit sticks
        add("invert", m.start(3), m.end(3), f"~({rhs})")
    for m in re.finditer(r"\bif \(", masked):                               # negate a condition
        depth, i = 1, m.end()
        while depth:
            depth += {"(": 1, ")": -1}.get(masked[i], 0)
            i += 1
        cond = src[m.end():i - 1]
        if live(m.start()) and cond != "rst":
            add("negate_condition", m.end(), i - 1, f"!({cond})")
    for m in re.finditer(r"(\w+) && ", masked):                              # drop a conjunct
        if live(m.start()):
            add("drop_conjunct", m.start(), m.end(), "")
    for m in re.finditer(r"\[([rw]ptr)\]", masked):                          # address off by one
        if live(m.start()):
            add("index_off_by_one", m.start(1), m.end(1), f"{m.group(1)} + 1'b1")
    for m in re.finditer(r"(?:==|!=) (\d)'d(\d)", masked):                    # boundary constant
        if live(m.start()):
            add("boundary_const", m.start(2), m.end(2), str(int(m.group(2)) + 1))
    for m in re.finditer(r"(?:==|!=) (CW'\(DEPTH\))", masked):
        if live(m.start()):
            add("boundary_const", m.start(1), m.end(1), "CW'(DEPTH - 1)")
    return out
