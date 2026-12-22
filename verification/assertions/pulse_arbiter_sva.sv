module pulse_arbiter_sva (input logic clk, rst, input logic [3:0] req_p, gnt_p, drop_p);
    a_mutex:   assert property (@(posedge clk) disable iff (rst) $onehot0(gnt_p));
    a_spacing: assert property (@(posedge clk) disable iff (rst) gnt_p != 4'd0 |=> gnt_p == 4'd0);
    a_drop:    assert property (@(posedge clk) disable iff (rst) (drop_p & ~$past(req_p)) == 4'd0);
endmodule
bind pulse_arbiter pulse_arbiter_sva u_sva (.*);
