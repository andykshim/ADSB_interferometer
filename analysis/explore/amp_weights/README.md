# Amplitude-weighted beams

**Why:** the card's 4 beams add the antennas with equal weight, but the antennas often see an aircraft at quite different
strengths (up to ~10 dB). MRC beat phase-only weights in the MVDR test, and Manavi's SDR-AOA project found amplitude + phase
weights separate colliding messages much better than phase only. A weight ρ = 2ᵏ is a shift, so it is cheap in hardware.

**Found** (card logic: detector, max + 3/8·min, design's 6 start times; 4 scoring recordings × 20 s, same as `../hw_sweep/`):

| Beams | Decoders | Messages | vs simple sum |
|---|---|---|---|
| Simple sum | 6 | 14,598 | baseline |
| 4 phase-only beams | 24 | 16,787 | +15.0% |
| Card: 4 beams + simple sum | 30 | 16,981 | +16.3% |
| 4 beams + each antenna alone | 36 | 17,722 | +21.4% |
| 4 phases × ρ {1/2, 1, 2} | 72 | 18,337 | +25.6% |
| 4 phases × ρ {1/4, 1/2, 1, 2, 4} | 120 | 18,750 | +28.4% |

Stronger baseline without beamforming: simple sum + each antenna alone (18 decoders) = 16,368 (+12.1%). Against it: 4 beams
+2.6%, card beams + sum + antennas +8.8%, ρ {1/2, 1, 2} beams +12.0% (+13.3% with sum and antennas).

72 amplitude-weighted decoders ≈ 528 phase-only decoders (8 phases × 66 start times: 18,360). Not yet checked on full
recordings or with the 1-bit correction.

**Run** (~1 min for 4 recordings in parallel):

    for c in 084120 094350 104620 110710; do python3 analysis/explore/amp_weights/amp_weights.py analysis/results/amp_weights 0 20 adsb/dec09/*_20261209T$c.*_rx1.dat & done; wait
    python3 analysis/explore/amp_weights/amp_weights_report.py analysis/results/amp_weights
