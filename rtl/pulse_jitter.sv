// Order-preserving output jitter: a pulse leaves 1..3 ticks after it arrives (1 register
// stage + 0..2 extra), never overtaking or merging with the previous one.
// Because pulses arrive at most once per tick, the extra delay can never exceed 2.
module pulse_jitter #(
    parameter int W = 4
) (
    input  logic         clk,
    input  logic         rst,
    input  logic         in_p,
    input  logic [W-1:0] in_v,
    input  logic [1:0]   jit,
    output logic         out_p,
    output logic [W-1:0] out_v,
    output logic [1:0]   busy   // delay slots 1 and 2 occupied (observable for proofs)
);
    logic [W-1:0] v1, v2;
    logic [1:0]   want, place;

    assign want  = (jit == 2'd3) ? 2'd2 : jit;
    // earliest slot that is both >= the requested delay and behind every waiting pulse
    assign place = busy[1] ? 2'd2 : (busy[0] && want == 2'd0) ? 2'd1 : want;

    always_ff @(posedge clk) begin
        if (rst) begin
            out_p <= 1'b0;
            out_v <= '0;
            busy  <= '0;
            v1    <= '0;
            v2    <= '0;
        end else begin
            out_p <= busy[0] || (in_p && place == 2'd0);
            if (busy[0])                    out_v <= v1;
            else if (in_p && place == 2'd0) out_v <= in_v;
            busy[0] <= busy[1] || (in_p && place == 2'd1);
            if (busy[1])                    v1 <= v2;
            else if (in_p && place == 2'd1) v1 <= in_v;
            busy[1] <= in_p && place == 2'd2;
            if (in_p && place == 2'd2)      v2 <= in_v;
        end
    end
endmodule
