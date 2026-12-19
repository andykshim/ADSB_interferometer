import sys, glob
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
import pathlib
R = str(pathlib.Path(__file__).resolve().parents[3])
OUT = R + "/analysis/results/a53db2_echo"; pathlib.Path(OUT).mkdir(parents=True, exist_ok=True)
t = pd.read_csv(R + "/analysis/results/baseline_vs_beamforming/094350.csv", dtype={"hex": str, "icao": str})
f1 = glob.glob(R + "/adsb/dec09/*_20261209T094350.*_rx1.dat")[0]
m = [np.memmap(f, "<i2", "r") for f in (f1, f1.replace("_rx1", "_rx2"))]
a = t[t.icao == "A53DB2"]
r = a.iloc[len(a) // 2]
PAD = 400
o = r.onset - PAD; n = 290 + 2 * PAD
u1, u2 = (v[2 * o:2 * (o + n)].astype(np.float32).view(np.complex64) for v in m)
x = (np.arange(n) - PAD) / 2.4
fig, ax = plt.subplots(4, 1, figsize=(12, 10), constrained_layout=True)
ax[0].plot(x, np.abs(u1), lw=.8, label="|ant1|"); ax[0].plot(x, np.abs(u2), lw=.8, label="|ant2|"); ax[0].legend(); ax[0].set_title(f"A53DB2 onset {r.onset} t={r.t_s:.2f}s, x in us from onset")
s = slice(PAD + 19, PAD + 19 + 60)
ax[1].plot(x[s], np.abs(u1[s]), ".-", label="|ant1|"); ax[1].plot(x[s], np.abs(u2[s]), ".-", label="|ant2|")
bits = np.unpackbits(np.frombuffer(bytes.fromhex(r.hex), np.uint8))
for k in range(25):
    t0 = 8 + k + (0 if bits[k] else .5); ax[1].axvspan(t0, t0 + .5, color="g", alpha=.12)
ax[1].legend(); ax[1].set_title("zoom: green = where the pulse should be (lane offset ignored)")
ax[2].plot(x[s], np.unwrap(np.angle(u1[s])), ".-", label="phase ant1"); ax[2].plot(x[s], np.unwrap(np.angle(u2[s])), ".-", label="phase ant2"); ax[2].legend()
F = np.fft.fftshift(np.fft.fftfreq(4096, 1 / 2.4))
for u, lab in ((u1, "ant1"), (u2, "ant2")):
    seg = np.zeros(4096, complex); seg[:290] = u[PAD:PAD + 290]
    ax[3].plot(F, 20 * np.log10(np.abs(np.fft.fftshift(np.fft.fft(seg))) + 1), lw=.8, label=lab)
ax[3].set_xlabel("MHz"); ax[3].legend(); ax[3].set_title("spectrum during the message")
fig.savefig(OUT + "/look.png", dpi=90)
