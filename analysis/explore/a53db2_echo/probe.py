import sys, glob, os
import numpy as np, pandas as pd
import pathlib
R = str(pathlib.Path(__file__).resolve().parents[3])
OUT = R + "/analysis/results/a53db2_echo"; pathlib.Path(OUT).mkdir(parents=True, exist_ok=True)
sys.path.insert(0, R + "/analysis/baseline_vs_beamforming")
import compare as c
t = pd.read_csv(R + "/analysis/results/baseline_vs_beamforming/094350.csv", dtype={"hex": str, "icao": str})
f1 = glob.glob(R + "/adsb/dec09/*_20261209T094350.*_rx1.dat")[0]
m = [np.memmap(f, "<i2", "r") for f in (f1, f1.replace("_rx1", "_rx2"))]
def get(o, n=c.N, pre=0):
    return [v[2*(o-pre):2*(o-pre+n)].astype(np.float32).view(np.complex64) for v in m]
a = t[t.icao == "A53DB2"]
# per-bit on/off energy (lane of record) for each antenna
FS = 2.4e6
res = []
for _, r in a.iterrows():
    u1, u2 = get(r.onset)
    bits = np.unpackbits(np.frombuffer(bytes.fromhex(r.hex), np.uint8))
    lane = c.LANES[r.lane-1] / 10
    # sample index of half-bit k: start = 19.2 + 1.2*k + lane (8 us preamble = 19.2 samples)
    def halves(x):
        e = np.abs(x)
        out = []
        for k in range(224):
            s = 19.2 + 1.2*k + lane
            idx = np.arange(int(np.ceil(s)), int(np.ceil(s+1.2)))
            idx = idx[idx < len(e)]
            out.append(e[idx].mean() if len(idx) else np.nan)
        return np.array(out).reshape(112, 2)
    h1, h2 = halves(u1), halves(u2)
    on = lambda h: np.where(bits == 1, h[:, 0], h[:, 1]); off = lambda h: np.where(bits == 1, h[:, 1], h[:, 0])
    res.append(dict(on1=on(h1).mean(), off1=off(h1).mean(), on2=on(h2).mean(), off2=off(h2).mean(),
                    corr=np.corrcoef(np.abs(u1), np.abs(u2))[0, 1]))
d = pd.DataFrame(res)
print(d.describe().round(2))
# compare with other strong aircraft in same recording that baseline decodes
b = t[(t.base == 1) & (t.snr_db > 18)].head(40)
res = []
for _, r in b.iterrows():
    u1, u2 = get(r.onset)
    res.append(dict(p12=10*np.log10(r.p1/r.p2), corr=np.corrcoef(np.abs(u1), np.abs(u2))[0, 1], npulse=r.n_pulse))
print("other strong msgs\n", pd.DataFrame(res).describe().round(2))
print("noise level |u| median, whole sec:", [np.median(np.abs(x)) for x in get(a.onset.iloc[0], 240000, 120000)])
