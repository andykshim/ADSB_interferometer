% LANE_EXPERIMENT  How many demodulation lanes (start-offset guesses) does the
% hardware need?
%
% For each burst onset found by the hardware-style detector (phase_engine.m),
% run N lanes. Each lane assumes the message starts at onset + offset
% (fractional samples), demodulates 112 bits from the L1 magnitude
% |i1|+|q1|+|i2|+|q2|, and checks DF17/18 + CRC. A burst is decoded if any lane
% passes. Count how many golden (Python) messages are recovered for N = 1..8,
% plus a dense 51-lane reference.
%
% Demod per lane (HW-friendly): half-bit energy = sum of samples weighted by
% how much of each sample's 1-sample-wide interval overlaps the 0.5 us
% (1.2-sample) half-bit window. For a fixed lane offset these weights are
% constants that repeat every 5 bits (12 samples).

root   = '\\wsl.localhost\Ubuntu-20.04\home\andyk\IE497';
addpath(fullfile(root, 'matlab'));      % read_iq, lane_rom
P      = '20261209T082030.830621876_20261209T082030.830621876_20261209T082214.997288543';
f1     = fullfile(root, 'adsb', 'dec09', [P '_rx1.dat']);
f2     = fullfile(root, 'adsb', 'dec09', [P '_rx2.dat']);
if ~exist('DUR_S', 'var'), DUR_S = 20; end
FS = 2.4e6; SPU = 2.4;

[i1, q1, i2, q2] = read_iq(f1, f2, 0, DUR_S);
L1 = abs(i1) + abs(q1) + abs(i2) + abs(q2);
if ~exist('QUAL_MIN', 'var'), QUAL_MIN = 0; end   % 0 = qualifier off (best: 94% vs 86% at 3)
E  = readtable(fullfile(root, 'matlab', 'results', sprintf('phase_engine_float_%gs_q%d.csv', DUR_S, QUAL_MIN)));
onsets = E.onset;                                    % 0-based sample index
onsets = onsets(onsets > 10 & onsets + 330 < numel(L1));
G = readtable(fullfile(root, 'analysis', 'results', 'chunk01.csv'), 'TextType', 'string');
G = G(G.sample > 20 & G.sample < numel(L1) - 330, :);
fprintf('%d detector onsets, %d golden messages in %g s\n', numel(onsets), height(G), DUR_S);

% lane configurations: N lanes evenly spread over the measured start range.
% Measured relative to THIS detector's onset (L1 threshold): valid starts at
% about -1.1..+0.5 samples (centre -0.3), plus a small group ~2.4 samples
% earlier (detector triggered on the 2nd preamble pulse).
CENTER = -0.3; SPAN = 1.6;
configs = cell(1, 10);
for N = 1:8
    s = SPAN / N;
    configs{N} = CENTER + s * ((0:N-1) - (N-1)/2);
end
configs{9}  = [configs{4}, configs{4} - 2.4];        % 4 lanes + 4 lanes for "triggered on pulse 2"
configs{10} = -4:0.1:2;                              % dense reference
names = [compose("%d lanes", 1:8), "4+4 lanes", "dense (61)"];

res = zeros(numel(configs), 3);
for c = 1:numel(configs)
    offs = configs{c};
    hexes = strings(0, 1); samp = zeros(0, 1);
    for k = 1:numel(onsets)
        pass = false(1, numel(offs)); B = false(112, numel(offs));
        for j = 1:numel(offs)
            b = demod_lane(L1, onsets(k) + offs(j), SPU);
            B(:, j) = b;
            df = b(1:5)' * [16; 8; 4; 2; 1];
            pass(j) = (df == 17 || df == 18) && crc_ok(b);
        end
        if any(pass)
            jj = find(pass); j = jj(ceil(numel(jj) / 2));
            hexes(end+1, 1) = bits2hex(B(:, j)); %#ok<AGROW>
            samp(end+1, 1) = onsets(k) + offs(j); %#ok<AGROW>
        end
    end
    % match against golden by message content and position
    hit = false(height(G), 1);
    for g = 1:height(G)
        m = find(hexes == G.hex(g));
        hit(g) = any(abs(samp(m) - G.sample(g)) < 10);
    end
    extra = numel(hexes) - nnz(hit);
    writetable(table(samp, hexes, 'VariableNames', {'sample', 'hex'}), ...
        fullfile(root, 'matlab', 'results', sprintf('lane_decodes_%s_%gs.csv', replace(names(c), ' ', ''), DUR_S)));
    res(c, :) = [numel(hexes), nnz(hit), extra];
    fprintf('%-11s offsets [%s]\n            decoded %4d | golden recovered %4d / %d (%.1f%%) | not in golden %d\n', ...
        names(c), strjoin(compose('%+.2f', offs(1:min(end, 8))), ' '), numel(hexes), nnz(hit), height(G), ...
        100 * nnz(hit) / height(G), extra);
end
T = table(names', cellfun(@numel, configs)', res(:, 1), 100 * res(:, 1) / res(end, 1), res(:, 2), 100 * res(:, 2) / height(G), res(:, 3), ...
    'VariableNames', {'config', 'n_lanes', 'decoded', 'pct_of_dense', 'golden_recovered', 'pct_golden', 'not_in_golden'});
disp(T)
writetable(T, fullfile(root, 'matlab', 'results', sprintf('lane_experiment_%gs_q%d.csv', DUR_S, QUAL_MIN)));

function bits = demod_lane(L1, t0, spu)
% t0: assumed message start in 0-based sample coordinates (fractional).
% Sample k (0-based) covers [k-0.5, k+0.5). L1 is 1-based.
a  = t0 + (8 + 0.5 * (0:223)') * spu;               % half-bit window starts
b  = a + 0.5 * spu;
k0 = floor(a + 0.5);
en = zeros(224, 1);
for d = 0:2                                         % a 1.2-sample window touches at most 3 samples
    k  = k0 + d;
    w  = max(min(b, k + 0.5) - max(a, k - 0.5), 0);
    en = en + w .* L1(k + 1);
end
bits = en(1:2:end) > en(2:2:end);                   % pulse in first half -> 1
end

function ok = crc_ok(bits)
persistent g
if isempty(g), g = logical(dec2bin(hex2dec('1FFF409'), 25) - '0'); end
b = bits(:)';
for i = 1:88
    if b(i), b(i:i+24) = xor(b(i:i+24), g); end
end
ok = ~any(b(89:112));
end

function h = bits2hex(bits)
v = reshape(double(bits(:)), 4, 28)' * [8; 4; 2; 1];
h = string(upper(dec2hex(v)'));
end
