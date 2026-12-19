import glob, sys
import numpy as np, pandas as pd
import pathlib
R = str(pathlib.Path(__file__).resolve().parents[3])
OUT = R + "/analysis/results/a53db2_echo"; pathlib.Path(OUT).mkdir(parents=True, exist_ok=True)
t = pd.read_csv(R + "/analysis/results/baseline_vs_beamforming/094350.csv", dtype={"hex": str, "icao": str})
f1 = glob.glob(R + "/adsb/dec09/*_20261209T094350.*_rx1.dat")[0]
m = [np.memmap(f, "<i2", "r") for f in (f1, f1.replace("_rx1", "_rx2"))]
UP = 10; PRE = 30; N = 290 + 2 * PRE + 20
def ideal(hexs, start):
    bits = np.unpackbits(np.frombuffer(bytes.fromhex(hexs), np.uint8))
    hi = np.zeros(N * UP)
    def pulse(t0):
        a = int(round(t0 * UP)); hi[max(a, 0):max(a + 12, 0)] = 1
    for p in (0, 1, 3.5, 4.5): pulse(start + p * 2.4)
    for k, b in enumerate(bits): pulse(start + 19.2 + 2.4 * k + (0 if b else 1.2))
    return hi.reshape(N, UP).mean(1)
ROT = np.array([1, 1j, -1, -1j])
def run(g, label):
    out = []
    for _, r in g.iterrows():
        o = r.onset - PRE
        u1, u2 = (v[2 * o:2 * (o + N)].astype(np.float32).view(np.complex64).astype(complex) for v in m)
        s0 = max(np.arange(PRE - 6, PRE + 6, 0.1), key=lambda s: abs(np.vdot(ideal(r.hex, s), u1)))
        p0 = ideal(r.hex, s0)
        z = np.zeros(1 << 15, complex); z[:N] = u1 * p0
        f = np.fft.fftfreq(1 << 15)[np.argmax(np.abs(np.fft.fft(z)))]
        rot = np.exp(-2j * np.pi * f * np.arange(N)); u1, u2 = u1 * rot, u2 * rot
        best = None
        for d1 in np.arange(0.5, 3.01, 0.25):            # short echo, samples
            for d2 in np.arange(10, 16.01, 0.25):        # long echo, samples (4.2 - 6.7 us)
                A = np.stack([p0, ideal(r.hex, s0 + d1), ideal(r.hex, s0 + d2)], 1).astype(complex)
                G, *_ = np.linalg.lstsq(A, np.stack([u1, u2], 1), rcond=None)
                e = np.linalg.norm(np.stack([u1, u2], 1) - A @ G)
                if best is None or e < best[0]: best = (e, d1, d2, G)
        e, d1, d2, G = best
        A0 = p0[:, None].astype(complex); G0, *_ = np.linalg.lstsq(A0, np.stack([u1, u2], 1), rcond=None)
        e0 = np.linalg.norm(np.stack([u1, u2], 1) - A0 @ G0)
        row = dict(d1_us=d1 / 2.4, d2_us=d2 / 2.4, res_direct_only=e0 / np.linalg.norm(np.stack([u1, u2])), res_with_echoes=e / np.linalg.norm(np.stack([u1, u2])))
        for k, name in ((0, "ant1"), (1, "ant2")):
            row[f"{name}_echo1/direct_db"] = 20 * np.log10(abs(G[1, k]) / abs(G[0, k]))
            row[f"{name}_echo2/direct_db"] = 20 * np.log10(abs(G[2, k]) / abs(G[0, k]))
        for j, rr in enumerate(ROT):     # beam y = u1 + rr * u2
            c = G[:, 0] + rr * G[:, 1]
            row[f"shift{90*j}_echo2/direct_db"] = 20 * np.log10(abs(c[2]) / abs(c[0]))
            row[f"shift{90*j}_direct"] = abs(c[0])
        row["won_group"] = r.group
        out.append(row)
    d = pd.DataFrame(out)
    print(label); print(d.median().round(2).to_string())
    return d
a = t[t.icao == "A53DB2"]
d = run(a.sample(30, random_state=1), "A53DB2 (30 messages), medians")
d.to_csv(OUT + "/echo_A53DB2.csv", index=False)
print(d.groupby("won_group")[[f"shift{x}_echo2/direct_db" for x in (0, 90, 180, 270)]].median().round(1))
run(t[(t.base == 1) & (t.snr_db > 18) & (t.icao != "A53DB2")].sample(30, random_state=0), "others (30), medians")
