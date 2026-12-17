# IE497 — ADS-B Angle of Arrival on Alveo U55C via MATLAB HDL Coder

## Goal

Use MATLAB HDL Coder to build an FPGA pipeline on the Alveo U55C that processes recorded
two-channel ADS-B IQ data **offline**. It decodes every ADS-B message and measures each one's
inter-antenna phase, which gives the angle of arrival (AoA).

- **Output:** per message: ICAO, 112-bit message, inter-channel phase, so AoA after calibration.
- **Verification:** (1) hardware output bit-exact against the MATLAB fixed-point model, (2) MATLAB against the Python
  golden reference, (3) AoA against the true bearing from aircraft-reported positions + the receiver location.
- **Framing:** HDL Coder is the implementation tool, not the subject of evaluation (pending prof confirmation).
  The U55C is a high-throughput offline accelerator (no RF front end).
- **"Beamforming" = interferometric AoA**, not a steered beam (wide baseline, see Findings). Confirm with prof.
- **Side task (status unclear):** MJPEG decode of the camera MP4 with the Vitis Codec `jpegDec` kernel.

## Data

| Item | Location | Notes |
|---|---|---|
| Dec 9 capture, 3 h, rx1+rx2+video | Box `adsb/20261209T082030..._midway_cam/` | 113 matched pairs (1 GB each, ~104 s) + 79 GB MJPEG MP4; 283 GB total |
| Dec 9 local subset | `adsb/dec09/` | 10 pairs, every 12th chunk (`adsb/dec09_pick.txt`) |
| Dec 8 capture, rx1+rx2 | `adsb/20261208T211731..._rx1_and_rx2.tar.gz` (12 GB) | Not yet extracted |
| Beast log | `adsb/20261119093600_beast_binary.tar.bz2` | Nov 19: doesn't overlap the IQ, so not ground truth |

- **IQ format:** headerless SC16Q11, interleaved I/Q, little-endian int16 (12-bit), ÷2048. 2.4 MSPS, 4 bytes/sample, one file per antenna.
- **Filenames:** `sessionStart_chunkStart_chunkEnd_rxN.dat` (timezone unknown).
- **Storage:** WSL disk is a VHDX on C: (~93 GB free). Don't bulk-download. rclone remote `box:`.

## Signal facts that drive the design

- ADS-B = DF17/18 Mode S long message: 8 µs preamble (pulses at 0, 1, 3.5, 4.5 µs) + 112 bits of PPM at 1 µs/bit
  (pulse in the 1st half → 1) = 120 µs = 288 samples. Fields: DF5 CA3 ICAO24 ME56 CRC24.
- **Longest silence inside a message is 3 µs** (preamble end at 5 µs → first data pulse at 8 µs). Burst gap limits must exceed it (we use 5 µs).
- 2.4 samples/bit: the sample grid and bit grid drift, pattern repeats every 5 bits / 12 samples. Message start is fractional → needs timing lanes.
- Information is in the **magnitude** (on-off keying). The per-channel phase drifts (transmitter vs Pluto LO) but **cancels in rx1·conj(rx2)**.
- CRC-24 (generator 0x1FFF409) can be computed bit-serially, so everything streams.

## Findings so far

- **rx1/rx2 are phase-coherent:** 0-sample lag, channel correlation ~0.92–0.98, a few degrees of drift within a message.
- **Golden decoder** (`analysis/decoder/decode_pair.py`, after the gap fix): chunk 1 → 11,623 DF17/18 msgs, 92 aircraft, 2,955 positions. ~50 s per 104 s chunk.
- **Wide baseline:** per-aircraft phase wraps 360° every 8–15 s → antennas are likely several meters apart. AoA per message is
  ambiguous (one candidate per 2π); resolve with tracking + ADS-B positions. A steered beam would have many grating lobes.
  Stationary source ABB5BF stays flat at ~110° → hardware stable.
- **Amplitude imbalance** between antennas is up to ~10 dB and direction-dependent, but the phase doesn't depend on it.
- **HW-style decoding (MATLAB float):** detector catches 94% of golden messages. With 8 lanes it recovers ~89% of golden and finds ~90 messages golden misses.
  Phase vs Python: median 0.47°, p95 2.7°.

