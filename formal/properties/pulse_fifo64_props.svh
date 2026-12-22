// Assumption: rst high in the first tick only. Same token-tracking proof as the 4-entry FIFO.
    logic f_past = 1'b0;
    always_ff @(posedge clk) f_past <= 1'b1;
    always_comb assume (rst == !f_past);

    (* anyseq *) logic f_pick;
    logic          f_live, f_exit;
    logic [CW-1:0] f_ahead;
    logic [7:0]    f_data, f_exit_data;
    always_ff @(posedge clk) begin
        if (rst) begin
            f_live <= 1'b0;
            f_exit <= 1'b0;
        end else begin
            f_exit <= 1'b0;
            if (!f_live && f_pick && do_push) begin
                f_live  <= 1'b1;
                f_ahead <= count - CW'(do_pop);
                f_data  <= push_data;
            end else if (f_live && do_pop) begin
                if (f_ahead == '0) begin
                    f_live      <= 1'b0;
                    f_exit      <= 1'b1;
                    f_exit_data <= f_data;
                end else begin
                    f_ahead <= f_ahead - 1'b1;
                end
            end
        end
    end

    always @(posedge clk) if (f_past && !rst) begin
        a_bound: assert (count <= CW'(DEPTH));
        a_order: assert (!f_exit || (out_p && out_data == f_exit_data));
        i_ptr:   assert (AW'(wptr - rptr) == count[AW-1:0]);
        i_ahead: assert (!f_live || f_ahead < count);
        i_token: assert (!f_live || mem[AW'(rptr + f_ahead[AW-1:0])] == f_data);
        c_exit:  cover (f_exit);
    end
    always @(posedge clk) if (f_past && $past(f_past) && !$past(rst)) begin
        a_ovf: assert (ovf_p == $past(push_p && !pop_p && count == CW'(DEPTH)));
        a_unf: assert (unf_p == $past(pop_p && count == '0));
        a_out: assert (out_p == $past(pop_p && count != '0));
    end
