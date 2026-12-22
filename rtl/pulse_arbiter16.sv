// Scaled arbiter: same contract as pulse_arbiter with 16 requesters.
module pulse_arbiter16 #(
    parameter int N   = 16,   // power of two
    parameter int GAP = 2
) (
    input  logic         clk,
    input  logic         rst,
    input  logic [N-1:0] req_p,
    output logic [N-1:0] gnt_p,
    output logic [N-1:0] drop_p
);
    localparam int W = $clog2(N);
    logic [N-1:0] pending;
    logic [W-1:0] ptr;
    logic [2:0]   cool;
    logic [N-1:0] sel;
    logic [W-1:0] winner;

    always_comb begin
        sel    = '0;
        winner = ptr;
        if (cool == 3'd0) begin
            for (int k = N - 1; k >= 0; k--) begin
                if (pending[W'(ptr + W'(k))]) begin
                    winner = W'(ptr + W'(k));
                    sel    = N'(1) << W'(ptr + W'(k));
                end
            end
        end
    end

    always_ff @(posedge clk) begin
        if (rst) begin
            pending <= '0;
            ptr     <= '0;
            cool    <= '0;
            gnt_p   <= '0;
            drop_p  <= '0;
        end else begin
            gnt_p   <= sel;
            drop_p  <= req_p & pending & ~sel;
            pending <= (pending & ~sel) | req_p;
            if (sel != '0) begin
                ptr  <= winner + 1'b1;
                cool <= 3'(GAP - 1);
            end else if (cool != 3'd0) begin
                cool <= cool - 3'd1;
            end
        end
    end

`ifdef FORMAL
    `include "pulse_arbiter16_props.svh"
`endif
endmodule