## Design decisions

| Decision | Choice | Why |
|---|---|---|
| What runs on the FPGA | **Full per-sample pipeline**: detect → timing lanes → demod → CRC → phase → records | The host must not rescan the samples. CRC is a principled on-chip filter. 2 GB in → ~100s of KB out per chunk |
| Detector | L1 magnitude `|I1|+|Q1|+|I2|+|Q2|` > host threshold; close on 5 µs silence or at 120 µs; emit if ≥ 60 µs; **no preamble qualifier** | Qualifier at ≥3 dropped weak msgs (86% → 94% without it) |
| Signal strength (`adsb_beamform_pipe.m`) | **max(\|I\|,\|Q\|) + 3/8·min(\|I\|,\|Q\|)** in decoder and detector; replaces L1 (in `adsb_beamform_pipe.m`) | +4.3% messages vs L1, within 0.2 points of exact; one extra adder, no multiplier |
| Timing lanes | **8 = 4 lanes over −1.1…+0.5 samples from onset + the same 4 shifted −2.4** | 95% of dense-search decodes; the shifted set catches triggers on preamble pulse 2 |
| Detection threshold (`adsb_beamform_pipe.m`) | **3×** the median strength (was 6×) | Gains level off around 3×; detector still only ~20% busy |
| Phase shifts × start times (`adsb_beamform_pipe.m`) | 4 shifts (0/90/180/270°) × 6 start times (−0.9 −0.7 −0.3 0.1 0.9 −3.1) = 24 decoders, plus the simple sum × the same 6 start times as built-in baseline = 30; keep any that passes CRC, and report which ones passed (`pass` mask) | +16% messages vs simple sum with 8 start times; 90° shifts need no multipliers |
| Demod | Box-integrated half-bit energies with fixed per-lane weights (repeat every 12 samples) | Constants only, no interpolation hardware |
| Throughput | 1 sample/clock (~300 MHz ≈ 125× real time). Scale with multiple kernel instances on separate chunks | Disk/PCIe already ≈ 1 sample/clock; a wide datapath complicates control |
| Threshold | Host-set register per chunk (6 × median L1 noise) | Simpler than on-chip noise tracking |
| Model style | MATLAB functions (not Simulink), sample-by-sample, persistent state | Already validated, easy to compare with Python |
| Host | Python + pyxrt first; C++ only if the benchmark needs it | DMA dominates |
| Verification | FPGA = MATLAB fixed-point **bit-exact**; MATLAB vs Python: message-set match + phase within a few degrees | |

## Architecture (end to end)

```
STORAGE (.dat chunks, 2 × 1 GB)
   │
HOST (Python + XRT)
   1. read chunk; estimate noise → threshold
   2. DMA rx1, rx2 → two HBM buffers (PCIe)                 ← bulk data
   3. AXI-Lite regs: in1/in2 addr, n_samples, threshold,     ← control only
      out addr, max_events, START
   4. wait DONE; read event_count
   5. DMA records back (small); double-buffer the next chunk; 120 µs overlap between chunks
   │
U55C KERNEL (1 sample pair / clock)
   AXI4 read ×2 ─► L1 magnitude ─► burst detector ─┬─► 8 timing lanes: half-bit energies → bits → CRC-24 → DF17/18?
                                                   └─► Σ rx1·conj(rx2), Σ|x1|², Σ|x2|², n_pulse
                  first passing lane ─► record {onset+lane, 112-bit msg, Σre, Σim, p1, p2, n} ─► FIFO ─► AXI4 write
   │
HOST post-processing (sparse)
   6. pyModeS: position from the messages
   7. calibration (baseline, offset) → phase → AoA; compare with true bearing
```

- Wrapper: HDL Coder core (RTL) + Vitis HLS data-mover/control kernel, or HDL Coder → HLS C++ if it supports Vitis HLS (check).
- **Vitis link for Alveo + XRT are Linux-only** → final `v++` link and runs on the lab server. HDL Coder, Vivado synth and Vitis HLS work locally on Windows.

## Open questions (for prof)

