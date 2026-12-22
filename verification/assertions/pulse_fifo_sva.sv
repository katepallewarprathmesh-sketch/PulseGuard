module pulse_fifo_sva (input logic clk, rst, push_p, pop_p, out_p, ovf_p, unf_p, input logic [2:0] count);
    a_bound:    assert property (@(posedge clk) disable iff (rst) count <= 3'd4);
    a_ovf_full: assert property (@(posedge clk) disable iff (rst) ovf_p |-> count == 3'd4 && $past(push_p));
    a_unf_pop:  assert property (@(posedge clk) disable iff (rst) unf_p |-> $past(pop_p) && $past(count) == 3'd0);
    a_out_pop:  assert property (@(posedge clk) disable iff (rst) out_p |-> $past(pop_p));
endmodule
bind pulse_fifo pulse_fifo_sva u_sva (.*);
