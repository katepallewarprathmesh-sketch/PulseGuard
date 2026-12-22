// pulse_fifo with jitter on the data output. Flags and count are not delayed.
module pulse_fifo_jitter (
    input  logic       clk,
    input  logic       rst,
    input  logic       push_p,
    input  logic [3:0] push_data,
    input  logic       pop_p,
    input  logic [1:0] jit,
    output logic       out_p,
    output logic [3:0] out_data,
    output logic       ovf_p,
    output logic       unf_p,
    output logic [2:0] count
);
    logic       core_p;
    logic [3:0] core_data;
    /* verilator lint_off UNUSEDSIGNAL */   // read only by the formal properties
    logic [1:0] jit_busy;
    /* verilator lint_on UNUSEDSIGNAL */

    pulse_fifo core (.clk(clk), .rst(rst), .push_p(push_p), .push_data(push_data), .pop_p(pop_p),
                     .out_p(core_p), .out_data(core_data), .ovf_p(ovf_p), .unf_p(unf_p), .count(count));
    pulse_jitter #(.W(4)) u_jit (.clk(clk), .rst(rst), .in_p(core_p), .in_v(core_data), .jit(jit),
                                 .out_p(out_p), .out_v(out_data), .busy(jit_busy));

`ifdef FORMAL
    `include "pulse_fifo_jitter_props.svh"
`endif
endmodule
