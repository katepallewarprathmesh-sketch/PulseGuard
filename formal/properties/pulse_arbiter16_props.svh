// Assumption: rst high in the first tick only. N = 16, GAP = 2.
    logic f_past = 1'b0;
    always_ff @(posedge clk) f_past <= 1'b1;
    always_comb assume (rst == !f_past);

    // one arbitrary channel stands for all sixteen
    (* anyconst *) logic [W-1:0] f_ch;
    logic [5:0] f_wait;
    always_ff @(posedge clk)
        f_wait <= (rst || !pending[f_ch] || sel[f_ch]) ? 6'd0 : f_wait + 6'd1;
    logic [W-1:0] f_dist;
    assign f_dist = f_ch - ptr;

    always @(posedge clk) if (f_past && !rst) begin
        a_mutex:   assert ($onehot0(gnt_p));
        a_bounded: assert (f_wait <= 6'd31);                 // 16 requesters x 2 ticks
        i_cool:    assert (cool <= 3'd1);
        i_coolg:   assert ((cool == 3'd1) == (gnt_p != '0));
        i_rank:    assert (!pending[f_ch] ||
                           {1'b0, f_wait} + {2'b0, f_dist, 1'b0} + 7'(cool) <= 7'd31);
        i_idle:    assert (pending[f_ch] || f_wait == 6'd0);
        c_gnt:     cover (gnt_p[f_ch]);
    end
    always @(posedge clk) if (f_past && $past(f_past) && !$past(rst)) begin
        a_spacing: assert (!($past(gnt_p) != '0 && gnt_p != '0));
        a_latch:   assert ((pending & $past(req_p)) == $past(req_p));
        a_cause:   assert ((gnt_p & ~$past(pending)) == '0);
        a_work:    assert (!$past(cool == 3'd0 && pending != '0) || gnt_p != '0);
        a_drop:    assert (drop_p == ($past(req_p & pending) & ~gnt_p));
    end
