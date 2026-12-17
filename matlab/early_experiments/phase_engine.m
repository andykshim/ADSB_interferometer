function [ev_valid, ev_onset, ev_re, ev_im, ev_p1, ev_p2, ev_np] = ...
    phase_engine(i1, q1, i2, q2, thr, win_len, qual_min)
%PHASE_ENGINE  Streaming per-message inter-channel correlator (one sample per call).
%   HDL Coder style: scalar inputs, persistent registers, fixed-size outputs.
%
%   For each burst: when |i1|+|q1|+|i2|+|q2| > thr in IDLE, open a window of
%   win_len samples. Inside the window, on "pulse" samples (same test), accumulate
%       acc += x1 * conj(x2)          (x = i + jq)
%       p1  += |x1|^2,  p2 += |x2|^2  (for correlation quality)
%   Preamble qualifier: if fewer than QUAL_MIN pulse samples arrive in the first
%   QUAL_LEN samples (5 us = preamble length), the window was a noise spike: abort
%   and re-arm without emitting.
%   End of burst: the window closes early after GAP_MAX samples with no pulse
%   (5 us). The longest silence inside a real message is the 3 us between the
%   preamble end (5 us) and the first data pulse (8 us), = 7.2 samples, so the
%   limit must clear that with margin (8 split many messages). Short replies
%   (Mode A/C, 56-bit Mode S) still free the engine quickly.
%   Only bursts of at least MIN_LEN samples (60 us) emit an event.
%   At window end, emit one event. Host computes phase = atan2(ev_im, ev_re).
%
%   x1*conj(x2) = (i1 i2 + q1 q2) + j (q1 i2 - i1 q2)

QUAL_LEN = 12;                                  % 5 us at 2.4 MSPS
QUAL_MIN = qual_min;                            % min pulse samples in first 5 us (0 = disabled); constant at codegen
GAP_MAX  = 12;                                  % 5 us of silence ends the burst (> 3 us preamble-data gap)
MIN_LEN  = 144;                                 % 60 us minimum to emit

persistent active cnt gap n onset acc_re acc_im p1 p2 np
if isempty(active)
    active = false; cnt = 0; gap = 0; n = 0; onset = 0;
    acc_re = 0; acc_im = 0; p1 = 0; p2 = 0; np = 0;
end

m   = abs(i1) + abs(q1) + abs(i2) + abs(q2);   % L1 magnitude: no sqrt in hardware
hit = m > thr;

pr  = i1 * i2 + q1 * q2;                        % products for this sample
pim = q1 * i2 - i1 * q2;
e1  = i1 * i1 + q1 * q1;
e2  = i2 * i2 + q2 * q2;

ev_valid = false; ev_onset = onset; ev_re = acc_re; ev_im = acc_im;
ev_p1 = p1; ev_p2 = p2; ev_np = np;

if active
    if hit
        acc_re = acc_re + pr; acc_im = acc_im + pim;
        p1 = p1 + e1; p2 = p2 + e2; np = np + 1;
        gap = 0;
    else
        gap = gap + 1;
    end
    if cnt == QUAL_LEN && np < QUAL_MIN
        active = false;                         % not a preamble: abort, no event
    elseif cnt == win_len - 1 || gap > GAP_MAX
        if cnt >= MIN_LEN                       % long enough to be a 112-bit message
            ev_valid = true; ev_onset = onset; ev_re = acc_re; ev_im = acc_im;
            ev_p1 = p1; ev_p2 = p2; ev_np = np;
        end
        active = false;
    end
    cnt = cnt + 1;
elseif hit
    active = true; cnt = 1; gap = 0; onset = n;
    acc_re = pr; acc_im = pim; p1 = e1; p2 = e2; np = 1;
end
n = n + 1;
end
