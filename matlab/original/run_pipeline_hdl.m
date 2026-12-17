% RUN_PIPELINE_HDL  Run the integer (HDL-ready) pipeline and check it against the float model's records.
root  = '\\wsl.localhost\Ubuntu-20.04\home\andyk\IE497';
addpath(fullfile(root, 'matlab'));      % read_iq, lane_rom
P     = '20261209T082030.830621876_20261209T082030.830621876_20261209T082214.997288543';
f1    = fullfile(root, 'adsb', 'dec09', [P '_rx1.dat']);
f2    = fullfile(root, 'adsb', 'dec09', [P '_rx2.dat']);
if ~exist('DUR_S', 'var'), DUR_S = 5; end
LANE_OFF = [-0.9 -0.5 -0.1 0.3  -3.3 -2.9 -2.5 -2.1];

[i1, q1, i2, q2] = read_iq(f1, f2, 0, DUR_S);
thr = int32(floor(6 * median(abs(i1) + abs(q1) + abs(i2) + abs(q2))));
I1 = int16(i1); Q1 = int16(q1); I2 = int16(i2); Q2 = int16(q2);
fprintf('samples %d, threshold %d\n', numel(I1), thr);

clear adsb_pipeline_hdl
N = numel(I1); R = zeros(0, 8); H = strings(0, 1); tic
for k = 1:N
    [v, on, ln, bits, re, im, p1, p2, np] = adsb_pipeline_hdl(I1(k), Q1(k), I2(k), Q2(k), thr);
    if v
        R(end+1, :) = [double(on), double(ln), double(re), double(im), double(p1), double(p2), double(np), 0]; %#ok<AGROW>  % convert each: [uint32, int64,...] would cast all to uint32
        H(end+1, 1) = string(upper(dec2hex(reshape(double(bits), 4, 28)' * [8; 4; 2; 1])')); %#ok<AGROW>
    end
end
fprintf('%d records in %.1f s of MATLAB time\n', size(R, 1), toc);
T = array2table(R(:, 1:7), 'VariableNames', {'onset', 'lane', 'acc_re', 'acc_im', 'p1', 'p2', 'n_pulse'});
T.sample = T.onset + LANE_OFF(T.lane)'; T.hex = H; T.phase_deg = atan2d(T.acc_im, T.acc_re);
writetable(T, fullfile(root, 'matlab', 'results', sprintf('pipeline_hdl_%gs.csv', DUR_S)));

% ---- compare with the float model (same data, same threshold)
F = readtable(fullfile(root, 'matlab', 'results', sprintf('pipeline_float_%gs.csv', DUR_S)), 'TextType', 'string');
key = @(t) t.onset * 10 + t.lane;
[~, iF, iT] = intersect(key(F), key(T));
same_hex = all(F.hex(iF) == T.hex(iT));
same_acc = all(F.acc_re(iF) == T.acc_re(iT) & F.acc_im(iF) == T.acc_im(iT) & ...
               F.p1(iF) == T.p1(iT) & F.p2(iF) == T.p2(iT) & F.n_pulse(iF) == T.n_pulse(iT));
fprintf('float records %d, integer records %d, same (onset,lane) %d\n', height(F), height(T), numel(iF));
fprintf('identical message bits: %d, identical accumulators: %d\n', same_hex, same_acc);
onlyF = setdiff(key(F), key(T)); onlyT = setdiff(key(T), key(F));
fprintf('only in float: %d, only in integer: %d\n', numel(onlyF), numel(onlyT));
