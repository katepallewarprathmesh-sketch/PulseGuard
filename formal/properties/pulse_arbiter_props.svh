// Assumption: rst is high in the first tick only. GAP = 2.
    logic f_past = 1'b0;
    always_ff @(posedge clk) f_past <= 1'b1;
    always_comb assume (rst == !f_past);

    // waiting time of each latched request
    logic [3:0] f_wait [4];
    always_ff @(posedge clk)
        for (int i = 0; i < 4; i++)
            f_wait[i] <= (rst || !pending[i] || sel[i]) ? 4'd0 : f_wait[i] + 4'd1;

    // distance (in round-robin order) of channel i from the pointer
    logic [1:0] f_dist [4];
    always_comb for (int i = 0; i < 4; i++) f_dist[i] = 2'(i) - ptr;

    always @(posedge clk) if (f_past && !rst) begin
        a_mutex: assert ($onehot0(gnt_p));
        i_cool:  assert (cool <= 3'd1);
        i_coolg: assert ((cool == 3'd1) == (gnt_p != 4'd0));
        for (int i = 0; i < 4; i++) begin
            // bounded response: no starvation (4 requesters x 2 ticks)
            a_bounded: assert (f_wait[i] <= 4'd7);
            // inductive strengthening: wait + remaining turns stays within the bound
            i_rank: assert (!pending[i] ||
                            {1'b0, f_wait[i]} + {2'b0, f_dist[i], 1'b0} + 5'(cool) <= 5'd7);
            i_idle: assert (pending[i] || f_wait[i] == 4'd0);
        end
        c_all:  cover (drop_p != 4'd0);
        c_gnt3: cover (gnt_p[3]);
    end
    always @(posedge clk) if (f_past && $past(f_past) && !$past(rst)) begin
        a_spacing: assert (!($past(gnt_p) != 4'd0 && gnt_p != 4'd0));
        // every request is retained, including one arriving on its own grant tick
        a_latch:   assert ((pending & $past(req_p)) == $past(req_p));
        a_cause:   assert ((gnt_p & ~$past(pending)) == 4'd0);
        // work conserving: a free arbiter with pending work grants
        a_work:    assert (!$past(cool == 3'd0 && pending != 4'd0) || gnt_p != 4'd0);
        a_drop:    assert (drop_p == ($past(req_p & pending) & ~gnt_p));
    end
