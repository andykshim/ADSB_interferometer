# Beamforming before decoding

**Why:** the prof asked for the two antennas to be phase-aligned and combined *before* decoding, not just used for AoA. Does that recover more messages than adding the signal strengths, and is it better to measure the phase or try several fixed shifts?

**Found** (4 recordings × 20 s, vs simple sum): measured phase + weights +6.9%, 4 fixed shifts +10.2%, 8 fixed shifts +12.5%.
Fixed shifts won, though 8 tries *without* phase already gave +7.9%, so part of the gain may be extra tries.

**Limits:** software-style decoder with 51 start times per burst. See `../hw_sweep/` for the FPGA-style version.

**Run:** `python3 analysis/explore/beamforming/beamform_experiment.py RX1 RX2 [start_s dur_s threshold]` (CSV goes to `analysis/results/`)
