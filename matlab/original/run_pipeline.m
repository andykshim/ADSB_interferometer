% RUN_PIPELINE  Run the float streaming pipeline (adsb_pipeline.m) on real data and
% compare its records with the Python golden reference and with lane_experiment's
% 4+4 decodes (which used the same lanes on separately detected onsets).
root  = '\\wsl.localhost\Ubuntu-20.04\home\andyk\IE497';
addpath(fullfile(root, 'matlab'));      % read_iq, lane_rom
P     = '20261209T082030.830621876_20261209T082030.830621876_20261209T082214.997288543';
f1    = fullfile(root, 'adsb', 'dec09', [P '_rx1.dat']);
f2    = fullfile(root, 'adsb', 'dec09', [P '_rx2.dat']);
if ~exist('DUR_S', 'var'), DUR_S = 5; end
LANE_OFF = [-0.9 -0.5 -0.1 0.3  -3.3 -2.9 -2.5 -2.1];   % must match adsb_pipeline.m

[i1, q1, i2, q2] = read_iq(f1, f2, 0, DUR_S);
thr = 6 * median(abs(i1) + abs(q1) + abs(i2) + abs(q2));
fprintf('samples %d, threshold %.1f\n', numel(i1), thr);

clear adsb_pipeline
N = numel(i1); R = zeros(0, 8); H = strings(0, 1); tic
for k = 1:N
    [v, on, ln, bits, re, im, p1, p2, np] = adsb_pipeline(i1(k), q1(k), i2(k), q2(k), thr);
    if v
        R(end+1, :) = [on + LANE_OFF(ln), on, ln, re, im, p1, p2, np]; %#ok<AGROW>
        H(end+1, 1) = string(upper(dec2hex(reshape(double(bits), 4, 28)' * [8; 4; 2; 1])')); %#ok<AGROW>
    end
end
fprintf('%d records in %.1f s of MATLAB time\n', size(R, 1), toc);
T = array2table(R, 'VariableNames', {'sample', 'onset', 'lane', 'acc_re', 'acc_im', 'p1', 'p2', 'n_pulse'});
T.hex = H;
T.phase_deg = atan2d(T.acc_im, T.acc_re);
writetable(T, fullfile(root, 'matlab', 'results', sprintf('pipeline_float_%gs.csv', DUR_S)));

% ---- compare with golden (Python)
G = readtable(fullfile(root, 'analysis', 'results', 'chunk01.csv'), 'TextType', 'string');
G = G(G.sample > 20 & G.sample < N - 330, :);
hit = false(height(G), 1); dph = nan(height(G), 1);
for g = 1:height(G)
    m = find(T.hex == G.hex(g) & abs(T.sample - G.sample(g)) < 10, 1);
    if ~isempty(m)
        hit(g) = true;
        dph(g) = mod(T.phase_deg(m) - G.phase_deg(g) + 180, 360) - 180;
    end
end
d = abs(dph(hit)); d = sort(d);
fprintf('golden %d, recovered %d (%.1f%%), records not in golden %d\n', height(G), nnz(hit), ...
    100 * nnz(hit) / height(G), height(T) - nnz(hit));
fprintf('phase vs golden: median %.2f deg, p95 %.2f deg\n', median(d), d(max(1, ceil(0.95 * numel(d)))));

% ---- compare with lane_experiment 4+4 decodes (same lanes, separately detected onsets)
lf = fullfile(root, 'matlab', 'results', sprintf('lane_decodes_4+4lanes_%gs.csv', 20));
if isfile(lf)
    L = readtable(lf, 'TextType', 'string'); L = L(L.sample < N - 330, :);
    same = arrayfun(@(k) any(T.hex == L.hex(k) & abs(T.sample - L.sample(k)) < 10), 1:height(L));
    fprintf('lane_experiment 4+4 decodes in window: %d, also produced by pipeline: %d\n', height(L), nnz(same));
end