1. Is the deliverable a working AoA pipeline, an evaluation of HDL Coder, or both?
2. "Beamforming": is interferometric AoA acceptable (antennas look meters apart), or did you mean a steered beam?
3. Is MJPEG/video part of this project, or a separate experiment?
4. Antenna spacing, orientation (baseline bearing), mounting, and receiver location (building + floor)?
5. Confirm rx1/rx2 are one Pluto+ (the data suggests yes).
6. U55C host access, and its Vitis/XRT version and platform. Is Vitis installed there?
7. Bulk data transfer: Globus, or put the data on the U55C host? (scp isn't available.)
8. **Report deadline and format.** (Asked twice, never answered.)

## Tooling

- MATLAB R2026b on Windows, batch-callable from WSL (`\\wsl.localhost\Ubuntu-20.04\...`): HDL Coder, Fixed-Point Designer,
  MATLAB Coder, Simulink. Missing: DSP HDL, Signal, Phased, Stats (no `prctile`).
- Vivado + Vitis HLS 2024.1 in `C:\Xilinx` (Windows). WSL: 11 GB RAM, 16 cores.

## Open technical questions

- Does HDL Coder's MATLAB-to-HLS path support **Vitis HLS**?
- The U55C part (`xcu55c-fsvh2892-2L-e`) isn't in the Workflow Advisor list → use a nearby Virtex UltraScale+ HBM part for estimates.
- Can `.xo` packaging be done on Windows, so only the final link runs on Linux?
- Remaining weak-message misses: tune the threshold? Add 1-bit error correction?
- **Throughput target / kernel clock.** The U55C platform default is 300 MHz, but lower is allowed (`--kernel_frequency`).
  **Update 2026-12-16: the pipelined beamforming core meets 300 MHz on its own (125× real time); the wrapper still has to.**
  The single-stage HDL Coder core closes at ~100 MHz (~40× real time; full 3.3 h dataset ≈ 5 min per kernel).
  Candidate goal: "at least as fast as storage can deliver" → pipeline to 300 MHz, or run 2–3 instances at 100 MHz.

## Work plan

| # | Step | Status |
|---|---|---|
| 0 | Clarify scope with prof | Awaiting reply; add Q2 (beamforming meaning) |
| 1 | Learn HDL Coder | Done |
| 2 | Coherence check | Done (coherent) |
| 3 | Python golden decoder | Done; gap bug fixed (3,658 → 11,623 msgs/chunk) |
| 4 | Group phase by aircraft; calibrate against bearings | Blocked: receiver location |
| 5 | MATLAB float detector + phase (`phase_engine.m`) | Done: 94% of golden, 0.47° median |
| 5b | Lane experiment (`lane_experiment.m`) | Done: 8 lanes (4+4) |
| 5c | Full streaming pipeline in MATLAB (`adsb_pipeline.m`) | Done (float, 20 s): 87.3% of golden + 76 extra, phase 0.46° median |
| 5d | ROM lane weights + fixed point + bit-exact test vectors | Done: integer model = float model (527/527 records) |
| 6 | HDL Coder → HDL sim vs vectors → Vivado synth estimate | Done: xsim bit-exact; P&R meets 100 MHz, ~2% LUTs (`vivado/synth.tcl`) |
| 6b | Pipelined beamforming core (`matlab/beamform/adsb_beamform_pipe.m`, 30 decoders) | Done: identical to Python sweep, xsim bit-exact, P&R meets 300 MHz with <1% of LUTs |
| 7a | Wrapper pieces (`kernel/`): reader, core shell, writer | Done: each tested alone; shell + core meets 300 MHz |
| 7b | Vitis link + hw_emu (`kernel/build_server.sh`); shell packaged as `.xo` | **Next**; needs server access |
| 8 | Host app (`host/adsb_host.py`) → run on U55C → compare with software csv files | Written, parsing tested on simulated hardware output; card calls untested |
| 9 | Evaluation: accuracy, throughput (Python vs C vs FPGA), resources | |
| 10 | (Optional) MJPEG `jpegDec`, video cross-check | Blocked on prof |
| 11 | Report | |
