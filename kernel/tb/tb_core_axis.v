// Plays run files into adsb_core_axis with random pauses on both sides and writes every output beat to out.txt.
// samples.hex: one 64-bit beat per line; bit 64 = TLAST. Checked afterwards by check_core_axis.py.
`timescale 1ns / 1ps
module tb_core_axis #(parameter MAX_LEVEL = 8);
    reg clk = 0, rstn = 0;
    always #1.5 clk = ~clk;
    reg  [67:0] w;
    reg  [63:0] sd = 0; reg sv = 0, sl = 0; wire sr;
    wire [511:0] md; wire [63:0] mk; wire mv, ml; reg mr = 0;
    integer fi, fo, got, ends = 0, want_ends, gap_pct, stall_pct, clocks = 0, held = 0;
    adsb_core_axis #(.MAX_LEVEL(MAX_LEVEL)) dut (.ap_clk(clk), .ap_rst_n(rstn), .s_axis_tdata(sd), .s_axis_tvalid(sv), .s_axis_tready(sr), .s_axis_tlast(sl),
                        .m_axis_tdata(md), .m_axis_tkeep(mk), .m_axis_tvalid(mv), .m_axis_tready(mr), .m_axis_tlast(ml));
    reg have = 0, eof = 0;
    initial begin
        if (!$value$plusargs("RUNS=%d", want_ends)) want_ends = 1;
        if (!$value$plusargs("GAP=%d", gap_pct)) gap_pct = 0;
        if (!$value$plusargs("STALL=%d", stall_pct)) stall_pct = 0;
        fi = $fopen("samples.hex", "r"); fo = $fopen("out.txt", "w");
        repeat (20) @(posedge clk); rstn <= 1;
    end
    always @(posedge clk) if (rstn) begin
        clocks = clocks + 1; if (dut.state == 2 && !dut.room) held = held + 1;
        if (sv && sr) sv <= 0;
        if (!have && !eof) begin got = $fscanf(fi, "%h", w); if (got == 1) have = 1; else eof = 1; end
        if ((!sv || sr) && have && ($urandom % 100) >= gap_pct) begin sd <= w[63:0]; sl <= w[64]; sv <= 1; have = 0; end
        // long stalls (up to 4000 clocks) so that the output FIFO really fills
        if (mv && mr) begin
            $fwrite(fo, "%0d %h\n", ml, md);
            if (ml) begin ends = ends + 1; if (ends == want_ends) begin $display("DONE %0d clocks, input ready but held back on %0d", clocks, held); $fclose(fo); $finish; end end
        end
    end
    integer hold = 0;
    always @(posedge clk) begin
        if (hold > 0) begin hold = hold - 1; mr <= 0; end
        else begin mr <= 1; if (stall_pct > 0 && ($urandom % 1000) == 0) hold = ($urandom % 100 < stall_pct) ? 4000 : 10; end
    end
endmodule
