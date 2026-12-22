module pulse_pipeline_sva (input logic clk, rst, in_p, out_p, rej_p, input logic [3:0] in_id, out_id);
    a_reject_cause: assert property (@(posedge clk) disable iff (rst) rej_p |-> $past(in_p));
    a_out_spacing:  assert property (@(posedge clk) disable iff (rst) out_p |=> !out_p ##1 !out_p);
    a_latency:      assert property (@(posedge clk) disable iff (rst) out_p |-> $past(in_p, 6));
endmodule
bind pulse_pipeline pulse_pipeline_sva u_sva (.*);
