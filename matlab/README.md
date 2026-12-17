# matlab/

MATLAB models that become hardware through HDL Coder. MATLAB R2026b runs on Windows; the files live in WSL.

| Folder / file | What |
|---|---|
| **`beamform/`** | **Current design:** beamforming decoder, pipelined. Start here |
| `original/` | First design, without beamforming. Kept as the baseline |
| `early_experiments/` | Tests that led to the original design |
| `read_iq.m` | Shared: read a time window of an rx1/rx2 pair as raw integer I/Q |
| `lane_rom.m` | Shared: constant table of sample weights for each start time |
| `results/` | CSV outputs (not in git) |
| `codegen/` | Generated Verilog and test vectors (not in git: contains raw IQ) |

Run scripts from their own folder; they add this one to the MATLAB path.

Installed: MATLAB, Simulink, MATLAB Coder, HDL Coder, Fixed-Point Designer (no Statistics Toolbox, so no `prctile`).
