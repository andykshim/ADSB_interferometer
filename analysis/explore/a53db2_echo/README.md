# Why the baseline misses A53DB2

**Why:** aircraft A53DB2 in recording 094350 gets 78 messages with beamforming and 0 with the baseline. We wanted to know why.

**Found:** it is on the ground (58 of 92 messages are surface positions), and antenna 2 receives mostly echoes. The antennas
barely match at zero delay (complex correlation 0.14; 0.92 for other strong aircraft). Antenna 2 best matches antenna 1
delayed ~4.5–5.4 µs (~1.4 km extra path). An echo that late puts each pulse into the opposite half of a later bit. Adding
strengths keeps that energy; adding signals with a 90° shift partly cancels the long echo (about −5 dB vs direct, against
+2 dB with 0°; fitted model, explains only ~60% of the signal energy). See `REPORT.md` section 4.6.

**Run** (needs the 094350 recording in `adsb/dec09/` and its `compare.py` csv in `analysis/results/baseline_vs_beamforming/`;
outputs go to `analysis/results/a53db2_echo/`):

| Script | What it does |
|---|---|
| `xc.py` | Median envelopes and antenna cross-correlation vs delay, A53DB2 vs other strong aircraft (`xc.png`) |
| `probe.py` | Per-bit pulse vs gap energy on each antenna |
| `look.py` | One A53DB2 message: envelopes, zoom with expected pulse positions, phase, spectrum (`look.png`) |
| `fit.py` | Per antenna: fit direct + one delayed copy, delay and strength of the echo |
| `echo.py` | Three-path model (direct, short echo, long echo) on both antennas; echo level in each of the 4 beams |

    python3 analysis/explore/a53db2_echo/xc.py
