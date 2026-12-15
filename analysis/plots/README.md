# plots/

Read a decoder CSV and make figures (save them into `../results/`).

| Script | Output |
|---|---|
| `plot_chunk.py CSV out.png` | Phase vs time for the 10 busiest aircraft + map of decoded positions (ORD/MDW/Loop marked) |
| `plot_aircraft.py CSV out.png ICAO1,ICAO2,...` | Per aircraft: phase vs time (colour = SNR), and phase vs rx1−rx2 amplitude imbalance (diagnostic) |
