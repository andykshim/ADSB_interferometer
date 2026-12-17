% GEN_BEAMFORM_HDL  Generate Verilog + self-checking test bench for the pipelined 24-decoder design.
here = fileparts(mfilename('fullpath'));
addpath(fullfile(here, '..'));                              % read_iq, lane_rom
out  = fullfile(here, '..', 'codegen');                       % Verilog goes to matlab/codegen/<design>/hdlsrc
cfg = coder.config('hdl');
cfg.TargetLanguage       = 'Verilog';
cfg.TestBenchName        = 'tb_adsb_beamform_pipe';
cfg.GenerateHDLTestBench = true;
cfg.SimulateGeneratedCode = false;
t = int16(0);
codegen('adsb_beamform_pipe', '-config', cfg, '-args', {t, t, t, t, int32(0)}, '-d', out, '-report');
