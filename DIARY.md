# Diary

## 2026-12-11
- Read prof's instructions. Project = HDL Coder beamforming on U55C using ADS-B IQ. MJPEG = side task (unclear).
- Learned: beamforming here is receive-side; ADS-B positions give ground truth.
- Beast log is Nov 19 → can't be ground truth for Dec 8/9 IQ.
- rclone set up (remote `box:`). Downloaded 10 Dec 9 pairs (every 12th chunk) → `adsb/dec09/`.
- Drafted message to prof (scope, antenna geometry, U55C access, data transfer, deadline).
- ⚠ WSL disk is backed by C: (~93 GB free); `df` shows 895 GB, which is wrong. Don't bulk download.

## 2026-12-13
- Went through HDL Coder getting-started material. U55C part is not in the Workflow Advisor list → use a nearby part for estimates.
- `hdlset_param` is Simulink-only; for MATLAB functions use `coder.config('hdl')`.
- TODO: check whether MATLAB-to-HLS supports Vitis HLS.

## 2026-12-14
- Coherence check (`analysis/explore/coherence_check.py`): rx1/rx2 are coherent. 0 lag, ρ≈0.92, ~2.7° in-burst drift.
- Created ARCHITECTURE.md and DIARY.md.
- Next: Python decoder (pyModeS) → per-aircraft phase → calibration.
- Reminder: did prof reply? Need receiver location + antenna geometry for step 4.
- Hand-decoded one ADS-B msg (`analysis/explore/one_message.py` → `one_message.png`): ICAO A313BF, DF17 TC11, CRC ok. Demod = preamble + 1st-vs-2nd half per µs.
- Note: single-channel phase drifts (~200°/msg, Tx freq offset) → only rx1·conj(rx2) is meaningful.
- `analysis/explore/phase_cancel.py` → `phase_cancel.png`: per-channel drift ~170°/msg, rx1·conj(rx2) flat at −89° ±5° for A313BF. Cancellation confirmed.
- Installed pyModeS 3.7 (v3 API: `pyModeS.decode` / `PipeDecoder`; v2 `pms.adsb.*` is gone).
- `analysis/decoder/decode_pair.py`: chunk → CSV (ICAO, alt, lat/lon, phase, rho, SNR). Chunk 1: 29.8k bursts → 3,636 DF17 from 53 aircraft, 908 with position, ~50 s runtime.
- ⚠ Finding: per-aircraft phase forms smooth tracks wrapping 360° every 8–15 s (A313BF ≈ 8 wraps/104 s) → **antenna baseline is several meters, not λ/2**. Wide-baseline interferometer: AoA is ambiguous, resolve with tracking + ADS-B positions. Stationary source ABB5BF flat at ~110° → hardware stable.
- Ask prof: were the antennas meters apart?
- Reorganized analysis/ into explore/ decoder/ plots/ results/, each with a README. Deleted test_10s.csv (subset of chunk01).
- Fixed decode_pair.py bugs from review: stray `"samp le"` KeyError (typo appeared after the chunk01 run), useless diff-dedup removed, block-edge dead zone (pre-roll), crash on zero decodes. Documented: overlapping replies, raw phase. Regenerated chunk01.csv.

## 2026-12-14 (hardware path)
- MATLAB R2026b (Windows) callable from WSL in batch mode. Toolboxes: HDL Coder, Fixed-Point Designer, MATLAB Coder, Simulink. **No** DSP/DSP HDL/Signal/Phased/Stats toolboxes. Vivado + Vitis HLS 2024.1 in C:\Xilinx.
- HW scope decision (proposed): FPGA = streaming phase engine (burst gate + Σ rx1·conj(rx2)); demod/CRC/position stay on host. Stage 2 = demod+CRC on chip, Stage 3 = CORDIC atan2.
- `matlab/phase_engine.m` (float, HDL-style). v1 matched 76%: single noise samples opened windows. +preamble qualifier → 85%. +gap close (3.3 µs) and min length 60 µs → **99.4% matched, median phase err 0.67°**.
- Reminder: MATLAB sample loop ≈ 7 µs/sample (5 s of data ≈ 80 s).
- Next: fixed-point types → HDL Coder codegen → Vivado synth estimate (nearby VU+ part).

