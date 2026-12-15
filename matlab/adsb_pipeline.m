function [rec_valid, rec_onset, rec_lane, rec_bits, rec_re, rec_im, rec_p1, rec_p2, rec_np] = ...
    adsb_pipeline(i1, q1, i2, q2, thr)
%ADSB_PIPELINE  Full streaming ADS-B decoder + inter-channel phase (one sample per call).
%   HDL Coder style: scalar inputs, persistent registers, fixed-size outputs.
%   Float model (step 5c). The fractional lane weights are computed inline here.
%   For HDL they become constant ROMs indexed by (lane, (r - onset) mod 12).
%
%   Per burst:
%     detector  : L1 = |i1|+|q1|+|i2|+|q2| > thr opens a burst; > GAP_MAX samples with no
%                 pulse closes it (no record); the burst ends at r = LANE_END.
%     phase     : on pulse samples, acc += x1*conj(x2), p1 += |x1|^2, p2 += |x2|^2.
%     8 lanes   : lane j assumes the message starts at onset + LANE_OFF(j) (fractional samples),
%                 integrates L1 over each 0.5 us half-bit (box weights), decides bit = first > second,
%                 shifts the bit into a 112-bit register and a bit-serial CRC-24.
%     record    : at r = LANE_END, if any lane has DF in {17,18} and CRC remainder 0 → emit
%                 {onset, lane, 112 bits, acc_re, acc_im, p1, p2, n_pulse} from the first passing lane.
%   Outputs other than rec_valid are don't-care when rec_valid is false.

NL       = 8;
LANE_OFF = [-0.9 -0.5 -0.1 0.3  -3.3 -2.9 -2.5 -2.1];   % 4 lanes + the same 4 shifted -2.4 (trigger on preamble pulse 2)
SPU      = 2.4;                                         % samples per microsecond
HB       = 1.2;                                         % half-bit width in samples
DATA0    = 8 * SPU;                                     % data bits start 8 us after message start
GAP_MAX  = 12;                                          % 5 us silence ends a burst (> 3 us preamble-data gap)
LANE_END = 289;                                         % all lanes have finished bit 111 by here
CRC_POLY = uint32(hex2dec('FFF409'));                   % Mode S generator 0x1FFF409 without the x^24 term
MASK24   = uint32(hex2dec('FFFFFF'));

persistent active r gap n onset acc_re acc_im p1 p2 np
persistent cur eA eB crc bits
if isempty(active)
    active = false; r = 0; gap = 0; n = 0; onset = 0;
    acc_re = 0; acc_im = 0; p1 = 0; p2 = 0; np = 0;
    cur = -ones(1, NL); eA = zeros(1, NL); eB = zeros(1, NL);
    crc = zeros(1, NL, 'uint32'); bits = false(112, NL);
end

rec_valid = false; rec_onset = 0; rec_lane = 0; rec_bits = false(112, 1);
rec_re = 0; rec_im = 0; rec_p1 = 0; rec_p2 = 0; rec_np = 0;

m   = abs(i1) + abs(q1) + abs(i2) + abs(q2);
hit = m > thr;

if ~active && hit                                       % ---- open a burst
    active = true; r = 0; gap = 0; onset = n;
    acc_re = 0; acc_im = 0; p1 = 0; p2 = 0; np = 0;
    cur(:) = -1; eA(:) = 0; eB(:) = 0; crc(:) = 0; bits(:) = false;
end

if active
    % ---- phase accumulators
    if hit
        acc_re = acc_re + (i1 * i2 + q1 * q2);
        acc_im = acc_im + (q1 * i2 - i1 * q2);
        p1 = p1 + (i1 * i1 + q1 * q1);
        p2 = p2 + (i2 * i2 + q2 * q2);
        np = np + 1; gap = 0;
    else
        gap = gap + 1;
    end

    % ---- lanes: this sample covers [r-0.5, r+0.5) relative to onset
    for j = 1:NL
        base = LANE_OFF(j) + DATA0;                     % start of half-bit 0 for this lane
        a = r - 0.5 - base;  b = r + 0.5 - base;
        h0 = floor(a / HB);  h1 = floor(b / HB);        % a 1-sample interval touches <= 2 half-bits
        for h = h0:h1
            if h >= 0
                bi = floor(h / 2);
                if bi > cur(j)                          % entering a new bit: finalize the previous one
                    if cur(j) >= 0 && cur(j) <= 111
                        bit = eA(j) > eB(j);
                        bits(cur(j) + 1, j) = bit;
                        fb  = bitxor(bitand(bitshift(crc(j), -23), uint32(1)), uint32(bit));
                        crc(j) = bitand(bitshift(crc(j), 1), MASK24);
                        if fb, crc(j) = bitxor(crc(j), CRC_POLY); end
                    end
                    cur(j) = bi; eA(j) = 0; eB(j) = 0;
                end
                if h <= 223
                    w = min(b, HB * (h + 1)) - max(a, HB * h);   % overlap of sample with half-bit h
                    if mod(h, 2) == 0, eA(j) = eA(j) + w * m; else, eB(j) = eB(j) + w * m; end
                end
            end
        end
    end

    % ---- end of burst
    if gap > GAP_MAX
        active = false;                                 % too short for a 112-bit message: no record
    elseif r == LANE_END
        for j = 1:NL
            df = bits(1:5, j)' * [16; 8; 4; 2; 1];
            if cur(j) >= 112 && crc(j) == 0 && (df == 17 || df == 18) && ~rec_valid
                rec_valid = true; rec_lane = j; rec_bits = bits(:, j);
            end
        end
        rec_onset = onset; rec_re = acc_re; rec_im = acc_im;
        rec_p1 = p1; rec_p2 = p2; rec_np = np;
        active = false;
    end
    r = r + 1;
end
n = n + 1;
end
