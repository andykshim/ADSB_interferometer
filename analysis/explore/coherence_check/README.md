# Coherence check

**Why:** AoA and beamforming only work if rx1 and rx2 share a clock and stay in step. We had to confirm that before building on it.

**Found:** they are phase-coherent: 0-sample lag, correlation ~0.92, only a few degrees of drift within a message (`coherence_pair1.png`).

**Run:** `python3 analysis/explore/coherence_check/coherence_check.py RX1 RX2 [start_s dur_s out.png]`
