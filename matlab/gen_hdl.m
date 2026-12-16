% GEN_HDL  Generate Verilog + test bench for adsb_pipeline_hdl with HDL Coder (no synthesis yet).
cfg = coder.config('hdl');
cfg.TargetLanguage       = 'Verilog';
cfg.TestBenchName        = 'tb_adsb_pipeline_hdl';
cfg.GenerateHDLTestBench = true;
cfg.SimulateGeneratedCode = false;
t = int16(0);
codegen -config cfg -args {t, t, t, t, int32(0)} adsb_pipeline_hdl -report
