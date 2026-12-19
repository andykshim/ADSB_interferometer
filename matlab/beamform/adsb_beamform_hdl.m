function [rec_valid, rec_onset, rec_lane, rec_shift, rec_bits, rec_re, rec_im, rec_p1, rec_p2, rec_np, rec_pass, rec_fix, rec_fixed] = ...
    adsb_beamform_hdl(i1, q1, i2, q2, thr)
%ADSB_BEAMFORM_HDL  Integer (HDL-ready) ADS-B decoder with 4-shift beamforming. One sample per call. NOT pipelined:
%   this is the functional reference for the pipelined version.
%   Inputs : i1, q1, i2, q2  int16 (12-bit values);  thr  int32 = floor(3 * median strength), set by the host
%   Outputs: one record per CRC-valid DF17/18 message. Fields are don't-care when ~rec_valid.
%
%   Differences from adsb_pipeline_hdl.m (the original design):
%   - Strength S(x) = max(|I|,|Q|) + 3/8 min(|I|,|Q|), computed as the integer 8 max + 3 min (so thr is in that scale too).
%   - 4 fixed phase shifts: each decodes S(x1 + e^{j theta} x2), theta = 0/90/180/270 deg (swap/negate only).
%     The burst detector still uses the simple sum S(x1) + S(x2).
%   - Group 5 decodes the simple sum S(x1) + S(x2), i.e. NO beamforming. It is the built-in baseline: same bursts, same
%     start times, same everything else.
%   - 6 start-time lanes x 5 groups = 30 decoders. The first one that passes (lane order, then group order) is reported.
%   - rec_pass has one bit per decoder: bit 5*(lane-1) + (shift-1) = 1 if that decoder passed. A message was found without
%     beamforming if any group 5 bit is set, and with beamforming if any group 1-4 bit is set.
%   - 1-bit error correction: a decoder whose DF reads 17/18 but whose CRC remainder is not 0 is "fixable" if the
%     remainder equals that of a single wrong bit at position 6..112 (syn_rom; the DF bits are never changed).
%     rec_fix = mask of fixable decoders (same bit numbering as rec_pass). The reported message is the first exact pass;
%     if there is none, the first fixable decoder, with its bit flipped, and rec_fixed = true.
%   Bit widths needed: strength <= 11*4096 = 45056 (16 bits unsigned); half-bit energy <= 12*45056 = 540672 (20 bits).

NS       = 5;                               % groups: 4 phase shifts + the simple sum
LANE_OFF = [-0.3 -0.7 0.1 0.9 -0.9 -3.1];   % start times in samples from the detector trigger (picked in analysis/explore/hw_sweep)
NL       = numel(LANE_OFF);
GAP_MAX  = uint8(12);
LANE_END = uint16(289);
CRC_POLY = uint32(16774153);                % 0xFFF409
MASK24   = uint32(16777215);                % 0xFFFFFF
[HOFF, W] = coder.const(@lane_rom, LANE_OFF);
SYN = coder.const(syn_rom());

persistent active r p q gap n onset acc_re acc_im p1 p2 np
persistent cur eA eB crc bits
if isempty(active)
    active = false; r = uint16(0); p = uint8(0); q = uint8(0); gap = uint8(0);
    n = uint32(0); onset = uint32(0);
    acc_re = int64(0); acc_im = int64(0); p1 = uint32(0); p2 = uint32(0); np = uint16(0);
    cur = -ones(1, NL, 'int16');            % bit index: the same for all shifts of a lane
    eA = zeros(NS, NL, 'uint32'); eB = zeros(NS, NL, 'uint32');
    crc = zeros(NS, NL, 'uint32'); bits = false(112, NS, NL);
end

rec_valid = false; rec_onset = uint32(0); rec_lane = uint8(0); rec_shift = uint8(0); rec_bits = false(112, 1);
rec_re = int64(0); rec_im = int64(0); rec_p1 = uint32(0); rec_p2 = uint32(0); rec_np = uint16(0); rec_pass = uint32(0);
rec_fix = uint32(0); rec_fixed = false;

a1 = int32(i1); b1 = int32(q1); a2 = int32(i2); b2 = int32(q2);
m   = strength(a1, b1) + strength(a2, b2);
hit = m > thr;

