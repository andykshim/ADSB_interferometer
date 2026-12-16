# Phase cancellation

**Why:** each channel's phase drifts during a message. We needed to know whether the *difference* between antennas is steady enough to use.

**Found:** the drift cancels in rx1·conj(rx2): flat at −89° ±5° for A313BF, vs ~170° of drift per channel (`phase_cancel.png`).

**Run:** `python3 analysis/explore/phase_cancel/phase_cancel.py RX1 RX2 START_SAMPLE out.png`
