% GEN_BEAMFORM_HDL  Generate Verilog + self-checking test bench for the pipelined 24-decoder design.
cfg = coder.config('hdl');
cfg.TargetLanguage       = 'Verilog';
cfg.TestBenchName        = 'tb_adsb_beamform_pipe';
cfg.GenerateHDLTestBench = true;
cfg.SimulateGeneratedCode = false;
t = int16(0);
codegen -config cfg -args {t, t, t, t, int32(0)} adsb_beamform_pipe -report
