function [rec_valid, rec_onset, rec_lane, rec_shift, rec_bits, rec_re, rec_im, rec_p1, rec_p2, rec_np, rec_pass, rec_fix, rec_fixed] = ...
    adsb_beamform_pipe(i1, q1, i2, q2, thr)
%ADSB_BEAMFORM_PIPE  Pipelined version of adsb_beamform_hdl.m: same records, a fixed number of clocks later.
%   Still one sample per clock. Each persistent variable named xN_* is the register bank after stage N. The stages are
%   written LAST TO FIRST, so every stage reads what the previous stage stored on the previous clock.
%
%    1 phase shifts (add/sub)            7 table lookup: half-bit index and weights per lane
%    2 abs, max/min; phase products      8 per-lane flags: weights for 1st/2nd half, bit boundary
%    3 strength 8max+3min; product sums  9 weight x strength (30 decoders x 2)
%    4 simple sum for the detector      10 first-half minus second-half part of this sample
%    5 threshold compare                11 running difference D (feedback loop: one add)
%    6 burst control (feedback loop)    12 bit = D > 0
%      + phase accumulators one later   13 CRC and message shift register (feedback loop)
%                                       14 pass flags; remainder vs the 1-bit error table (syn_rom)
%                                       14b fixable flag and wrong-bit position, 15 pick first pass (else first fixable)
%                                       16 output record (flip the wrong bit of a fixed message)
%   Simplifications vs the reference (same results): one signed accumulator D = eA - eB instead of two; bits enter a
%   shift register, so no indexed write and no clearing; the first bit of a message restarts the CRC.
%   Groups 1-4 = phase shifts, group 5 = simple sum (baseline); rec_pass = which decoders passed, rec_fix = which were
%   fixable, rec_fixed = the reported message was corrected (see adsb_beamform_hdl.m).
%   Fixed-point types wrap and are sized so that nothing overflows.

NS       = 5;                               % groups: 4 phase shifts + the simple sum
LANE_OFF = [-0.3 -0.7 0.1 0.9 -0.9 -3.1];   % must match adsb_beamform_hdl.m
NL       = numel(LANE_OFF);
[HOFF, W] = coder.const(@lane_rom, LANE_OFF);
F = fimath('RoundingMethod', 'Floor', 'OverflowAction', 'Wrap', 'ProductMode', 'FullPrecision', 'SumMode', 'FullPrecision');
POLY = fi(16774153, 0, 24, 0, F);           % 0xFFF409
SYN  = coder.const(syn_rom());              % remainder of a single wrong bit at each position
NF   = 107;                                 % positions 6..112 can be fixed (never the DF bits)

