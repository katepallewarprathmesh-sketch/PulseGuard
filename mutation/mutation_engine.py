"""Source-level mutation operators (spec section 3.3 classes).

Each mutant is one exact text substitution; apply() refuses ambiguous matches.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

REMOVE, DUP, ORDER, ARB, TIMING, DEST = (
    "remove_pulse", "duplicate_pulse", "swap_order", "arbitration", "timing", "corrupt_dest")

MUTANTS = {
    "pulse_pipeline": [
        ("P01", TIMING, "cool <= 3'(MIN_SEP - 1)", "cool <= 3'(MIN_SEP - 2)"),
        ("P02", TIMING, "cool <= 3'(MIN_SEP - 1)", "cool <= 3'(MIN_SEP)"),
        ("P03", TIMING, "assign out_p   = v[N-1];\n    assign out_id  = id[N-1];\n    assign out_dst = dst[N-1];",
                        "assign out_p   = v[N-2];\n    assign out_id  = id[N-2];\n    assign out_dst = dst[N-2];"),
        ("P04", TIMING, "else if (cool != 3'd0) cool", "else if (cool != 3'd0 && v[1] == 1'b0) cool"),
        ("P05", REMOVE, "v[i]   <= v[i-1];", "v[i]   <= v[i-1] && !(i == 3 && v[1] == 1'b0 && v[5]);"),
        ("P06", REMOVE, "rej_p <= in_p && !accept;", "rej_p <= in_p && !accept && !rej_p;"),
        ("P07", DUP,    "v[0]   <= accept;", "v[0]   <= accept || (v[0] && cool == 3'd2 && !in_p);"),
        ("P08", DUP,    "rej_p <= in_p && !accept;", "rej_p <= (in_p && !accept) || (rej_p && cool != 3'd0);"),
        ("P09", DEST,   "dst[i] <= dst[i-1];", "dst[i] <= (i == 2 && v[5]) ? (dst[i-1] ^ 2'b01) : dst[i-1];"),
        ("P10", DEST,   "id[i]  <= id[i-1];", "id[i]  <= (i == 4 && v[1]) ? id[i] : id[i-1];"),
        ("P11", TIMING, "if (accept)            cool", "if (in_p)              cool"),
        ("P12", ORDER,  "assign out_id  = id[N-1];", "assign out_id  = (v[N-1] && v[N-4]) ? id[N-4] : id[N-1];"),
        ("P13", REMOVE, "assign accept = in_p && (cool == 3'd0);", "assign accept = in_p && (cool == 3'd0) && !(v[2] && v[5]);"),
    ],
    "pulse_fifo": [
        ("F01", TIMING, "out_p <= do_pop;", "out_p <= out_p ? 1'b0 : do_pop;"),
        ("F02", REMOVE, "assign do_push = push_p && ((count != 3'(DEPTH)) || do_pop);",
                        "assign do_push = push_p && (count != 3'(DEPTH));"),
        ("F03", REMOVE, "ovf_p <= push_p && !do_push;", "ovf_p <= push_p && !do_push && !ovf_p;"),
        ("F04", DUP,    "rptr     <= rptr + 1'b1;", "rptr     <= (count == 3'(DEPTH) && push_p) ? rptr : rptr + 1'b1;"),
        ("F05", DUP,    "unf_p <= pop_p && !do_pop;", "unf_p <= (pop_p && !do_pop) || (unf_p && !push_p && count == 3'd0);"),
        ("F06", ORDER,  "out_data <= mem[rptr];", "out_data <= (count == 3'(DEPTH)) ? mem[rptr + 1'b1] : mem[rptr];"),
        ("F07", ORDER,  "wptr      <= wptr + 1'b1;", "wptr      <= (do_pop && count == 3'd3) ? wptr : wptr + 1'b1;"),
        ("F08", DEST,   "mem[wptr] <= push_data;", "mem[wptr] <= (do_pop && count == 3'd2) ? (push_data ^ 4'h1) : push_data;"),
        ("F09", REMOVE, "assign do_pop  = pop_p && (count != 3'd0);", "assign do_pop  = pop_p && (count != 3'd0) && !(push_p && count == 3'd1);"),
        ("F10", DEST,   "count <= count + 3'(do_push) - 3'(do_pop);",
                        "count <= (do_push && do_pop && count == 3'd2) ? 3'd3 : count + 3'(do_push) - 3'(do_pop);"),
        ("F11", TIMING, "unf_p <= pop_p && !do_pop;", "unf_p <= pop_p && (count == 3'd0) && !push_p;"),
    ],
    "pulse_arbiter": [
        ("A01", ARB,    "ptr  <= winner + 2'd1;", "ptr  <= winner;"),
        ("A02", ARB,    "ptr  <= winner + 2'd1;", "ptr  <= winner + 2'd2;"),
        ("A03", ARB,    "ptr  <= winner + 2'd1;", "ptr  <= (pending == 4'b1111) ? winner + 2'd2 : winner + 2'd1;"),
        ("A04", TIMING, "cool <= 3'(GAP - 1);", "cool <= 3'(GAP);"),
        ("A05", TIMING, "cool <= 3'(GAP - 1);", "cool <= (pending == sel) ? 3'd0 : 3'(GAP - 1);"),
        ("A06", REMOVE, "pending <= (pending & ~sel) | req_p;", "pending <= (pending | req_p) & ~sel;"),
        ("A07", DUP,    "pending <= (pending & ~sel) | req_p;", "pending <= (pending & ~(sel & ~{sel[2:0], 1'b0})) | req_p | (sel & {4{req_p == 4'b1111}});"),
        ("A08", REMOVE, "drop_p  <= req_p & pending & ~sel;", "drop_p  <= req_p & pending & ~sel & ~drop_p;"),
        ("A09", DEST,   "gnt_p   <= sel;", "gnt_p   <= (pending == 4'b1010) ? {sel[2:0], sel[3]} : sel;"),
        ("A10", DUP,    "gnt_p   <= sel;", "gnt_p   <= sel | (gnt_p & {4{pending == 4'b0000 && req_p != 4'b0000}});"),
        ("A11", ARB,    "if (pending[2'(ptr + 2'(k))]) begin", "if (pending[2'(ptr + 2'(k))] && !(k == 3 && pending == 4'b1111)) begin"),
    ],
}


def apply(design, mutant_id, out_dir):
    src = (ROOT / "rtl" / f"{design}.sv").read_text()
    _, _, old, new = next(m for m in MUTANTS[design] if m[0] == mutant_id)
    if src.count(old) != 1:
        raise ValueError(f"{mutant_id}: pattern matches {src.count(old)} times")
    out = Path(out_dir) / mutant_id / f"{design}.sv"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(src.replace(old, new))
    return out
