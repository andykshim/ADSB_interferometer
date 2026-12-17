function [rec_valid, rec_onset, rec_lane, rec_bits, rec_re, rec_im, rec_p1, rec_p2, rec_np] = ...
    adsb_pipeline_hdl(i1, q1, i2, q2, thr)
%ADSB_PIPELINE_HDL  Integer (HDL-ready) version of adsb_pipeline.m. One sample per call.
%   Inputs : i1, q1, i2, q2  int16 (12-bit values, -2048..2047);  thr  int32 (L1 threshold, set by the host)
%   Outputs: one record per CRC-valid DF17/18 message (see adsb_pipeline.m). Fields are don't-care when ~rec_valid.
%
%   Differences from the float model:
%   - Lane weights come from constant tables (lane_rom.m): integer tenths, indexed by
%     p = r mod 12 and q = r div 12, kept as counters (no division in hardware).
%   - All arithmetic is integer, so the model is exact. Bit widths actually needed (to trim later):
%       L1 magnitude m      : 0..8192            -> 14 bits unsigned
%       half-bit energy     : <= 3 * 10 * 8192   -> 18 bits unsigned
%       acc_re / acc_im     : |.| <= 2*2048^2*290 -> 33 bits signed
%       p1 / p2             : <= 2*2048^2*290    -> 32 bits unsigned
%       r (0..289) 9 bits, p (0..11) 4 bits, q (0..24) 5 bits, gap 4 bits, n / onset 32 bits

NL       = 8;
LANE_OFF = [-0.9 -0.5 -0.1 0.3  -3.3 -2.9 -2.5 -2.1];
GAP_MAX  = uint8(12);
LANE_END = uint16(289);
CRC_POLY = uint32(16774153);                % 0xFFF409 (= 16774153; checked)
MASK24   = uint32(16777215);                % 0xFFFFFF
[HOFF, W] = coder.const(@lane_rom, LANE_OFF);

persistent active r p q gap n onset acc_re acc_im p1 p2 np
persistent cur eA eB crc bits
if isempty(active)
    active = false; r = uint16(0); p = uint8(0); q = uint8(0); gap = uint8(0);
    n = uint32(0); onset = uint32(0);
    acc_re = int64(0); acc_im = int64(0); p1 = uint32(0); p2 = uint32(0); np = uint16(0);
    cur = -ones(1, NL, 'int16'); eA = zeros(1, NL, 'uint32'); eB = zeros(1, NL, 'uint32');
    crc = zeros(1, NL, 'uint32'); bits = false(112, NL);
end

rec_valid = false; rec_onset = uint32(0); rec_lane = uint8(0); rec_bits = false(112, 1);
rec_re = int64(0); rec_im = int64(0); rec_p1 = uint32(0); rec_p2 = uint32(0); rec_np = uint16(0);

a1 = int32(i1); b1 = int32(q1); a2 = int32(i2); b2 = int32(q2);
m   = abs(a1) + abs(b1) + abs(a2) + abs(b2);
hit = m > thr;

if ~active && hit                            % ---- open a burst
    active = true; r = uint16(0); p = uint8(0); q = uint8(0); gap = uint8(0); onset = n;
    acc_re = int64(0); acc_im = int64(0); p1 = uint32(0); p2 = uint32(0); np = uint16(0);
    cur(:) = -1; eA(:) = 0; eB(:) = 0; crc(:) = 0; bits(:) = false;
end

if active
    % ---- phase accumulators
    if hit
        acc_re = acc_re + int64(a1 * a2 + b1 * b2);
        acc_im = acc_im + int64(b1 * a2 - a1 * b2);
        p1 = p1 + uint32(a1 * a1 + b1 * b1);
        p2 = p2 + uint32(a2 * a2 + b2 * b2);
        np = np + 1; gap = uint8(0);
    else
        gap = gap + 1;
    end

    % ---- lanes (two table slots per sample)
    mu = uint32(m);
    for j = 1:NL
        for s = 1:2
            h = HOFF(p + 1, s, j) + int16(10) * int16(q);
            if h >= 0
                bi = bitshift(h, -1);                    % h >= 0, so this is floor(h/2)
                if bi > cur(j)                           % new bit: finalize the previous one
                    if cur(j) >= 0 && cur(j) <= 111
                        bit = eA(j) > eB(j);
                        bits(cur(j) + 1, j) = bit;
                        fb = bitxor(bitand(bitshift(crc(j), -23), uint32(1)), uint32(bit));
                        crc(j) = bitand(bitshift(crc(j), 1), MASK24);
                        if fb == 1, crc(j) = bitxor(crc(j), CRC_POLY); end
                    end
                    cur(j) = bi; eA(j) = uint32(0); eB(j) = uint32(0);
                end
                if h <= 223 && W(p + 1, s, j) > 0
                    if bitand(h, int16(1)) == 0
                        eA(j) = eA(j) + uint32(W(p + 1, s, j)) * mu;
                    else
                        eB(j) = eB(j) + uint32(W(p + 1, s, j)) * mu;
                    end
                end
            end
        end
    end

    % ---- end of burst
    if gap > GAP_MAX
        active = false;
    elseif r == LANE_END
        for j = 1:NL
            df = uint8(bits(1, j)) * 16 + uint8(bits(2, j)) * 8 + uint8(bits(3, j)) * 4 + ...
                 uint8(bits(4, j)) * 2 + uint8(bits(5, j));
            if ~rec_valid && cur(j) >= 112 && crc(j) == 0 && (df == 17 || df == 18)
                rec_valid = true; rec_lane = uint8(j); rec_bits = bits(:, j);
            end
        end
        rec_onset = onset; rec_re = acc_re; rec_im = acc_im;
        rec_p1 = p1; rec_p2 = p2; rec_np = np;
        active = false;
    end

    % ---- counters: r, and p = r mod 12, q = r div 12
    r = r + 1;
    if p == 11, p = uint8(0); q = q + 1; else, p = p + 1; end
end
n = n + 1;
end
