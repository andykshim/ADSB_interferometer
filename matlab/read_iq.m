function [i1, q1, i2, q2] = read_iq(f1, f2, start_s, dur_s)
%READ_IQ  Read a window of a matched rx1/rx2 SC16Q11 pair (2.4 MSPS).
%   Returns raw integer I/Q as double (range -2048..2047, NOT normalized), so
%   the same values feed the float and fixed-point models.
fs = 2.4e6;
n  = round(dur_s * fs);
off = round(start_s * fs) * 4;                 % 4 bytes per complex sample
[i1, q1] = rd(f1); [i2, q2] = rd(f2);
    function [ii, qq] = rd(f)
        fid = fopen(f, 'r', 'ieee-le'); assert(fid > 0, 'cannot open %s', f);
        fseek(fid, off, 'bof');
        x = fread(fid, [2, n], 'int16=>double');
        fclose(fid);
        ii = x(1, :).'; qq = x(2, :).';
    end
end
