// pulse_arbiter with jitter on the grant output. Drop flags are not delayed.
module pulse_arbiter_jitter (
    input  logic       clk,
    input  logic       rst,
    input  logic [3:0] req_p,
    input  logic [1:0] jit,
    output logic [3:0] gnt_p,
    output logic [3:0] drop_p
);
    logic [3:0] core_gnt, out_v;
    logic       out_p;
    /* verilator lint_off UNUSEDSIGNAL */   // read only by the formal properties
    logic [1:0] jit_busy;
    /* verilator lint_on UNUSEDSIGNAL */

    pulse_arbiter core (.clk(clk), .rst(rst), .req_p(req_p), .gnt_p(core_gnt), .drop_p(drop_p));
    pulse_jitter #(.W(4)) u_jit (.clk(clk), .rst(rst), .in_p(core_gnt != 4'd0), .in_v(core_gnt),
                                 .jit(jit), .out_p(out_p), .out_v(out_v), .busy(jit_busy));
    assign gnt_p = out_p ? out_v : 4'd0;

`ifdef FORMAL
    `include "pulse_arbiter_jitter_props.svh"
`endif
endmodule
