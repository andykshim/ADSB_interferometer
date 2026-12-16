# Alpha-max-beta-min test

**Why:** true signal strength needs a square root, so the FPGA used |I|+|Q|. The hardware-style sweep showed exact strength decodes more messages. Alpha-max-beta-min (α·max + β·min) is a cheap approximation: how much does it recover, and with which β/α? Strengths are only compared, so only the ratio matters.

**Found** (3×, 4 shifts, 6 start times, decoder + detector, vs |I|+|Q|): 3/8 +4.3%, 1/2 +4.0%, exact +4.5%.

**Decided:** max + 3/8·min. Full table in `DIARY.md`.

**Run:** `python3 analysis/explore/alpha_max_beta_min/alpha_max_beta_min_test.py TUNE_RX1S TEST_RX1S [start_s dur_s]` (comma-separated lists, ~6 min for 6 × 20 s)
