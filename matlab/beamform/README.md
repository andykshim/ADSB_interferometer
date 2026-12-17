# beamform/  (current design)

30 decoders: (4 phase shifts + the simple sum) x 6 start times. The simple sum is the built-in baseline without beamforming;
`pass` says which decoders passed. Strength = max + 3/8 min. Detection threshold = 3x the median.

| File | What |
|---|---|
| `adsb_beamform_pipe.m` | **The design that becomes hardware.** 16 pipeline stages, one sample per clock |
| `adsb_beamform_hdl.m` | Same design without pipelining. Easier to read; used to check the pipelined one |
| `run_beamform_hdl.m`, `beamform_block.m` | Run either one on real data (compiled, so 20 s of data takes seconds to minutes) |
| `check_beamform.py` | Compare the records with the Python sweep: same bursts, same winning decoder, same bits |
| `gen_beamform_hdl.m`, `tb_adsb_beamform_pipe.m` | Generate the Verilog and its test bench |

**Change both `.m` designs together**, then rerun the checks below.

## Check and build (from WSL)
```bash
M="/mnt/c/Program Files/MATLAB/R2026b/bin/matlab.exe"
D="cd('\\\\wsl.localhost\\Ubuntu-20.04\\home\\andyk\\IE497\\matlab\\beamform')"
cd /mnt/c/Users

"$M" -batch "$D; run_beamform_hdl"                 # simple version
"$M" -batch "$D; PIPE = true; run_beamform_hdl"    # pipelined version (~5 min)
python3 ~/IE497/matlab/beamform/check_beamform.py ~/IE497/matlab/results/beamform_pipe_20s.csv

"$M" -batch "$D; gen_beamform_hdl"                 # Verilog -> matlab/codegen/adsb_beamform_pipe/hdlsrc
```
`check_beamform.py` needs the sweep output (`analysis/explore/hw_sweep/README.md`, step 1).

Place & route (~16 min): copy `adsb_beamform_pipe.v` and `vivado/synth_beamform.tcl` to a folder on C:, then
`vivado.bat -mode batch -source synth_beamform.tcl -tclargs 3.333` (period in ns). Meets 300 MHz with 11.6k LUTs (0.9%).
