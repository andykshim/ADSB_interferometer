"""Phase vs time per aircraft + map of decoded positions for one decoded chunk CSV."""
import sys
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt

d = pd.read_csv(sys.argv[1]); out = sys.argv[2]
top = d.icao.value_counts().index[:10]
fig, ax = plt.subplots(1, 2, figsize=(17, 6.5))
for i, ic in enumerate(top):
    g = d[d.icao == ic]
    alt = g.altitude_ft.median()
    ax[0].plot(g.t_rel, g.phase_deg, ".", ms=3, color=f"C{i}",
               label=f"{ic}  {'' if np.isnan(alt) else f'{alt:.0f} ft'}")
    p = g.dropna(subset=["lat"])
    if len(p):
        ax[1].plot(p.lon, p.lat, ".-", ms=3, lw=0.6, color=f"C{i}")
        ax[1].annotate(ic, (p.lon.iloc[-1], p.lat.iloc[-1]), fontsize=8, color=f"C{i}")
others = d[~d.icao.isin(top)].dropna(subset=["lat"])
ax[1].plot(others.lon, others.lat, ".", ms=2, color="0.7", label="other aircraft")
for name, (la, lo) in {"ORD": (41.978, -87.905), "MDW": (41.786, -87.752), "Loop": (41.882, -87.628)}.items():
    ax[1].plot(lo, la, "k^"); ax[1].annotate(name, (lo, la), xytext=(4, 4), textcoords="offset points")
ax[0].set(xlabel="time in chunk (s)", ylabel="phase(rx1·conj(rx2)) (deg)", ylim=(-180, 180),
          title="Inter-channel phase per message, 10 busiest aircraft")
ax[0].legend(fontsize=8, markerscale=3, loc="lower left")
ax[1].set(xlabel="lon", ylabel="lat", title="Decoded positions (this chunk)"); ax[1].set_aspect(1 / np.cos(np.radians(41.9)))
ax[1].legend(fontsize=8)
fig.tight_layout(); fig.savefig(out, dpi=110); print("saved", out)
