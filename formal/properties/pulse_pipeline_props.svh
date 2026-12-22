// Assumption: rst is high in the first tick only. Parameters fixed at 3/2/3.
    logic f_past = 1'b0;
    always_ff @(posedge clk) f_past <= 1'b1;
    always_comb assume (rst == !f_past);

    // Independent shadow: a 6-deep record of what was accepted, and its payload.
    logic [5:0] f_v;
    logic [5:0] f_pay [6];
    always_ff @(posedge clk) begin
        f_v      <= rst ? 6'b0 : {f_v[4:0], in_p && !(f_v[0] || f_v[1])};
        f_pay[0] <= {in_dst, in_id};
        for (int i = 1; i < 6; i++) f_pay[i] <= f_pay[i-1];
    end

    always @(posedge clk) if (f_past && !rst) begin
        // exactly the accepted events come out, after exactly the specified latency
        a_latency:  assert (out_p == f_v[5]);
        a_payload:  assert (!out_p || {out_dst, out_id} == f_pay[5]);
        // invalid (too close) events are never propagated
        a_min_sep:  assert (!(f_v[0] && (f_v[1] || f_v[2])));
        // inductive invariants
        i_valid:    assert (v == f_v);
        i_cool:     assert (cool == (f_v[0] ? 3'd2 : f_v[1] ? 3'd1 : 3'd0));
        for (int i = 0; i < 6; i++)
            i_data: assert (!f_v[i] || {dst[i], id[i]} == f_pay[i]);
        c_out: cover (out_p);
        c_rej: cover (rej_p);
    end
    // a rejection is reported iff the offered pulse was inside the dead time
    always @(posedge clk) if (f_past && $past(f_past) && !$past(rst))
        a_reject: assert (rej_p == $past(in_p && (f_v[0] || f_v[1])));
