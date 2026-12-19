import glob
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
import pathlib
R = str(pathlib.Path(__file__).resolve().parents[3])
OUT = R + "/analysis/results/a53db2_echo"; pathlib.Path(OUT).mkdir(parents=True, exist_ok=True)
t = pd.read_csv(R + "/analysis/results/baseline_vs_beamforming/094350.csv", dtype={"hex": str, "icao": str})
f1 = glob.glob(R + "/adsb/dec09/*_20261209T094350.*_rx1.dat")[0]
m = [np.memmap(f, "<i2", "r") for f in (f1, f1.replace("_rx1", "_rx2"))]
PAD = 100; n = 290 + 2 * PAD + 200
def seg(o):
    return [v[2 * (o - PAD):2 * (o - PAD + n)].astype(np.float32).view(np.complex64).astype(complex) for v in m]
groups = {"A53DB2": t[t.icao == "A53DB2"], "others (strong, baseline ok)": t[(t.base == 1) & (t.snr_db > 18) & (t.icao != "A53DB2")].sample(60, random_state=0)}
fig, ax = plt.subplots(3, 1, figsize=(11, 9), constrained_layout=True)
lags = np.arange(-40, 161)
for name, g in groups.items():
    env1, env2, XC = [], [], []
    for _, r in g.iterrows():
        u1, u2 = seg(r.onset)
        env1.append(np.abs(u1)); env2.append(np.abs(u2))
        a = u1[PAD:PAD + 290]
        # complex cross-correlation of ant2 with ant1's message: |sum u2[k+lag] conj(u1[k])| / norms
        xc = [abs(np.vdot(a, u2[PAD + L:PAD + L + 290])) / (np.linalg.norm(a) * np.linalg.norm(u2[PAD + L:PAD + L + 290]) + 1e-9) for L in lags]
        XC.append(xc)
    xs = (np.arange(n) - PAD) / 2.4
    ax[0 if name == "A53DB2" else 1].plot(xs, np.median(env1, 0), label="|ant1| median"); ax[0 if name == "A53DB2" else 1].plot(xs, np.median(env2, 0), label="|ant2| median")
    ax[0 if name == "A53DB2" else 1].set_title(f"{name}: median envelope over {len(g)} messages (us from onset)"); ax[0 if name == "A53DB2" else 1].legend()
    ax[2].plot(lags / 2.4, np.median(XC, 0), label=name)
    XC = np.array(XC); print(name, "xcorr at lag 0: %.2f, max %.2f at lag %.1f us" % (np.median(XC[:, 40]), np.median(XC, 0).max(), lags[np.median(XC, 0).argmax()] / 2.4))
    e1, e2 = np.array(env1), np.array(env2)
    tail = slice(PAD + 290, PAD + 290 + 120); msg = slice(PAD, PAD + 290); pre = slice(0, PAD)
    print("   median level pre / message / tail(121-171us): ant1 %.0f %.0f %.0f  ant2 %.0f %.0f %.0f" % tuple(np.median(e[:, s]) for e in (e1, e2) for s in (pre, msg, tail)))
ax[2].set_title("ant2 vs ant1 complex correlation (normalized), by delay of ant2 (us)"); ax[2].legend()
fig.savefig(OUT + "/xc.png", dpi=90)