persistent x1_re x1_im x1_a1 x1_b1 x1_a2 x1_b2 x1_v
persistent x2_mx x2_mn x2_p x2_v
persistent x3_s x3_re x3_im x3_e1 x3_e2 x3_v
persistent x4_m x4_ms x4_re x4_im x4_e1 x4_e2 x4_v
persistent x5_hit x5_ms x5_re x5_im x5_e1 x5_e2 x5_v
persistent active r p q gap n onset
persistent x6_act x6_start x6_hit x6_end x6_p x6_q x6_ms x6_re x6_im x6_e1 x6_e2
persistent acc_re acc_im p1 p2 np s_onset s_re s_im s_p1 s_p2 s_np
persistent x7_h1 x7_h2 x7_w1 x7_w2 x7_act x7_end x7_ms
persistent x8_wa x8_wb x8_nb x8_st x8_first x8_end x8_ms
persistent x9_pa x9_pb x9_nb x9_st x9_first x9_end
persistent x10_x x10_pa x10_pb x10_nb x10_st x10_first x10_end
persistent D x11_df x11_st x11_first x11_end
persistent x12_bit x12_st x12_first x12_end
persistent crc bits x13_end
persistent x14_pass x14_hit x14_end
persistent x14b_pass x14b_fix x14b_pos x14b_end
persistent x15_any x15_j x15_k x15_mask x15_fmask x15_fixed x15_pos x15_end
persistent o_v o_j o_k o_mask o_fmask o_fixed o_bits
if isempty(active)
    x1_re = fi(zeros(1, 6), 1, 14, 0, F); x1_im = fi(zeros(1, 6), 1, 14, 0, F);
    x1_a1 = fi(0, 1, 12, 0, F); x1_b1 = fi(0, 1, 12, 0, F); x1_a2 = fi(0, 1, 12, 0, F); x1_b2 = fi(0, 1, 12, 0, F); x1_v = false;
    x2_mx = fi(zeros(1, 6), 0, 13, 0, F); x2_mn = fi(zeros(1, 6), 0, 13, 0, F); x2_p = fi(zeros(1, 8), 1, 24, 0, F); x2_v = false;
    x3_s = fi(zeros(1, 6), 0, 16, 0, F); x3_re = fi(0, 1, 25, 0, F); x3_im = fi(0, 1, 25, 0, F);
    x3_e1 = fi(0, 0, 24, 0, F); x3_e2 = fi(0, 0, 24, 0, F); x3_v = false;
    x4_m = fi(0, 0, 17, 0, F); x4_ms = fi(zeros(1, NS), 0, 16, 0, F); x4_re = x3_re; x4_im = x3_im; x4_e1 = x3_e1; x4_e2 = x3_e2; x4_v = false;
    x5_hit = false; x5_ms = x4_ms; x5_re = x3_re; x5_im = x3_im; x5_e1 = x3_e1; x5_e2 = x3_e2; x5_v = false;
    active = false; r = fi(0, 0, 9, 0, F); p = fi(0, 0, 4, 0, F); q = fi(0, 0, 5, 0, F); gap = fi(0, 0, 4, 0, F);
    n = fi(0, 0, 32, 0, F); onset = n;
    x6_act = false; x6_start = false; x6_hit = false; x6_end = false; x6_p = p; x6_q = q; x6_ms = x4_ms;
    x6_re = x3_re; x6_im = x3_im; x6_e1 = x3_e1; x6_e2 = x3_e2;
    acc_re = fi(0, 1, 34, 0, F); acc_im = acc_re; p1 = fi(0, 0, 32, 0, F); p2 = p1; np = fi(0, 0, 9, 0, F);
    s_onset = n; s_re = acc_re; s_im = acc_re; s_p1 = p1; s_p2 = p1; s_np = np;
    x7_h1 = fi(zeros(1, NL), 1, 10, 0, F); x7_h2 = x7_h1; x7_w1 = fi(zeros(1, NL), 0, 4, 0, F); x7_w2 = x7_w1;
    x7_act = false; x7_end = false; x7_ms = x4_ms;
    x8_wa = x7_w1; x8_wb = x7_w1; x8_nb = false(1, NL); x8_st = false(1, NL); x8_first = false(1, NL); x8_end = false; x8_ms = x4_ms;
    x9_pa = fi(zeros(NS, NL), 0, 20, 0, F); x9_pb = x9_pa; x9_nb = false(1, NL); x9_st = false(1, NL); x9_first = false(1, NL); x9_end = false;
    x10_x = fi(zeros(NS, NL), 1, 21, 0, F); x10_pa = x9_pa; x10_pb = x9_pa;
    x10_nb = false(1, NL); x10_st = false(1, NL); x10_first = false(1, NL); x10_end = false;
    D = fi(zeros(NS, NL), 1, 22, 0, F); x11_df = D; x11_st = false(1, NL); x11_first = false(1, NL); x11_end = false;
    x12_bit = false(NS, NL); x12_st = false(1, NL); x12_first = false(1, NL); x12_end = false;
    crc = fi(zeros(NS, NL), 0, 24, 0, F); bits = false(112, NS, NL); x13_end = false;
    x14_pass = false(NS, NL); x14_hit = false(NF, NS, NL); x14_end = false;
    x14b_pass = false(NS, NL); x14b_fix = false(NS, NL); x14b_pos = zeros(NS, NL, 'uint8'); x14b_end = false;
    x15_any = false; x15_j = uint8(1); x15_k = uint8(1); x15_mask = fi(0, 0, 30, 0, F); x15_fmask = x15_mask;
    x15_fixed = false; x15_pos = uint8(0); x15_end = false;
    o_v = false; o_j = x15_j; o_k = x15_k; o_mask = x15_mask; o_fmask = x15_mask; o_fixed = false; o_bits = false(112, 1);
