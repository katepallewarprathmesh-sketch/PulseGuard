// Assumption: rst high in the first tick only; jit arbitrary every tick.
    logic f_past = 1'b0;
    always_ff @(posedge clk) f_past <= 1'b1;
    always_comb assume (rst == !f_past);

    // ticks since the core emitted a pulse that has not left the jitter stage yet
    logic       f_open;
    logic [1:0] f_age;
    always_ff @(posedge clk) begin
        if (rst) begin
            f_open <= 1'b0;
            f_age  <= 2'd0;
        end else if (core_p) begin
            f_open <= (jit != 2'd0);
            f_age  <= 2'd0;
        end else if (f_open) begin
            f_age  <= f_age + 2'd1;
            if (wait_q == 2'd1) f_open <= 1'b0;
        end
    end

    always @(posedge clk) if (f_past && !rst) begin
        a_window:  assert (!f_open || f_age <= 2'd1);        // leaves within 1 + 2 ticks
        i_open:    assert (f_open == (wait_q != 2'd0));
        i_wait:    assert (wait_q != 2'd3 && {1'b0, f_age} + {1'b0, wait_q} <= 3'd2);
        i_spacing: assert (!core_p || wait_q == 2'd0);       // never overtaken
        i_cool:    assert (core.cool <= 3'd2);
        c_out:     cover (out_p);
    end
