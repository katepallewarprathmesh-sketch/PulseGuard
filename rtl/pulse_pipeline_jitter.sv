// Pulse pipeline followed by a variable-delay stage: each output is delayed by
// 1 + jit ticks (jit = 0..2), modelling arrival jitter the checker cannot observe.
// Jitter (max 2) is below the minimum pulse spacing (3), so pulses never reorder.
module pulse_pipeline_jitter (
    input  logic       clk,
    input  logic       rst,
    input  logic       in_p,
    input  logic [3:0] in_id,
    input  logic [1:0] in_dst,
    input  logic [1:0] jit,
    output logic       out_p,
    output logic [3:0] out_id,
    output logic [1:0] out_dst,
    output logic       rej_p
);
    logic       core_p;
    logic [3:0] core_id;
    logic [1:0] core_dst;
    logic [1:0] wait_q;   // extra ticks still to wait

    pulse_pipeline core (.clk(clk), .rst(rst), .in_p(in_p), .in_id(in_id), .in_dst(in_dst),
                         .out_p(core_p), .out_id(core_id), .out_dst(core_dst), .rej_p(rej_p));

    always_ff @(posedge clk) begin
        if (rst) begin
            out_p   <= 1'b0;
            out_id  <= '0;
            out_dst <= '0;
            wait_q  <= '0;
        end else begin
            out_p <= (core_p && jit == 2'd0) || (wait_q == 2'd1);
            if (core_p) begin
                out_id  <= core_id;
                out_dst <= core_dst;
                wait_q  <= (jit == 2'd3) ? 2'd2 : jit;
            end else if (wait_q != 2'd0) begin
                wait_q <= wait_q - 2'd1;
            end
        end
    end

`ifdef FORMAL
    `include "pulse_pipeline_jitter_props.svh"
`endif
endmodule
