# decoder/

`decode_pair.py RX1.dat RX2.dat OUT.csv [max_seconds]`

Pipeline for one matched chunk:
1. Burst detection on |rx1|+|rx2| (threshold 6× median).
2. PPM demod with a fractional-sample start search; keep DF17/18 messages with valid CRC.
3. pyModeS v3 `PipeDecoder` → ICAO, typecode, altitude, lat/lon (even/odd CPR pairing, no reference needed).
4. Phase = angle of Σ rx1·conj(rx2) over the message's pulse samples, plus ρ, SNR per channel.

CSV columns: `t_abs, t_rel, sample, icao, df, typecode, altitude_ft, lat, lon, phase_deg,
phase_std_deg, rho, snr1_db, snr2_db, n_pulse, hex`.
`t_abs` treats the filename timestamp as UTC (real timezone unknown).

Speed: about 50 s per 104 s chunk. Processes in 5 s blocks, so memory use stays low.

Known limitations:
- Overlapping replies merge into one burst; only the leading message decodes (dense traffic).
- `phase_deg` is raw: it includes the fixed inter-channel offset. Calibrate before converting to AoA.