ms = zeros(1, NS, 'uint32');                % strength of x1 + e^{j theta} x2
ms(1) = uint32(strength(a1 + a2, b1 + b2)); %   0 deg
ms(2) = uint32(strength(a1 - b2, b1 + a2)); %  90 deg
ms(3) = uint32(strength(a1 - a2, b1 - b2)); % 180 deg
ms(4) = uint32(strength(a1 + b2, b1 - a2)); % 270 deg
ms(5) = uint32(m);                          % simple sum (no beamforming)

if ~active && hit                            % ---- open a burst
    active = true; r = uint16(0); p = uint8(0); q = uint8(0); gap = uint8(0); onset = n;
    acc_re = int64(0); acc_im = int64(0); p1 = uint32(0); p2 = uint32(0); np = uint16(0);
    cur(:) = -1; eA(:) = 0; eB(:) = 0; crc(:) = 0; bits(:) = false;
end

if active
    % ---- phase accumulators (for AoA)
    if hit
        acc_re = acc_re + int64(a1 * a2 + b1 * b2);
        acc_im = acc_im + int64(b1 * a2 - a1 * b2);
        p1 = p1 + uint32(a1 * a1 + b1 * b1);
        p2 = p2 + uint32(a2 * a2 + b2 * b2);
        np = np + 1; gap = uint8(0);
    else
        gap = gap + 1;
    end

    % ---- decoders
    for j = 1:NL
        for s = 1:2                                      % two table slots per sample
            h = HOFF(p + 1, s, j) + int16(10) * int16(q);
            if h >= 0
                bi = bitshift(h, -1);
                newbit = bi > cur(j);
                store  = newbit && cur(j) >= 0 && cur(j) <= 111;
                for k = 1:NS
                    if store                             % finalize the previous bit
                        bit = eA(k, j) > eB(k, j);
                        bits(cur(j) + 1, k, j) = bit;
                        fb = bitxor(bitand(bitshift(crc(k, j), -23), uint32(1)), uint32(bit));
                        crc(k, j) = bitand(bitshift(crc(k, j), 1), MASK24);
                        if fb == 1, crc(k, j) = bitxor(crc(k, j), CRC_POLY); end
                    end
                    if newbit, eA(k, j) = uint32(0); eB(k, j) = uint32(0); end
                    if h <= 223
                        if bitand(h, int16(1)) == 0
                            eA(k, j) = eA(k, j) + uint32(W(p + 1, s, j)) * ms(k);
                        else
                            eB(k, j) = eB(k, j) + uint32(W(p + 1, s, j)) * ms(k);
                        end
                    end
                end
                if newbit, cur(j) = bi; end
            end
        end
    end

    % ---- end of burst
    if gap > GAP_MAX
        active = false;
    elseif r == LANE_END
        fj = uint8(0); fk = uint8(0); fpos = 0;           % first fixable decoder and its wrong bit
        for j = 1:NL
            for k = 1:NS
                df = uint8(bits(1, k, j)) * 16 + uint8(bits(2, k, j)) * 8 + uint8(bits(3, k, j)) * 4 + ...
                     uint8(bits(4, k, j)) * 2 + uint8(bits(5, k, j));
                if cur(j) >= 112 && (df == 17 || df == 18)
                    if crc(k, j) == 0
                        rec_pass = bitset(rec_pass, NS * (j - 1) + k);
                        if ~rec_valid
                            rec_valid = true; rec_lane = uint8(j); rec_shift = uint8(k); rec_bits = bits(:, k, j);
                        end
                    else
                        for i = 6:112
                            if crc(k, j) == SYN(i)
                                rec_fix = bitset(rec_fix, NS * (j - 1) + k);
                                if fj == 0, fj = uint8(j); fk = uint8(k); fpos = i; end
                            end
                        end
                    end
                end
            end
        end
        if ~rec_valid && fj > 0
            rec_valid = true; rec_fixed = true; rec_lane = fj; rec_shift = fk;
            rec_bits = bits(:, fk, fj); rec_bits(fpos) = ~rec_bits(fpos);
        end
        rec_onset = onset; rec_re = acc_re; rec_im = acc_im;
        rec_p1 = p1; rec_p2 = p2; rec_np = np;
        active = false;
    end

    r = r + 1;
    if p == 11, p = uint8(0); q = q + 1; else, p = p + 1; end
end
n = n + 1;
end

function s = strength(re, im)
% 8*max + 3*min of |re|, |im| (alpha-max-beta-min with beta/alpha = 3/8)
a = abs(re); b = abs(im);
if a > b, mx = a; mn = b; else, mx = b; mn = a; end
s = bitshift(mx, 3) + bitshift(mn, 1) + mn;
end
