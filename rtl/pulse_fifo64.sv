// Scaled FIFO: same contract as pulse_fifo, 64 entries, 8-bit payload.
module pulse_fifo64 #(
    parameter int DEPTH = 64   // power of two
) (
    input  logic                       clk,
    input  logic                       rst,
    input  logic                       push_p,
    input  logic [7:0]                 push_data,
    input  logic                       pop_p,
    output logic                       out_p,
    output logic [7:0]                 out_data,
    output logic                       ovf_p,
    output logic                       unf_p,
    output logic [$clog2(DEPTH+1)-1:0] count
);
    localparam int AW = $clog2(DEPTH);
    localparam int CW = $clog2(DEPTH + 1);
    logic [7:0]    mem [DEPTH];
    logic [AW-1:0] wptr, rptr;
    logic          do_push, do_pop;

    assign do_pop  = pop_p && (count != '0);
    assign do_push = push_p && ((count != CW'(DEPTH)) || do_pop);

    always_ff @(posedge clk) begin
        if (rst) begin
            wptr     <= '0;
            rptr     <= '0;
            count    <= '0;
            out_p    <= 1'b0;
            out_data <= '0;
            ovf_p    <= 1'b0;
            unf_p    <= 1'b0;
            for (int i = 0; i < DEPTH; i++) mem[i] <= '0;
        end else begin
            out_p <= do_pop;
            ovf_p <= push_p && !do_push;
            unf_p <= pop_p && !do_pop;
            if (do_pop) begin
                out_data <= mem[rptr];
                rptr     <= rptr + 1'b1;
            end
            if (do_push) begin
                mem[wptr] <= push_data;
                wptr      <= wptr + 1'b1;
            end
            count <= count + CW'(do_push) - CW'(do_pop);
        end
    end

`ifdef FORMAL
    `include "pulse_fifo64_props.svh"
`endif
endmodule
