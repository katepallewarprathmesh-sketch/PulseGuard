// Assumption: rst is high in the first tick only. DEPTH = 4.
    logic f_past = 1'b0;
    always_ff @(posedge clk) f_past <= 1'b1;
    always_comb assume (rst == !f_past);

    // Track one arbitrary pushed token: f_ahead = entries in front of it.
    (* anyseq *) logic f_pick;
    logic       f_live;
    logic [2:0] f_ahead;
    logic [3:0] f_data;
    logic       f_exit;
    logic [3:0] f_exit_data;
    always_ff @(posedge clk) begin
        if (rst) begin
            f_live <= 1'b0;
            f_exit <= 1'b0;
        end else begin
            f_exit <= 1'b0;
            if (!f_live && f_pick && do_push) begin
                f_live  <= 1'b1;
                f_ahead <= count - 3'(do_pop);
                f_data  <= push_data;
            end else if (f_live && do_pop) begin
                if (f_ahead == 3'd0) begin
                    f_live      <= 1'b0;
                    f_exit      <= 1'b1;
                    f_exit_data <= f_data;
                end else begin
                    f_ahead <= f_ahead - 3'd1;
                end
            end
        end
    end

    always @(posedge clk) if (f_past && !rst) begin
        a_bound:  assert (count <= 3'd4);
        // order preserved, each event consumed once, payload intact
        a_order:  assert (!f_exit || (out_p && out_data == f_exit_data));
        // inductive invariants
        i_ptr:    assert (2'(wptr - rptr) == count[1:0]);
        i_ahead:  assert (!f_live || f_ahead < count);
        i_token:  assert (!f_live || mem[2'(rptr + f_ahead[1:0])] == f_data);
        c_full:   cover (count == 3'd4);
        c_ovf:    cover (ovf_p);
        c_exit:   cover (f_exit);
    end
    always @(posedge clk) if (f_past && $past(f_past) && !$past(rst)) begin
        a_ovf:   assert (ovf_p == $past(push_p && !pop_p && count == 3'd4));
        a_unf:   assert (unf_p == $past(pop_p && count == 3'd0));
        a_out:   assert (out_p == $past(pop_p && count != 3'd0));
        a_count: assert (count == $past(count)
                         + 3'($past(push_p && (count != 3'd4 || pop_p)))
                         - 3'($past(pop_p && count != 3'd0)));
    end
