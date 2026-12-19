# Two-Antenna ADS-B Beamforming on an Alveo U55C

An ADS-B (aircraft position message) decoder that combines two antennas **before** decoding, built for an AMD Alveo U55C
FPGA card from MATLAB with HDL Coder. It decodes four fixed beams (antenna 2 shifted by 0°, 90°, 180°, 270°) and a
no-beamforming baseline (the antennas' strengths added) in one pass: 30 decoders at 300 MHz, 125× real time, using 1.9% of
the chip's logic. Input is two-channel IQ recorded with a Pluto SDR at 2.4 MSPS. IE497 independent study, advised by
Prof. David Lariviere.

## Results (whole Dec 9 morning: 113 recordings, 3.3 h, on the card)

| Design | Baseline | Beamforming | Gain |
|---|---|---|---|
| First design | 2,187,598 | 2,501,531 | +14.4% |
| Second design (+ 1-bit error correction) | 2,495,381 | 2,762,283 | +10.7% |

- The card matches the MATLAB/Python model record for record (19,611 of 19,611 records on a full recording; 3,837 of 3,837
  with correction).
- The gain is largest for weak signals (about +25%) and for aircraft on the ground (+17.6%).

**Full write-up: [REPORT.md](REPORT.md)** (background, experiments, hardware, results, limitations, future work, and an
addendum on aviation incidents). Day-by-day log: [DIARY.md](DIARY.md).

## Layout

| Folder | What |
|---|---|
| `matlab/` | the design (`beamform/`), the first no-beamforming design (`original/`), shared tables |
| `kernel/` | card kernel: HLS reader/writer, Verilog shell, copy of the generated core, build scripts, test benches |
| `host/` | host program (pyxrt): runs recordings through the card and checks them against software |
| `server/` | build and run scripts for the lab servers |
| `analysis/` | Python reference decoder, software model of the card, experiments (`explore/`, one folder each) |
| `vivado/` | out-of-context place-and-route scripts |

Each folder has its own README. Raw recordings, build outputs and result files are not in git. How to reproduce:
[REPORT.md, Addendum 5](REPORT.md#addendum-5-how-to-reproduce).
