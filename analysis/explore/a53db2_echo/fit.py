import sys, glob
import numpy as np, pandas as pd
import pathlib
R = str(pathlib.Path(__file__).resolve().parents[3])
OUT = R + "/analysis/results/a53db2_echo"; pathlib.Path(OUT).mkdir(parents=True, exist_ok=True)
sys.path.insert(0, R + "/analysis/baseline_vs_beamforming")
import compare as c
t = pd.read_csv(R + "/analysis/results/baseline_vs_beamforming/094350.csv", dtype={"hex": str, "icao": str})
f1 = glob.glob(R + "/adsb/dec09/*_20261209T094350.*_rx1.dat")[0]
m = [np.memmap(f, "<i2", "r") for f in (f1, f1.replace("_rx1", "_rx2"))]
UP = 10; PRE = 30; N = 290 + 2 * PRE
def ideal(hexs, start):
    """ideal pulse train (preamble + PPM), sampled at 2.4 MHz, message start (preamble start) at sample `start`."""
    bits = np.unpackbits(np.frombuffer(bytes.fromhex(hexs), np.uint8))
    hi = np.zeros(N * UP)
    def pulse(t0):   # t0 in samples, 0.5 us = 1.2 samples
        a = int(round(t0 * UP)); hi[max(a, 0):max(a + 12, 0)] = 1
    for p in (0, 1, 3.5, 4.5):  # preamble pulses at 0,1,3.5,4.5 us
        pulse(start + p * 2.4)
    for k, b in enumerate(bits):
        pulse(start + 19.2 + 2.4 * k + (0 if b else 1.2))
    return hi.reshape(N, UP).mean(1)
def fit(u, p0, taus):
    """complex LS of u on [p(t), p(t - tau)]; returns best tau, gains, residual ratio, and single-path residual ratio."""
    A0 = p0[:, None].astype(complex)
    g0, *_ = np.linalg.lstsq(A0, u, rcond=None); r0 = np.linalg.norm(u - A0 @ g0) / np.linalg.norm(u)
    best = None
    for tau, pt in taus:
        A = np.stack([p0, pt], 1).astype(complex)
        g, *_ = np.linalg.lstsq(A, u, rcond=None); r = np.linalg.norm(u - A @ g) / np.linalg.norm(u)
        if best is None or r < best[2]: best = (tau, g, r)
    return best, r0
def analyse(rows, label):
    out = []; global cfo; cfo = []
    for _, r in rows.iterrows():
        o = r.onset - PRE
        u1, u2 = (v[2 * o:2 * (o + N)].astype(np.float32).view(np.complex64).astype(complex) for v in m)
        # align: find message start (sub-sample) that best fits antenna 1 alone
        cand = [(s, ideal(r.hex, s)) for s in np.arange(PRE - 6, PRE + 6, 0.1)]
        s0 = max(cand, key=lambda sp: abs(np.vdot(sp[1], u1)) / np.linalg.norm(sp[1]))[0]
        p0 = ideal(r.hex, s0)
        z = np.zeros(1 << 14, complex); z[:N] = u1 * p0
        f = np.fft.fftfreq(1 << 14)[np.argmax(np.abs(np.fft.fft(z)))]
        rot = np.exp(-2j * np.pi * f * np.arange(N)); u1 = u1 * rot; u2 = u2 * rot
        cfo.append(f * 2.4e3)
        taus = [(d, ideal(r.hex, s0 + d)) for d in np.arange(0.3, 6.01, 0.1)]
        (t1, g1, e1), e10 = fit(u1, p0, taus)
        (t2, g2, e2), e20 = fit(u2, p0, taus)
        # joint: same tau for both antennas
        out.append(dict(tau1=t1, tau2=t2, ratio1=abs(g1[1]) / abs(g1[0]), ratio2=abs(g2[1]) / abs(g2[0]),
                        res1_single=e10, res1_two=e1, res2_single=e20, res2_two=e2,
                        direct_db=20 * np.log10(abs(g1[0]) / abs(g2[0])), refl_db=20 * np.log10(abs(g1[1]) / abs(g2[1])),
                        dphase_direct=np.degrees(np.angle(g1[0] * np.conj(g2[0]))), dphase_refl=np.degrees(np.angle(g1[1] * np.conj(g2[1])))))
    d = pd.DataFrame(out); d['cfo_khz'] = cfo
    print(label); print(d.describe().round(2).loc[["mean", "std", "min", "50%", "max"]].T)
    return d
d = analyse(t[t.icao == "A53DB2"], "A53DB2")
d.to_csv(OUT + "/fit_A53DB2.csv", index=False)
analyse(t[(t.base == 1) & (t.snr_db > 18) & (t.icao != "A53DB2")].head(40), "other strong aircraft (baseline decodes)")
