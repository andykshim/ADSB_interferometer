% TB_ADSB_BEAMFORM_PIPE  Test bench for HDL Coder: 5 ms of real data chosen for its many messages.
% HDL Coder records every input/output of adsb_beamform_pipe here and turns them into HDL test vectors.
root = '\\wsl.localhost\Ubuntu-20.04\home\andyk\IE497';
addpath(fullfile(root, 'matlab'));      % read_iq, lane_rom
P    = '20261209T082030.830621876_20261209T082030.830621876_20261209T082214.997288543';
N = 12000; START = 20243506;                % first sample of the window
[i1, q1, i2, q2] = read_iq(fullfile(root, 'adsb', 'dec09', [P '_rx1.dat']), ...
                           fullfile(root, 'adsb', 'dec09', [P '_rx2.dat']), START / 2.4e6, N / 2.4e6);
thr = int32(1416);                         % 3 x median strength over the 20 s reference run
I1 = int16(i1); Q1 = int16(q1); I2 = int16(i2); Q2 = int16(q2);
nrec = 0;
for k = 1:numel(I1)
    [v, on, ln, sh] = adsb_beamform_pipe(I1(k), Q1(k), I2(k), Q2(k), thr);
    if v
        nrec = nrec + 1;
        fprintf('record %d: onset %d lane %d shift %d\n', nrec, START + double(on), ln, sh);
    end
end
fprintf('tb: %d records\n', nrec);
