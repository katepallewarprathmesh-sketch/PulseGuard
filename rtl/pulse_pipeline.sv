// Behavioural pulse pipeline. 1 clk cycle = 1 abstract time tick (not a JJ-level model).
// A pulse closer than MIN_SEP ticks to the last ACCEPTED pulse is rejected.
module pulse_pipeline #(
    parameter int STAGES  = 3,
    parameter int DELAY   = 2,
    parameter int MIN_SEP = 3
) (
    input  logic       clk,
    input  logic       rst,
    input  logic       in_p,
    input  logic [3:0] in_id,
    input  logic [1:0] in_dst,
    output logic       out_p,
    output logic [3:0] out_id,
    output logic [1:0] out_dst,
    output logic       rej_p
);
    localparam int N = STAGES * DELAY;
    logic [N-1:0] v;
    logic [3:0]   id  [N];
    logic [1:0]   dst [N];
    logic [2:0]   cool;   // ticks left before the next pulse may be accepted

    logic accept;
    assign accept = in_p && (cool == 3'd0);

    always_ff @(posedge clk) begin
        if (rst) begin
            v     <= '0;
            cool  <= '0;
            rej_p <= 1'b0;
            for (int i = 0; i < N; i++) begin
                id[i]  <= '0;
                dst[i] <= '0;
            end
        end else begin
            rej_p <= in_p && !accept;
            if (accept)            cool <= 3'(MIN_SEP - 1);
            else if (cool != 3'd0) cool <= cool - 3'd1;
            v[0]   <= accept;
            id[0]  <= in_id;
            dst[0] <= in_dst;
            for (int i = 1; i < N; i++) begin
                v[i]   <= v[i-1];
                id[i]  <= id[i-1];
                dst[i] <= dst[i-1];
            end
        end
    end

    assign out_p   = v[N-1];
    assign out_id  = id[N-1];
    assign out_dst = dst[N-1];

`ifdef FORMAL
    `include "pulse_pipeline_props.svh"
`endif
endmodule
