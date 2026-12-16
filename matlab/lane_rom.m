function [hoff, w] = lane_rom(lane_off)
%LANE_ROM  Constant tables for the demod lanes (evaluated at compile time via coder.const).
%   Sample r (relative to onset) covers [r-0.5, r+0.5). Half-bit h of lane j covers
%   [base_j + 1.2h, base_j + 1.2(h+1)), base_j = lane_off(j) + 19.2 (data starts at 8 us).
%   12 samples = exactly 10 half-bits, so with p = mod(r,12), q = floor(r/12):
%       half-bit index = hoff(p+1, s, j) + 10*q,   weight = w(p+1, s, j)   (s = 1, 2 slots)
%   All boundaries are multiples of 0.1 sample, so weights are integers 0..10 (tenths of a sample).
%   A slot with w = 0 still advances the bit counter (it marks a half-bit boundary).
NL = numel(lane_off);
hoff = zeros(12, 2, NL, 'int16');
w    = zeros(12, 2, NL, 'uint8');
for j = 1:NL
    base10 = round((lane_off(j) + 19.2) * 10);   % in tenths of a sample
    for p = 0:11
        A = 10 * p - 5 - base10;                 % sample start, tenths
        B = A + 10;                              % sample end
        h0 = floor(A / 12); h1 = floor(B / 12);  % a 10-tenth interval touches <= 2 half-bits (12 tenths)
        hoff(p + 1, 1, j) = h0;
        w(p + 1, 1, j)    = min(B, 12 * (h0 + 1)) - A;    % A >= 12*h0 by construction
        hoff(p + 1, 2, j) = h1;
        if h1 > h0
            w(p + 1, 2, j) = B - 12 * h1;
        end
    end
end
end
