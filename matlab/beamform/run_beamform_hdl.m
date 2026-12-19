% RUN_BEAMFORM_HDL  Run the 30-decoder model on real data (as compiled MEX) and save its records.
% Set PIPE = true for the pipelined version (default: the unpipelined reference), DUR_S to change the length. Compare with the Python sweep: check_beamform.py.
root = '\\wsl.localhost\Ubuntu-20.04\home\andyk\IE497';
addpath(fullfile(root, 'matlab'));      % read_iq, lane_rom
P    = '20261209T082030.830621876_20261209T082030.830621876_20261209T082214.997288543';
if ~exist('DUR_S', 'var'), DUR_S = 20; end
if ~exist('PIPE', 'var'), PIPE = false; end
[i1, q1, i2, q2] = read_iq(fullfile(root, 'adsb', 'dec09', [P '_rx1.dat']), fullfile(root, 'adsb', 'dec09', [P '_rx2.dat']), 0, DUR_S);
S   = @(a, b) 8 * max(abs(a), abs(b)) + 3 * min(abs(a), abs(b));
thr = int32(floor(3 * median(S(i1, q1) + S(i2, q2))));
Z = zeros(32, 1, 'int16');                            % a few zeros at the end flush the pipeline
I1 = [int16(i1); Z]; Q1 = [int16(q1); Z]; I2 = [int16(i2); Z]; Q2 = [int16(q2); Z];

mexdir = fullfile(tempdir, 'ie497_mex');             % build on C:, not on the WSL share
if ~exist(mexdir, 'dir'), mkdir(mexdir); end
t = coder.typeof(int16(0), [Inf 1]);
codegen('beamform_block', '-args', {t, t, t, t, int32(0), coder.Constant(PIPE)}, '-d', mexdir, '-o', fullfile(mexdir, 'beamform_block_mex'));
addpath(mexdir);
tic; [n, R, B] = beamform_block_mex(I1, Q1, I2, Q2, thr, PIPE);
fprintf('threshold %d, %d records, %.1f s\n', thr, n, toc);
R = R(1:n, :); B = B(:, 1:n);
hex = strings(n, 1);
for k = 1:n, hex(k) = string(upper(dec2hex(reshape(double(B(:, k)), 4, 28)' * [8; 4; 2; 1])')); end
T = array2table(R, 'VariableNames', {'onset', 'lane', 'shift', 'acc_re', 'acc_im', 'p1', 'p2', 'n_pulse', 'pass', 'fix', 'fixed'});
T.hex = hex;
tag = 'hdl'; if PIPE, tag = 'pipe'; end
writetable(T, fullfile(root, 'matlab', 'results', sprintf('beamform_%s_%gs.csv', tag, DUR_S)));
