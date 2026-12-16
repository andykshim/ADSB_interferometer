# analysis/

Python software reference for the ADS-B beamforming project (see ../ARCHITECTURE.md).

| Folder | What's in it |
|---|---|
| `explore/` | Experiments and sanity checks, one folder each, with a README on why and what was found |
| `decoder/` | Main pipeline: IQ pair → per-message CSV (ICAO, position, phase) |
| `plots/` | Plotting scripts that read decoder CSVs |
| `results/` | Decoder outputs (CSVs) and the plots made from them |

Conventions:
- Run scripts with `python3 -I <script> <args>`; data paths are passed as arguments.
- Input IQ lives in `../adsb/dec09/` (SC16Q11, 2.4 MSPS, matched `_rx1.dat` / `_rx2.dat`).
- Name results by chunk: `results/chunkNN.csv`, `results/chunkNN*.png`.
