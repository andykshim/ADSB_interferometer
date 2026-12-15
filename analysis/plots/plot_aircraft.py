"""Per-aircraft detail: phase vs time coloured by SNR, for a few ICAOs."""
import sys
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
d = pd.read_csv(sys.argv[1]); out = sys.argv[2]; icaos = sys.argv[3].split(",")
fig, ax = plt.subplots(len(icaos), 2, figsize=(16, 3.2 * len(icaos)), squeeze=False)
for i, ic in enumerate(icaos):
    g = d[d.icao == ic]
    sc = ax[i, 0].scatter(g.t_rel, g.phase_deg, c=np.minimum(g.snr1_db, g.snr2_db), s=6, cmap="viridis")
    ax[i, 0].set(ylim=(-180, 180), ylabel="phase (deg)", title=f"{ic}: phase vs time (colour = SNR dB)")
    fig.colorbar(sc, ax=ax[i, 0])
    ax[i, 1].scatter(g.snr1_db - g.snr2_db, g.phase_deg, c=g.t_rel, s=6, cmap="plasma")
    ax[i, 1].set(ylim=(-180, 180), xlabel="SNR rx1 − SNR rx2 (dB)", title=f"{ic}: phase vs amplitude imbalance (colour = time)")
ax[-1, 0].set_xlabel("time (s)")
fig.tight_layout(); fig.savefig(out, dpi=100); print("saved", out)
