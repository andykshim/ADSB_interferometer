function [nrec, R, B] = beamform_block(I1, Q1, I2, Q2, thr, PIPE) %#codegen
%BEAMFORM_BLOCK  Feed a block of samples through adsb_beamform_hdl (PIPE = false) or adsb_beamform_pipe (true) and collect its records (compiled to MEX for speed).
%   R(k,:) = [onset lane shift acc_re acc_im p1 p2 n_pulse pass fix fixed], B(:,k) = 112 message bits.
MAXR = 8000;
R = zeros(MAXR, 11); B = false(112, MAXR); nrec = 0;
for k = 1:numel(I1)
    if PIPE
        [v, on, ln, sh, bits, re, im, p1, p2, np, ps, fx, fd] = adsb_beamform_pipe(I1(k), Q1(k), I2(k), Q2(k), thr);
    else
        [v, on, ln, sh, bits, re, im, p1, p2, np, ps, fx, fd] = adsb_beamform_hdl(I1(k), Q1(k), I2(k), Q2(k), thr);
    end
    if v && nrec < MAXR
        nrec = nrec + 1;
        R(nrec, :) = [double(on) double(ln) double(sh) double(re) double(im) double(p1) double(p2) double(np) double(ps) double(fx) double(fd)];
        B(:, nrec) = bits;
    end
end
end
