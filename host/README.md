# host/

| File | What |
|---|---|
| `adsb_host.py` | Runs recordings on the U55C: threshold → copy to HBM → run → records → csv, with baseline and beamforming counts. `--check analysis/results/baseline_vs_beamforming` compares with the software results |
| `test_host.py` | Tests the record parsing without a card, on the output of the simulated hardware |

Not tested without a card: everything in `class Card` (the pyxrt calls).
