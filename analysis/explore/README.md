# explore/

Learning and sanity checks. Not part of the pipeline.

| Script | Figure | Shows |
|---|---|---|
| `coherence_check.py RX1 RX2 [start_s dur_s out.png]` | `coherence_pair1.png` | rx1/rx2 are phase-coherent: 0 lag, ρ≈0.92, stable phase within each burst |
| `one_message.py RX1 out.png` | `one_message.png` | Hand-decodes one ADS-B message: raw IQ → preamble → bits → CRC. Per-channel phase drifts |
| `phase_cancel.py RX1 RX2 START_SAMPLE out.png` | `phase_cancel.png` | The drift cancels in rx1·conj(rx2): flat at −89° ±5° for A313BF |
