# early_experiments/

Led to the original design. Not used by the current one.

| File | Why |
|---|---|
| `phase_engine.m`, `run_phase_engine.m` | First streaming kernel: can a simple burst detector find the messages and measure the phase between antennas? |
| `lane_experiment.m` | How many start times does the decoder need? Gave the original 4+4 = 8. Needs the CSV from `run_phase_engine.m` |

Phase-engine logic (per sample, L1 magnitude `|i1|+|q1|+|i2|+|q2|` vs host threshold `thr`):
- IDLE → ACTIVE on the first sample above `thr`.
- Optional preamble qualifier (`qual_min`): abort if fewer pulse samples than that in the first 12. **Default 0 = off.** At 3 it dropped weak messages (86% vs 94%). Gap-close already frees the engine after noise spikes.
- Close after > 12 samples with no pulse (5 µs; must exceed the 3 µs preamble-to-data gap) or after 288 samples (120 µs).
- Emit only if the burst lasted ≥ 144 samples (60 µs).
- Event = {onset, Σre, Σim, Σ|x1|², Σ|x2|², n_pulse}. The host computes phase = atan2(Σim, Σre).

Status (float, 5 s): matches 168/169 golden messages; phase vs Python median 0.67°, p95 3.4°.
Emits about 2× more events than there are DF17 messages (other long replies). The host drops these by matching to decoded messages.

Lane experiment (20 s, after the gap fix, qualifier off), % of dense (61-lane) decodes:
1→56, 2→73, 3→85, 4→87, 6→89, 8→90, **4+4→95** (4 lanes over −1.1…+0.5 plus the same 4 shifted −2.4 samples, for weak
messages where the detector triggers on the 2nd preamble pulse). Dense recovers 92% of golden and finds 118 messages golden doesn't.
**Choice: 4+4 = 8 lanes.**
