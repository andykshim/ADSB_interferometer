% GEN_HDL  Generate Verilog + test bench for adsb_pipeline_hdl with HDL Coder (no synthesis yet).
here = fileparts(mfilename('fullpath'));
addpath(fullfile(here, '..'));                              % read_iq, lane_rom
out  = fullfile(here, '..', 'codegen');                       % Verilog goes to matlab/codegen/<design>/hdlsrc
cfg = coder.config('hdl');
cfg.TargetLanguage       = 'Verilog';
cfg.TestBenchName        = 'tb_adsb_pipeline_hdl';
cfg.GenerateHDLTestBench = true;
cfg.SimulateGeneratedCode = false;
t = int16(0);
codegen('adsb_pipeline_hdl', '-config', cfg, '-args', {t, t, t, t, int32(0)}, '-d', out, '-report');
