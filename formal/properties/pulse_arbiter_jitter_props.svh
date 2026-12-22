// Assumption: rst high in the first tick only; jit arbitrary every tick.
    logic f_past = 1'b0;
    always_ff @(posedge clk) f_past <= 1'b1;
    always_comb assume (rst == !f_past);

    // counts of pulses into and out of the jitter stage
    logic [2:0] f_in, f_out;
    always_ff @(posedge clk) begin
        if (rst) begin
            f_in  <= '0;
            f_out <= '0;
        end else begin
            f_in  <= f_in + 3'((core_gnt != 4'd0));
            f_out <= f_out + 3'(out_p);
        end
    end
    logic [2:0] f_inside;
    assign f_inside = f_in - f_out - 3'(out_p);

    // arbitrary tracked pulse: must leave within 3 ticks with the same value
    (* anyseq *) logic f_pick;
    logic       f_live;
    logic [1:0] f_age;
    logic [2:0] f_ahead;          // pulses that must leave before it
    logic [3:0] f_val;
    always_ff @(posedge clk) begin
        if (rst) begin
            f_live <= 1'b0;
        end else if (!f_live && f_pick && (core_gnt != 4'd0)) begin
            f_live  <= 1'b1;
            f_age   <= 2'd0;
            f_val   <= core_gnt;
            f_ahead <= 3'(jit_busy[0]) + 3'(jit_busy[1]);
        end else if (f_live) begin
            f_age <= f_age + 2'd1;
            if (out_p) begin
                if (f_ahead == 3'd0) f_live <= 1'b0;
                else f_ahead <= f_ahead - 3'd1;
            end
        end
    end

    always @(posedge clk) if (f_past && !rst) begin
        a_bound:  assert (!f_live || f_age <= 2'd2);                  // leaves within 1 + 2 ticks
        a_keep:   assert (f_inside == 3'(jit_busy[0]) + 3'(jit_busy[1]));  // nothing lost or invented
        a_value:  assert (!(f_live && out_p && f_ahead == 3'd0) || out_v == f_val);
        c_delay2: cover (jit_busy[1]);
    end
