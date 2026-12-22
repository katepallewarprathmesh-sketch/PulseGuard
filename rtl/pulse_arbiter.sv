// 4-way round-robin pulse arbiter. A request is latched and can be granted from the
// next tick on. Grants are at least GAP ticks apart. A request that hits an already
// pending channel (not being granted this tick) is reported on drop_p.
module pulse_arbiter #(
    parameter int GAP = 2
) (
    input  logic       clk,
    input  logic       rst,
    input  logic [3:0] req_p,
    output logic [3:0] gnt_p,
    output logic [3:0] drop_p
);
    logic [3:0] pending;
    logic [1:0] ptr;
    logic [2:0] cool;
    logic [3:0] sel;
    logic [1:0] winner;

    always_comb begin
        sel    = 4'b0000;
        winner = ptr;
        if (cool == 3'd0) begin
            for (int k = 3; k >= 0; k--) begin
                if (pending[2'(ptr + 2'(k))]) begin
                    winner = 2'(ptr + 2'(k));
                    sel    = 4'b0001 << 2'(ptr + 2'(k));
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
            if (sel != 4'b0000) begin
                ptr  <= winner + 2'd1;
                cool <= 3'(GAP - 1);
            end else if (cool != 3'd0) begin
                cool <= cool - 3'd1;
            end
        end
    end

`ifdef FORMAL
    `include "pulse_arbiter_props.svh"
`endif
endmodule
