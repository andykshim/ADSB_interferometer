"""Figure of one message that only beamforming decodes: how clearly each of the 112 bits reads, baseline vs best phase shift.
Usage: python example.py CHUNK ONSET OUT.png      (ONSET from the csv written by compare.py)"""
import glob
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import compare as c  # noqa: E402

chunk, onset, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
root = os.path.join(HERE, "..", "..")
t = pd.read_csv(os.path.join(root, "analysis/results/baseline_vs_beamforming", chunk + ".csv"), dtype={"hex": str})
r = t[t.onset == onset].iloc[0]
true = np.unpackbits(np.frombuffer(bytes.fromhex(r.hex), np.uint8)).astype(int) * 2 - 1
f1 = [f for f in glob.glob(os.path.join(root, "adsb/dec09/*_rx1.dat")) if os.path.basename(f).split("_")[1].endswith(chunk + ".830621876")][0]
u1, u2 = (np.fromfile(f, "<i2", 2 * c.N, offset=4 * onset).astype(np.float32).view(np.complex64) for f in (f1, f1.replace("_rx1", "_rx2")))
c.hs.LANES10 = np.array(c.LANES)
D = c.hs.lane_matrix()
score = lambda e: (D @ e).reshape(len(c.LANES), 112) * true / np.median(np.abs(D @ e))       # > 0 = bit read correctly
base = score(c.S(u1) + c.S(u2))
base = base[np.argmin((base <= 0).sum(1))]               # the baseline's best start time, to be fair to it
beam = score(c.S(u1 + c.ROT[r.group - 1] * u2))[r.lane - 1]

INK, INK2, BLUE, ORANGE = "#191919", "#666666", "#257de0", "#f47230"
plt.rcParams.update({"font.size": 10, "text.color": INK, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2})
fig, ax = plt.subplots(2, 1, figsize=(9, 5), sharex=True, sharey=True, constrained_layout=True)
for a, s, name in ((ax[0], base, "Baseline: add the two strengths"), (ax[1], beam, f"Beamforming: shift antenna 2 by {90 * (r.group - 1)}°, then add")):
    bad = s <= 0
    a.axhline(0, color="#bbbbbb", lw=1)
    a.vlines(np.arange(112), 0, s, color="#dddddd", lw=1)
    a.plot(np.flatnonzero(~bad), s[~bad], "o", ms=5, color=BLUE, label="bit read correctly")
    a.plot(np.flatnonzero(bad), s[bad], "X", ms=8, color=ORANGE, label="bit read wrong")
    n = int(bad.sum())
    a.set_title(f"{name}: " + (f"{n} wrong bit{'s' * (n != 1)}, rejected" if n else "all 112 bits correct"), loc="left", fontsize=11, color=INK)
    a.spines[["top", "right"]].set_visible(False)
ax[0].legend(loc="upper right", frameon=False, ncol=2, bbox_to_anchor=(1, 1.16))
ax[1].set_xlabel("bit number in the message")
fig.supylabel("how clearly the bit reads (below 0 = wrong)", fontsize=10, color=INK2)
fig.savefig(out, dpi=150)
print(r[["t_s", "icao", "hex", "lane", "group", "phase_deg", "ant1", "ant2"]].to_dict(), "baseline wrong bits", int((base <= 0).sum()), "beam wrong", int((beam <= 0).sum()))