end

% ---- outputs come straight from registers
rec_valid = o_v; rec_lane = o_j; rec_shift = o_k; rec_bits = o_bits;
rec_onset = uint32(s_onset); rec_re = int64(s_re); rec_im = int64(s_im);
rec_p1 = uint32(s_p1); rec_p2 = uint32(s_p2); rec_np = uint16(s_np); rec_pass = uint32(o_mask);
rec_fix = uint32(o_fmask); rec_fixed = o_fixed;

% ---- 16: select the winning message (bits stay still: the next burst stores its first bit >= 16 clocks later)
o_v = x15_end && x15_any; o_j(:) = x15_j; o_k(:) = x15_k; o_mask(:) = x15_mask; o_fmask(:) = x15_fmask; o_fixed = x15_fixed;
sel = false(112, 1);
for j = 1:NL
    for k = 1:NS
        if x15_j == j && x15_k == k, sel = bits(:, k, j); end
    end
end
for i = 6:112                                % flip the wrong bit (x15_pos = 0 when nothing is fixed)
    sel(i) = sel(i) ~= (x15_pos == i);
end
o_bits = sel;

% ---- 15: first passing decoder, in lane then shift order; if none passed, the first fixable one
x15_any = false; x15_j(:) = 1; x15_k(:) = 1; x15_mask(:) = 0; x15_fmask(:) = 0; x15_fixed = false; x15_pos = uint8(0);
for j = NL:-1:1
    for k = NS:-1:1
        if x14b_fix(k, j)
            x15_any = true; x15_j(:) = j; x15_k(:) = k; x15_fixed = true; x15_pos = x14b_pos(k, j);
            x15_fmask = bitset(x15_fmask, NS * (j - 1) + k);
        end
    end
end
for j = NL:-1:1
    for k = NS:-1:1
        if x14b_pass(k, j)
            x15_any = true; x15_j(:) = j; x15_k(:) = k; x15_fixed = false; x15_pos = uint8(0);
            x15_mask = bitset(x15_mask, NS * (j - 1) + k);
        end
    end
end
x15_end = x14b_end;

% ---- 14b: fixable = the remainder matched one table entry; its position, by OR-ing (at most one entry matches)
for j = 1:NL
    for k = 1:NS
        f = false; pos = uint8(0);
        for i = 1:NF
            f = f || x14_hit(i, k, j);
            if x14_hit(i, k, j), pos = bitor(pos, uint8(i + 5)); end
        end
        x14b_fix(k, j) = f; x14b_pos(k, j) = pos;
    end
end
x14b_pass = x14_pass; x14b_end = x14_end;

% ---- 14: pass = CRC remainder 0 and DF 17 (10001) or 18 (10010)
for j = 1:NL
    for k = 1:NS
        df = bits(1, k, j) && ~bits(2, k, j) && ~bits(3, k, j) && (bits(4, k, j) ~= bits(5, k, j));
        x14_pass(k, j) = df && crc(k, j) == 0;
        for i = 1:NF
            x14_hit(i, k, j) = df && crc(k, j) == fi(SYN(i + 5), 0, 24, 0, F);
        end
    end
end
x14_end = x13_end;

% ---- 13: CRC and message shift register
for j = 1:NL
    if x12_st(j)
        for k = 1:NS
            c = crc(k, j);
            if x12_first(j), c(:) = 0; end
            fb = (bitget(c, 24) ~= 0) ~= x12_bit(k, j);
            c(:) = bitsll(c, 1);
            if fb, c(:) = bitxor(c, POLY); end
            crc(k, j) = c;
            bits(1:111, k, j) = bits(2:112, k, j);
            bits(112, k, j) = x12_bit(k, j);
        end
    end
