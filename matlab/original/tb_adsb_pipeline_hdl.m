% TB_ADSB_PIPELINE_HDL  Test bench for HDL Coder: 50 ms of real data (9 messages).
% HDL Coder runs this, records every input/output of adsb_pipeline_hdl, and turns
% them into HDL test-bench vectors. Expected: 9 records, matching pipeline_hdl_5s.csv.
root = '\\wsl.localhost\Ubuntu-20.04\home\andyk\IE497';
addpath(fullfile(root, 'matlab'));      % read_iq, lane_rom
P    = '20261209T082030.830621876_20261209T082030.830621876_20261209T082214.997288543';
[i1, q1, i2, q2] = read_iq(fullfile(root, 'adsb', 'dec09', [P '_rx1.dat']), ...
                           fullfile(root, 'adsb', 'dec09', [P '_rx2.dat']), 0, 0.05);
thr = int32(426);                    % same threshold as the 5 s reference run
I1 = int16(i1); Q1 = int16(q1); I2 = int16(i2); Q2 = int16(q2);
nrec = 0;
for k = 1:numel(I1)
    [v, on, ln] = adsb_pipeline_hdl(I1(k), Q1(k), I2(k), Q2(k), thr);
    if v
        nrec = nrec + 1;
        fprintf('record %d: onset %d lane %d\n', nrec, on, ln);
    end
end
fprintf('tb: %d records\n', nrec);
