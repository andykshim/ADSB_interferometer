// Shell around the HDL Coder core (adsb_beamform_pipe.v): AXI4-Stream in, AXI4-Stream out.
//
// Input, one run:   beat 0 = header, [31:0] = threshold
//                   then one beat per sample pair {q2, i2, q1, i1} (16 bits each, i1 in the low bits); TLAST on the last one
// Output, one run:  one 512-bit beat per message, then one end beat with TLAST
// The header resets the core, so every run starts from sample 0. After the last sample, zeros flush the pipeline.
// Either side may pause at any time: the core only advances when core_en = 1.
//
// Output beat as 32-bit words (little endian):
//   0  onset sample number            (end beat: samples processed)
//   1  lane | shift << 8 | n_pulse << 16   (end beat: messages sent)
//   2-5  bytes 0-13 = the 112-bit message in transmission order, bytes 14-15 = 0
//   6,7  sum re(x1 conj x2), int64    8,9  sum im, int64     10  power rx1     11  power rx2
//   12  pass mask, one bit per decoder: bit 5*(lane-1)+(shift-1); shift 5 = simple sum (no beamforming)
//   13  fix mask: decoders that pass after flipping one bit (1-bit error correction), same numbering
//   14  1 = the message was corrected (no decoder passed exactly; lane/shift = the first fixable decoder)
//   15  type: 1 = message, 2 = end
`timescale 1ns / 1ps
module adsb_core_axis #(
    parameter MAX_LEVEL = 8                         // pause the core when the output FIFO (16 deep) holds this many
) (
    input  wire         ap_clk,
    input  wire         ap_rst_n,
    input  wire [63:0]  s_axis_tdata,
    input  wire         s_axis_tvalid,
    output wire         s_axis_tready,
    input  wire         s_axis_tlast,
    output wire [511:0] m_axis_tdata,
    output wire [63:0]  m_axis_tkeep,
    output wire         m_axis_tvalid,
    input  wire         m_axis_tready,
    output wire         m_axis_tlast
);
    localparam IDLE = 3'd0, RESET = 3'd1, RUN = 3'd2, FLUSH = 3'd3, DRAIN = 3'd4, FINISH = 3'd5;
    localparam FLUSH_N = 6'd32;                     // must exceed the core's latency (17 stages)

    reg  [2:0]  state;
    reg  [5:0]  cnt;
    reg  [31:0] thr, n_samples, n_msgs;
    reg  [63:0] din;
    reg         core_en, core_rst, in_ready;

    wire        rec_valid;
    wire [31:0] onset, p1, p2;
    wire [7:0]  lane, shift;
    wire [15:0] np;
    wire [63:0] re, im;
    wire [31:0] pass, fix;
    wire        fixed;
    wire [111:0] msg;                               // byte 0 of the message in bits 7:0

    // ---- input side and run control. core_en is a register, so no long path from the bus into the core.
    wire take = s_axis_tvalid && in_ready;
    reg  [4:0]  level;                              // beats in the output FIFO
    wire room = level < MAX_LEVEL;                  // leaves space for beats already on their way
    reg         push_end;
    assign s_axis_tready = in_ready;

    always @(posedge ap_clk) begin
        if (!ap_rst_n) begin
            state <= IDLE; core_en <= 1'b0; core_rst <= 1'b1; in_ready <= 1'b0; cnt <= 0; push_end <= 1'b0;
            n_samples <= 0; thr <= 0; din <= 0;
        end else begin
            core_en  <= 1'b0;
            push_end <= 1'b0;
            case (state)
                IDLE: begin
                    in_ready <= 1'b1; core_rst <= 1'b1; cnt <= 0;
                    if (take) begin thr <= s_axis_tdata[31:0]; n_samples <= 0; in_ready <= 1'b0; state <= RESET; end
                end
                RESET: begin                        // 8 clocks in reset, 8 more to settle
                    cnt <= cnt + 1'b1;
                    if (cnt == 6'd7)  core_rst <= 1'b0;
                    if (cnt == 6'd15) begin cnt <= 0; state <= RUN; end
                end
                RUN: begin
                    in_ready <= room;
                    if (take) begin
                        din <= s_axis_tdata; core_en <= 1'b1; n_samples <= n_samples + 1'b1;
                        if (s_axis_tlast) begin in_ready <= 1'b0; state <= FLUSH; end
                    end
                end
                FLUSH: if (room) begin
                    din <= 64'd0; core_en <= 1'b1; cnt <= cnt + 1'b1;
                    if (cnt == FLUSH_N - 1) begin cnt <= 0; state <= DRAIN; end
                end
                DRAIN: begin                        // let the last message reach the FIFO before the end beat
                    cnt <= cnt + 1'b1;
                    if (cnt == 6'd7) begin cnt <= 0; state <= FINISH; end
                end
                FINISH: if (room) begin push_end <= 1'b1; state <= IDLE; end
                default: state <= IDLE;
            endcase
        end
    end

    adsb_beamform_pipe core (
        .clk(ap_clk), .reset(core_rst), .clk_enable(core_en),
        .i1(din[15:0]), .q1(din[31:16]), .i2(din[47:32]), .q2(din[63:48]), .thr(thr), .ce_out(),
        .rec_valid(rec_valid), .rec_onset(onset), .rec_lane(lane), .rec_shift(shift),
        .rec_bits_0(msg[7]),
        .rec_bits_1(msg[6]),
        .rec_bits_2(msg[5]),
        .rec_bits_3(msg[4]),
        .rec_bits_4(msg[3]),
        .rec_bits_5(msg[2]),
        .rec_bits_6(msg[1]),
        .rec_bits_7(msg[0]),
        .rec_bits_8(msg[15]),
        .rec_bits_9(msg[14]),
        .rec_bits_10(msg[13]),
        .rec_bits_11(msg[12]),
        .rec_bits_12(msg[11]),
        .rec_bits_13(msg[10]),
        .rec_bits_14(msg[9]),
        .rec_bits_15(msg[8]),
        .rec_bits_16(msg[23]),
        .rec_bits_17(msg[22]),
        .rec_bits_18(msg[21]),
        .rec_bits_19(msg[20]),
        .rec_bits_20(msg[19]),
        .rec_bits_21(msg[18]),
        .rec_bits_22(msg[17]),
        .rec_bits_23(msg[16]),
        .rec_bits_24(msg[31]),
        .rec_bits_25(msg[30]),
        .rec_bits_26(msg[29]),
        .rec_bits_27(msg[28]),
        .rec_bits_28(msg[27]),
        .rec_bits_29(msg[26]),
        .rec_bits_30(msg[25]),
        .rec_bits_31(msg[24]),
        .rec_bits_32(msg[39]),
        .rec_bits_33(msg[38]),
        .rec_bits_34(msg[37]),
        .rec_bits_35(msg[36]),
        .rec_bits_36(msg[35]),
        .rec_bits_37(msg[34]),
        .rec_bits_38(msg[33]),
        .rec_bits_39(msg[32]),
        .rec_bits_40(msg[47]),
        .rec_bits_41(msg[46]),
        .rec_bits_42(msg[45]),
        .rec_bits_43(msg[44]),
        .rec_bits_44(msg[43]),
        .rec_bits_45(msg[42]),
        .rec_bits_46(msg[41]),
        .rec_bits_47(msg[40]),
        .rec_bits_48(msg[55]),
        .rec_bits_49(msg[54]),
        .rec_bits_50(msg[53]),
        .rec_bits_51(msg[52]),
        .rec_bits_52(msg[51]),
        .rec_bits_53(msg[50]),
        .rec_bits_54(msg[49]),
        .rec_bits_55(msg[48]),
        .rec_bits_56(msg[63]),
        .rec_bits_57(msg[62]),
        .rec_bits_58(msg[61]),
        .rec_bits_59(msg[60]),
        .rec_bits_60(msg[59]),
        .rec_bits_61(msg[58]),
        .rec_bits_62(msg[57]),
        .rec_bits_63(msg[56]),
        .rec_bits_64(msg[71]),
        .rec_bits_65(msg[70]),
        .rec_bits_66(msg[69]),
        .rec_bits_67(msg[68]),
        .rec_bits_68(msg[67]),
        .rec_bits_69(msg[66]),
        .rec_bits_70(msg[65]),
        .rec_bits_71(msg[64]),
        .rec_bits_72(msg[79]),
        .rec_bits_73(msg[78]),
        .rec_bits_74(msg[77]),
        .rec_bits_75(msg[76]),
        .rec_bits_76(msg[75]),
        .rec_bits_77(msg[74]),
        .rec_bits_78(msg[73]),
        .rec_bits_79(msg[72]),
        .rec_bits_80(msg[87]),
        .rec_bits_81(msg[86]),
        .rec_bits_82(msg[85]),
        .rec_bits_83(msg[84]),
        .rec_bits_84(msg[83]),
        .rec_bits_85(msg[82]),
        .rec_bits_86(msg[81]),
        .rec_bits_87(msg[80]),
        .rec_bits_88(msg[95]),
        .rec_bits_89(msg[94]),
        .rec_bits_90(msg[93]),
        .rec_bits_91(msg[92]),
        .rec_bits_92(msg[91]),
        .rec_bits_93(msg[90]),
        .rec_bits_94(msg[89]),
        .rec_bits_95(msg[88]),
        .rec_bits_96(msg[103]),
        .rec_bits_97(msg[102]),
        .rec_bits_98(msg[101]),
        .rec_bits_99(msg[100]),
        .rec_bits_100(msg[99]),
        .rec_bits_101(msg[98]),
        .rec_bits_102(msg[97]),
        .rec_bits_103(msg[96]),
        .rec_bits_104(msg[111]),
        .rec_bits_105(msg[110]),
        .rec_bits_106(msg[109]),
        .rec_bits_107(msg[108]),
        .rec_bits_108(msg[107]),
        .rec_bits_109(msg[106]),
        .rec_bits_110(msg[105]),
        .rec_bits_111(msg[104]),
        .rec_re(re), .rec_im(im), .rec_p1(p1), .rec_p2(p2), .rec_np(np), .rec_pass(pass),
        .rec_fix(fix), .rec_fixed(fixed)
    );

    // ---- output side: register the beat, then a 16-deep FIFO. rec_valid stays up while the core is paused, so use core_en.
    reg          wr;
    reg  [481:0] wdata;                             // {end flag, type bit, 15 words}
    wire [479:0] rec_words = {31'd0, fixed, fix, pass, p2, p1, im, re, 16'd0, msg, np, shift, lane, onset};
    always @(posedge ap_clk) begin
        if (!ap_rst_n) begin
            wr <= 1'b0; n_msgs <= 0;
        end else begin
            wr <= (core_en && rec_valid) || push_end;
            if (state == RESET) n_msgs <= 0;
            else if (core_en && rec_valid) n_msgs <= n_msgs + 1'b1;
        end
        wdata <= push_end ? {2'b10, 416'd0, n_msgs, n_samples} : {2'b01, rec_words};
    end

    reg  [481:0] mem [0:15];
    reg  [3:0]   wp, rp;
    reg          out_v;
    reg  [481:0] out_d;
    wire         pop = (level != 0) && (!out_v || m_axis_tready);
    always @(posedge ap_clk) begin
        if (wr) mem[wp] <= wdata;
        if (pop) out_d <= mem[rp];
        if (!ap_rst_n) begin
            wp <= 0; rp <= 0; level <= 0; out_v <= 1'b0;
        end else begin
            if (wr)  wp <= wp + 1'b1;
            if (pop) rp <= rp + 1'b1;
            level <= level + wr - pop;
            if (pop) out_v <= 1'b1; else if (m_axis_tready) out_v <= 1'b0;
        end
    end
    assign m_axis_tvalid = out_v;
    assign m_axis_tlast  = out_d[481];
    assign m_axis_tkeep  = {64{1'b1}};
    assign m_axis_tdata  = {30'd0, out_d[481:480], out_d[479:0]};
endmodule