end
x13_end = x12_end;

% ---- 12: bit decision
for j = 1:NL
    for k = 1:NS
        x12_bit(k, j) = x11_df(k, j) > 0;
    end
end
x12_st = x11_st; x12_first = x11_first; x12_end = x11_end;

% ---- 11: running difference. At a bit boundary the old bit gets its last part and D restarts with the new bit's first part
for j = 1:NL
    for k = 1:NS
        x11_df(k, j) = D(k, j) - x10_pb(k, j);
        if x10_nb(j)
            D(k, j) = x10_pa(k, j);
        else
            D(k, j) = D(k, j) + x10_x(k, j);
        end
    end
end
x11_st = x10_st; x11_first = x10_first; x11_end = x10_end;

% ---- 10: difference of this sample's two parts
for j = 1:NL
    for k = 1:NS
        x10_x(k, j) = x9_pa(k, j) - x9_pb(k, j);
    end
end
x10_pa = x9_pa; x10_pb = x9_pb; x10_nb = x9_nb; x10_st = x9_st; x10_first = x9_first; x10_end = x9_end;

% ---- 9: weight x strength
for j = 1:NL
    for k = 1:NS
        x9_pa(k, j) = x8_wa(j) * x8_ms(k);
        x9_pb(k, j) = x8_wb(j) * x8_ms(k);
    end
end
x9_nb = x8_nb; x9_st = x8_st; x9_first = x8_first; x9_end = x8_end;

% ---- 8: per-lane flags. wa / wb = weight of this sample in a first / second half-bit. A new bit can only start in slot 2.
for j = 1:NL
    h1 = x7_h1(j); h2 = x7_h2(j);
    split = h2 ~= h1;
    odd1 = bitget(h1, 1) ~= 0; odd2 = bitget(h2, 1) ~= 0;
    in1 = h1 >= 0 && h1 <= 223; in2 = h2 >= 0 && h2 <= 223;
    nb = x7_act && split && ~odd2 && h2 >= 0;
    wa = fi(0, 0, 4, 0, F); wb = fi(0, 0, 4, 0, F);
    if x7_act
        if in1 && ~odd1, wa(:) = x7_w1(j); elseif split && in2 && ~odd2, wa(:) = x7_w2(j); end
        if in1 && odd1, wb(:) = x7_w1(j); elseif split && in2 && odd2, wb(:) = x7_w2(j); end
    end
    x8_wa(j) = wa; x8_wb(j) = wb; x8_nb(j) = nb;
    x8_st(j) = nb && h2 >= 2 && h2 <= 224;
    x8_first(j) = h2 == 2;
end
x8_end = x7_end; x8_ms = x7_ms;

% ---- phase accumulators (x6 data); copy the totals out before the next burst can overwrite them
if x7_end
    s_re(:) = acc_re; s_im(:) = acc_im; s_p1(:) = p1; s_p2(:) = p2; s_np(:) = np;
end
if x6_end, s_onset(:) = onset; end
if x6_start
    acc_re(:) = x6_re; acc_im(:) = x6_im; p1(:) = x6_e1; p2(:) = x6_e2; np(:) = 1;
elseif x6_hit
    acc_re(:) = acc_re + x6_re; acc_im(:) = acc_im + x6_im; p1(:) = p1 + x6_e1; p2(:) = p2 + x6_e2; np(:) = np + 1;
end

% ---- 7: table lookup
q10 = fi(bitsll(fi(x6_q, 0, 9, 0, F), 3) + bitsll(fi(x6_q, 0, 9, 0, F), 1), 1, 10, 0, F);
ix = uint8(x6_p) + uint8(1);
for j = 1:NL
    x7_h1(j) = fi(HOFF(ix, 1, j), 1, 10, 0, F) + q10;
    x7_h2(j) = fi(HOFF(ix, 2, j), 1, 10, 0, F) + q10;
    x7_w1(j) = fi(W(ix, 1, j), 0, 4, 0, F);
    x7_w2(j) = fi(W(ix, 2, j), 0, 4, 0, F);
