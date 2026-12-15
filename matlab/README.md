# matlab/

MATLAB models for the hardware path (HDL Coder). R2026b on Windows; files live in WSL.

| File | What |
|---|---|
| `read_iq.m` | Read a time window of a matched rx1/rx2 pair as raw integer I/Q (−2048..2047) |
| `phase_engine.m` | **HDL-style streaming kernel** (one sample per call, persistent registers). Detects a burst, qualifies the preamble, accumulates rx1·conj(rx2) plus per-channel power over pulse samples, and emits one event per burst |
| `run_phase_engine.m` | Runs the engine on 5 s of chunk 1 and compares against the Python golden reference (`analysis/results/chunk01.csv`) |
| `lane_experiment.m` | How many demod lanes (start-offset guesses) the HW needs: L1 magnitude, box-integration half-bit energies, DF17/18 + CRC; N = 1..8 vs a dense 61-lane reference |
| `adsb_pipeline.m` | **Full streaming decoder (HDL-style, float)**: detector + 8 timing lanes (box-integrated half-bits, bit-serial CRC-24) + phase accumulators → one record per CRC-valid DF17/18 message |
| `run_pipeline.m` | Runs `adsb_pipeline` on real data (`DUR_S`, default 5 s). Compares with golden and with the lane-experiment decodes |
| `results/` | `phase_engine_float_{5,20}s.csv`, `lane_experiment_20s.csv`, `lane_decodes_*_20s.csv` |

Phase-engine logic (per sample, L1 magnitude `|i1|+|q1|+|i2|+|q2|` vs host threshold `thr`):
- IDLE → ACTIVE on the first sample above `thr`.
- Optional preamble qualifier (`qual_min`): abort if fewer pulse samples than that in the first 12. **Default 0 = off.** At 3 it dropped weak messages (86% vs 94%). Gap-close already frees the engine after noise spikes.
- Close after > 12 samples with no pulse (5 µs; must exceed the 3 µs preamble-to-data gap) or after 288 samples (120 µs).
- Emit only if the burst lasted ≥ 144 samples (60 µs).
- Event = {onset, Σre, Σim, Σ|x1|², Σ|x2|², n_pulse}. The host computes phase = atan2(Σim, Σre).

Status (float, 5 s): matches 168/169 golden messages; phase vs Python median 0.67°, p95 3.4°.
Emits about 2× more events than there are DF17 messages (other long replies). The host drops these by matching to decoded messages.

Run from WSL:
```
cd /mnt/c/Users && "/mnt/c/Program Files/MATLAB/R2026b/bin/matlab.exe" -batch \
  "cd('\\\\wsl.localhost\\Ubuntu-20.04\\home\\andyk\\IE497\\matlab'); run_phase_engine"
```
Installed toolboxes: MATLAB, Simulink, MATLAB Coder, HDL Coder, Fixed-Point Designer (no Statistics Toolbox, so no `prctile`).

Lane experiment (20 s, after the gap fix, qualifier off), % of dense (61-lane) decodes:
1→56, 2→73, 3→85, 4→87, 6→89, 8→90, **4+4→95** (4 lanes over −1.1…+0.5 plus the same 4 shifted −2.4 samples, for weak
messages where the detector triggers on the 2nd preamble pulse). Dense recovers 92% of golden and finds 118 messages golden doesn't.
**Choice: 4+4 = 8 lanes.**

Streaming pipeline (float, 5 s): 527 records, 86.8% of golden recovered + 20 not in golden, phase vs golden median 0.47° / p95 2.5°.
TODO for HDL: replace the inline fractional lane weights with constant ROMs indexed by (lane, (r − onset) mod 12). Then convert to fixed point.
