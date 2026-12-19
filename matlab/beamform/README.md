# beamform/  (current design)

30 decoders: (4 phase shifts + the simple sum) x 6 start times. The simple sum is the built-in baseline without beamforming;
`pass` says which decoders passed. Strength = max + 3/8 min. Detection threshold = 3x the median.
**1-bit error correction** (2026-12-18): a decoder whose CRC remainder is that of one wrong bit (position 6..112, `syn_rom.m`)
is "fixable"; `fix` = mask of those. If no decoder passes exactly, the first fixable one is reported with the bit flipped
(`fixed` = 1). Pipelined: 17 stages (14 compares the remainder with the table, 14b finds the position).

| File | What |
|---|---|
| `adsb_beamform_pipe.m` | **The design that becomes hardware.** 17 pipeline stages, one sample per clock |
| `adsb_beamform_hdl.m` | Same design without pipelining. Easier to read; used to check the pipelined one |
| `run_beamform_hdl.m`, `beamform_block.m` | Run either one on real data (compiled; 20 s: ~6 s simple, ~11 min pipelined) |
| `check_vs_compare.py` | Compare the records with `compare.py` (same recording and length): every record, including `fix`/`fixed` and corrected bits |
| `check_beamform.py` | Older check against the Python sweep (exact passes only; predates the correction) |
| `gen_beamform_hdl.m`, `tb_adsb_beamform_pipe.m` | Generate the Verilog and its test bench |

**Change both `.m` designs together**, then rerun the checks below.

## Check and build (from WSL)
```bash
M="/mnt/c/Program Files/MATLAB/R2026b/bin/matlab.exe"
D="cd('\\\\wsl.localhost\\Ubuntu-20.04\\home\\andyk\\IE497\\matlab\\beamform')"
cd /mnt/c/Users

"$M" -batch "$D; run_beamform_hdl"                 # simple version
"$M" -batch "$D; PIPE = true; run_beamform_hdl"    # pipelined version (~5 min)
python3 ~/IE497/analysis/baseline_vs_beamforming/compare.py ~/IE497/analysis/results/fix_check ~/IE497/adsb/dec09/*_20261209T082030.*_rx1.dat 20
python3 ~/IE497/matlab/beamform/check_vs_compare.py ~/IE497/matlab/results/beamform_pipe_20s.csv ~/IE497/analysis/results/fix_check/082030.csv

"$M" -batch "$D; gen_beamform_hdl"                 # Verilog -> matlab/codegen/adsb_beamform_pipe/hdlsrc
```

Place & route (~16 min): copy `adsb_beamform_pipe.v` and `vivado/synth_beamform.tcl` to a folder on C:, then
`vivado.bat -mode batch -source synth_beamform.tcl -tclargs 3.333` (period in ns). Shell + core (`vivado/synth_shell.tcl`), 30 decoders: met, +0.215 ns, 14.0k LUTs (1.08%). With 1-bit correction: met, +0.14 ns, 24.9k LUTs (1.9%), 15.2k registers, 8 DSPs. (24-decoder core alone: 11.6k LUTs, +0.495 ns.)
