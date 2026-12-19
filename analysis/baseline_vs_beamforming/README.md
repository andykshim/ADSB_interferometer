# Baseline vs beamforming

**Question:** how many more messages does beamforming get out of the same recordings?

Same detector, same bursts, same threshold (3x median), same strength formula, same 6 start times. The only difference:
- **Baseline:** add the two antennas' strengths (simple sum, 6 decoders).
- **Beamforming:** shift antenna 2 by 0/90/180/270°, add the signals, then take the strength (24 decoders).

The logic is the FPGA design's: on 20 s, all 3,466 records equal the MATLAB hardware model's, field by field.

## Results: 10 full recordings from Dec 9 (17.4 minutes)

| | Baseline | Beamforming | Difference |
|---|---|---|---|
| **Messages** | 192,110 | **219,838** | **+14.4%** (+12.5% to +17.0% per recording) |
| Only the 7 recordings not used to pick start times | 136,447 | 156,864 | +15.0% |
| Weakest quarter of messages | 42,833 | 54,051 | **+26.2%** |
| Strongest quarter | 51,641 | 55,410 | +7.3% |
| Airborne position messages | 64,353 | 73,289 | +13.9% |

- Beamforming finds 30,188 messages that the baseline misses, and misses 2,460 that the baseline finds. Using both: 222,298 (+15.7%).
- The gain is about the same for every phase between the antennas (+14% to +16%), as expected with 4 evenly spaced shifts.
- More messages, not many more aircraft: 981 vs 970 (counted per recording). Most extras are from aircraft that were already seen.
- For context, each antenna alone: 154,485 and 118,754. Either one or the other: 202,095, so beamforming is +8.8% over that.

## Is it fair? Beamforming gets 24 tries per burst, the baseline 6
From the start-time sweep (4 recordings not used for picking, 20 s each):

| | Baseline | Beamforming | Gain |
|---|---|---|---|
| 6 start times each (the design) | 14,580 | 16,787 | +15.1% |
| **Same number of tries: baseline gets 24 start times** | 15,632 | 16,787 | **+7.4%** |
| All 66 start times each | 15,656 | 17,745 | +13.3% |

The baseline stops improving at ~15,650, so more tries can't replace beamforming. But for the same number of decoders the gain is
about half the headline number. Report both.

## Are the extra messages real?
- They pass a 24-bit checksum. Expected false passes over all bursts: well under 1 per recording.
- 99.2% come from aircraft that the baseline also saw in the same recording.

## Examples
- `example_A53DB2.png`: baseline gets 3 of 112 bits wrong, 90° shift gets all right, and neither antenna alone decodes it.
- **A53DB2 in recording 094350: 78 messages with beamforming, 0 with the baseline.** Antenna 1 is ~10 dB stronger than antenna 2 here, and
  antenna 1 alone also decodes 59. Cause: it is on the ground and antenna 2 receives mostly echoes (`DIARY.md`, 2026-12-18;
  `REPORT.md` section 4.6).

## Limits
One morning, one location. Software only so far: the U55C run has to give the same csv files.

## Files
`compare.py` (one recording → csv, ~1 min), `report.py` (all tables), `example.py` (figure). Results: `analysis/results/baseline_vs_beamforming/` (not in git).

    ls adsb/dec09/*_rx1.dat | xargs -P 3 -I{} python3 analysis/baseline_vs_beamforming/compare.py analysis/results/baseline_vs_beamforming {}
