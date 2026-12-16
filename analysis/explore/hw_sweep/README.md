# Hardware-style sweep: phase shifts × start times (and threshold)

**Why:** the beamforming test used a software decoder. This repeats it with the FPGA's own detector, strength formula and integer lanes, to choose the settings together.

**Why it was run twice:** the first sweep used |I|+|Q|. After choosing max + 3/8·min (`../alpha_max_beta_min/`), it was rerun so all reported numbers use the final formula.

**Report these numbers** (max + 3/8·min, 3× threshold, 4 recordings × 20 s that were used in no earlier sweep; start times picked on 3 other recordings):

| Combining | Start times | Decoders | Messages | vs baseline |
|---|---|---|---|---|
| Simple sum | original 8 | 8 | 14,469 | baseline |
| Simple sum | original 4 | 4 | 14,078 | −2.7% |
| Simple sum | best 6 | 6 | 14,580 | +0.8% |
| Simple sum | best 8 | 8 | 15,146 | +4.7% |
| 4 shifts | best 3 | 12 | 15,647 | +8.1% |
| 4 shifts | original 4 | 16 | 16,095 | +11.2% |
| **4 shifts** | **best 6** | **24** | **16,787** | **+16.0%** |
| 4 shifts | original 8 | 32 | 16,609 | +14.8% |
| 4 shifts | best 8 | 32 | 17,255 | +19.3% |
| 8 shifts | original 4 | 32 | 16,714 | +15.5% |
| 8 shifts | best 6 | 48 | 17,448 | +20.6% |
| 8 shifts | best 8 | 64 | 17,866 | +23.5% |

- Picked start times (samples from detector trigger): −0.3, −0.7, 0.1, 0.9, −0.9, −3.1.
- Total vs the original design (|I|+|Q|, 6×, simple sum, 8 start times): 8,729 → 16,787 messages, **+92%** (+75% to +122% per recording).
- Threshold is fixed at 3×. The threshold curve with 3/8 is in the alpha-beta test.

**Checks:** matches the MATLAB model on 2,006 of 2,007 records at the original settings, and the alpha-beta test exactly at 3×.

**First sweep (|I|+|Q|, superseded):** 6× → 3× alone +51%; 3× with 4 shifts and 6 re-picked start times +76%.

**Run:**
1. `python3 analysis/explore/hw_sweep/hw_sweep.py analysis/results/hw_sweep_3_8 3 0 20 RX1 3/8` for each recording
2. `python3 analysis/explore/hw_sweep/hw_sweep.py analysis/results 6 0 20 RX1` for each recording (original design)
3. `python3 analysis/explore/hw_sweep/hw_sweep_report.py final analysis/results/hw_sweep_3_8 analysis/results 082030,092300,102530 090210,100440,112800 084120,094350,104620,110710`
