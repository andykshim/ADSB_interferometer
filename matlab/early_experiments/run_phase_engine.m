% RUN_PHASE_ENGINE  Run the float phase engine on a window of real data and
% compare against the Python golden reference (analysis/results/chunk01.csv).
root  = '\\wsl.localhost\Ubuntu-20.04\home\andyk\IE497';
addpath(fullfile(root, 'matlab'));      % read_iq, lane_rom
P     = '20261209T082030.830621876_20261209T082030.830621876_20261209T082214.997288543';
f1    = fullfile(root, 'adsb', 'dec09', [P '_rx1.dat']);
f2    = fullfile(root, 'adsb', 'dec09', [P '_rx2.dat']);
golden = fullfile(root, 'analysis', 'results', 'chunk01.csv');
if ~exist('DUR_S', 'var'), DUR_S = 5; end   % seconds of data (sample loop is slow in MATLAB)
WIN   = 288;
if ~exist('QUAL_MIN', 'var'), QUAL_MIN = 0; end   % 0 = qualifier off (best: 94% vs 86% at 3)                      % 120 us at 2.4 MSPS

[i1, q1, i2, q2] = read_iq(f1, f2, 0, DUR_S);
L1  = abs(i1) + abs(q1) + abs(i2) + abs(q2);
thr = 6 * median(L1);             % host-side threshold (same factor as the Python detector)
fprintf('samples %d, threshold %.1f (L1, raw counts)\n', numel(i1), thr);

clear phase_engine
N = numel(i1); ev = zeros(0, 7); tic
for k = 1:N
    [v, on, re, im, p1, p2, np] = phase_engine(i1(k), q1(k), i2(k), q2(k), thr, WIN, QUAL_MIN);
    if v, ev(end+1, :) = [on re im p1 p2 np 0]; end %#ok<AGROW>
end
fprintf('%d events in %.1f s of MATLAB time\n', size(ev, 1), toc);
ev(:, 7) = atan2d(ev(:, 3), ev(:, 2));
T = array2table(ev, 'VariableNames', {'onset','acc_re','acc_im','p1','p2','n_pulse','phase_deg'});
writetable(T, fullfile(root, 'matlab', 'results', sprintf('phase_engine_float_%gs_q%d.csv', DUR_S, QUAL_MIN)));

% --- compare with Python golden reference: match by sample index ---
G = readtable(golden);
G = G(G.sample < DUR_S * 2.4e6 - WIN, :);
matched = 0; d = zeros(height(G), 1) * NaN;
for k = 1:height(G)
    [dist, j] = min(abs(T.onset - G.sample(k)));
    if dist <= 6
        matched = matched + 1;
        d(k) = mod(T.phase_deg(j) - G.phase_deg(k) + 180, 360) - 180;
    end
end
d = d(~isnan(d));
fprintf('[QUAL_MIN=%d] golden messages %d, matched %d (%.1f%%)\n', QUAL_MIN, height(G), matched, 100 * matched / height(G));
fprintf('phase difference MATLAB - Python: median |d| = %.2f deg, 95th pct = %.2f deg, max = %.2f deg\n', ...
    median(abs(d)), pct95(abs(d)), max(abs(d)));

function v = pct95(x)   % prctile needs the Statistics Toolbox (not installed)
x = sort(x); v = x(max(1, ceil(0.95 * numel(x))));
end