## 2026-12-14 (lane experiment)
**Why the experiment, in brief:**
- Samples (every 0.417 µs) don't line up with bits (every 1 µs), and a message can start anywhere between two samples.
- To read the bits, the decoder must guess *where* the message starts, to a fraction of a sample. A wrong guess → wrong bits → CRC fails.
- Python tries 41 guesses per burst. In hardware, each guess = one "lane" (small demod + CRC running on the live stream).
- Measured: real starts fall within about −0.7…+1.0 samples of the burst onset, and any guess within about 0.7 samples of the truth works.
- So a few lanes should be enough. **Experiment: decode with 1, 2, 3 … 8 lanes and count how many golden messages survive. Pick the smallest number that keeps about 99%.**
- Uses the hardware-style detector onsets and |I|+|Q| magnitude (what the FPGA will actually use), not Python's.
- Also: widened the Python search to −3…+2 samples (10 messages hit the old +1 edge) and regenerated the golden CSV.
- Golden regenerated with the wider search: 3,658 msgs (+22), 54 aircraft.
- 20 s HW-style detector run: 98.6% golden matched, phase median 0.66°.
- **Surprise:** MATLAB lane decoding finds about 2.7× more CRC-valid DF17 than Python golden (1,768 vs 656 in 20 s; 63 vs 33 aircraft; no duplicates). Python likely merges back-to-back messages into one burst and decodes only the first. → **Golden is incomplete; fix the Python segmentation.** Until then, measure against "dense" (61-lane) decodes.
- Lane placement must be measured relative to the *HW* onset: valid starts at −1.1…+0.5 samples (Python onset differs by ~0.5). Plus a small group ~2.4 earlier (triggered on preamble pulse 2).
- **Lane results (% of dense decodes):** 1→58, 2→78, 3→90, **4→93**, 5→94, **6→95**, 8→95. Plateau ~95%. The remaining ~5% need many tries (weak messages). Better fixed by smarter demod (e.g. 1-bit error correction) than by more lanes.
- Proposed: 6 lanes spanning −1.1…+0.5 (cheap). Revisit after error correction.
- **Bug found (both detectors):** I'd assumed the longest silence in a message was 2 µs. Actually there's a **3 µs gap between preamble end (5 µs) and first data pulse (8 µs)** = 7.2 samples. Python split bursts at > 7 samples → about half of all messages lost (preamble split off, start search never reached back). MATLAB GAP_MAX = 8 was borderline.
  - Fix: gap limit 5 µs (12 samples) in both. Python golden chunk 1: **3,658 → 11,623 msgs, 54 → 92 aircraft, 914 → 2,955 positions.**
  - Merging back-to-back messages was NOT the cause (only 5% of bursts > 130 µs).
  - ⚠ `results/chunk01.png` / `chunk01_detail.png` predate the fix (stale). Regenerate.
  - Lesson: check protocol timing assumptions against the spec, not memory.
- MATLAB GAP_MAX 8 → 12 too. Detector vs new golden (2,211 msgs/20 s): qualifier ≥3 → 85.7%, ≥2 → 94.1%, **off → 94.0%** → qualifier removed (default 0). Remaining misses are weak (SNR ~16 dB vs 23.5).
- Lane experiment (qualifier off): even spacing plateaus at ~90% of dense; **4 lanes + same 4 shifted −2.4 samples → 95%** (weak msgs trigger on preamble pulse 2). **Decision: 8 lanes (4+4).** HW-style decode recovers 88.6% of golden, + finds ~90 golden misses.
- Possible later gains: tune the threshold, 1-bit error correction.
- Rewrote ARCHITECTURE.md: signal facts, design-decision table, end-to-end flow, prof Q2 (beamforming = interferometric AoA?).
- `matlab/adsb_pipeline.m`: full streaming float pipeline (detector, 8 lanes, bit-serial CRC, phase). No delay line needed (lanes only read data bits, from 8 µs on). Works first run. 5 s: 527 records, 86.8% golden, +20 extra, phase 0.47° median.
- Next: lane weights → ROM (mod-12 pattern), fixed point, test vectors.
- Pipeline 20 s: 2,007 records, 87.3% of golden (1,931/2,211) + 76 not in golden; phase median 0.46°, p95 2.5°. All 2,007 match lane_experiment 4+4 (2,048; the 41 difference is from the different detector window).