end
x7_act = x6_act; x7_end = x6_end; x7_ms = x6_ms;

% ---- 6: burst control
start = x5_hit && ~active;
act   = x5_hit || active;
if start, r(:) = 0; p(:) = 0; q(:) = 0; onset(:) = n; end
quiet = ~x5_hit && gap == 12;                % 13th quiet sample in a row: burst over, no record
last  = r == 289;
x6_act = act; x6_start = start; x6_hit = x5_hit; x6_end = act && last && ~quiet;
x6_p(:) = p; x6_q(:) = q;
x6_ms = x5_ms; x6_re = x5_re; x6_im = x5_im; x6_e1 = x5_e1; x6_e2 = x5_e2;
active = act && ~quiet && ~last;
if x5_hit || ~act, gap(:) = 0; else, gap(:) = gap + 1; end
if act
    r(:) = r + 1;
    if p == 11, p(:) = 0; q(:) = q + 1; else, p(:) = p + 1; end
end
if x5_v, n(:) = n + 1; end                   % sample number: starts with the first real sample

% ---- 5: threshold
x5_hit = x4_m > fi(thr, 0, 17, 0, F);        % the simple sum is at most 2*11*2048 = 45056, so thr fits
x5_ms = x4_ms; x5_re = x4_re; x5_im = x4_im; x5_e1 = x4_e1; x5_e2 = x4_e2; x5_v = x4_v;

% ---- 4: simple sum for the detector
x4_m(:) = x3_s(5) + x3_s(6);
x4_ms(1:4) = x3_s(1:4); x4_ms(5) = x3_s(5) + x3_s(6); x4_re = x3_re; x4_im = x3_im; x4_e1 = x3_e1; x4_e2 = x3_e2; x4_v = x3_v;

% ---- 3: strength; x1*conj(x2) and powers
for k = 1:6
    mx = fi(x2_mx(k), 0, 16, 0, F); mn = fi(x2_mn(k), 0, 16, 0, F);
    x3_s(k) = bitsll(mx, 3) + bitsll(mn, 1) + mn;
end
x3_re(:) = x2_p(1) + x2_p(2); x3_im(:) = x2_p(3) - x2_p(4);
x3_e1(:) = x2_p(5) + x2_p(6); x3_e2(:) = x2_p(7) + x2_p(8); x3_v = x2_v;

% ---- 2: max/min of |re|, |im|; products
for k = 1:6
    a = fi(abs(x1_re(k)), 0, 13, 0, F); b = fi(abs(x1_im(k)), 0, 13, 0, F);
    if a > b, x2_mx(k) = a; x2_mn(k) = b; else, x2_mx(k) = b; x2_mn(k) = a; end
end
x2_p(1) = x1_a1 * x1_a2; x2_p(2) = x1_b1 * x1_b2; x2_p(3) = x1_b1 * x1_a2; x2_p(4) = x1_a1 * x1_b2;
x2_p(5) = x1_a1 * x1_a1; x2_p(6) = x1_b1 * x1_b1; x2_p(7) = x1_a2 * x1_a2; x2_p(8) = x1_b2 * x1_b2;
x2_v = x1_v;

% ---- 1: phase shifts x1 + {1, j, -1, -j} x2, plus the two antennas alone
a1 = fi(i1, 1, 12, 0, F); b1 = fi(q1, 1, 12, 0, F); a2 = fi(i2, 1, 12, 0, F); b2 = fi(q2, 1, 12, 0, F);
x1_re(1) = a1 + a2; x1_im(1) = b1 + b2;
x1_re(2) = a1 - b2; x1_im(2) = b1 + a2;
x1_re(3) = a1 - a2; x1_im(3) = b1 - b2;
x1_re(4) = a1 + b2; x1_im(4) = b1 - a2;
x1_re(5) = a1;      x1_im(5) = b1;
x1_re(6) = a2;      x1_im(6) = b2;
x1_a1(:) = a1; x1_b1(:) = b1; x1_a2(:) = a2; x1_b2(:) = b2; x1_v = true;
end
