"""Does combining rx1/rx2 coherently BEFORE decoding recover more messages than |rx1|+|rx2|?

Every method sees the same candidate bursts (found on |rx1|+|rx2|), the same demodulator and the same 51 start
offsets, so differences come only from how the antennas are combined. Channels are first scaled to equal noise.
A message counts if it is DF17/18 with a valid CRC.

  simple sum      |rx1|+|rx2|                     (baseline)
  measured        |rx1 + e^{j phi} rx2|, phi measured on the burst
  measured+wt     |w^H x|, w = principal eigenvector of the burst covariance (phase and amplitude)
  N shifts        superset of N equally spaced fixed phase shifts
  hybrid k        superset of the k of 8 fixed shifts nearest the measured phase
  8 weights       CONTROL for "more tries": superset of 8 simple sums with different rx1:rx2 weights, no phase used
  wrong           measured phase + 180 deg        (sanity check)

Usage: python beamform_experiment.py RX1.dat RX2.dat [start_s dur_s thresh_x_median]
Writes per-message results to analysis/results/beamform_<chunk>_<thr>.csv
"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "decoder"))
from decode_pair import _GEN, _HALF, FS, MSG_US, OFFSETS, SPU, crc_ok, find_bursts, load_block  # noqa: E402

ON, LEN = 10, 330                                   # burst onset position and length of each cut-out window
WEIGHTS_DB = [-9, -6, -3, 0, 3, 6, 9, 12]

# CRC remainder of each single-bit message, so many candidates are checked at once
H = np.zeros((112, 24), np.int32)
for _k in range(112):
    _v = 1 << (111 - _k)
    for _i in range(111, 23, -1):
        if _v >> _i & 1:
            _v ^= _GEN << (_i - 24)
    H[_k] = [(_v >> (23 - b)) & 1 for b in range(24)]


def demod_matrix():
    """D @ envelope = (1st half - 2nd half) level for every start offset and bit.
    Same linear interpolation as decode_pair.demod_candidates, written as one matrix."""
    t = ((ON + OFFSETS)[:, None] + (8 + 0.5 * np.arange(224))[None, :] * SPU)[:, :, None] + _HALF
    i = np.floor(t).astype(int)
    f = t - i
    M = np.zeros((len(OFFSETS) * 224, LEN))
    row = np.repeat(np.arange(len(M)), len(_HALF))
    np.add.at(M, (row, i.ravel()), (1 - f).ravel())
    np.add.at(M, (row, i.ravel() + 1), f.ravel())
    return M[0::2] - M[1::2]


D = demod_matrix()


def decode_all(E):
    """E: (LEN, n_env) envelopes -> list of 112-bit ints (or None), one per envelope."""
    bits = ((D @ E) > 0).reshape(len(OFFSETS), 112, -1).transpose(2, 0, 1).astype(np.int32)
    df = bits[:, :, :5] @ np.array([16, 8, 4, 2, 1])
    e, o = np.nonzero((df == 17) | (df == 18))
    good = ~((bits[e, o] @ H) & 1).any(1)
    out = [None] * E.shape[1]
    for k in np.unique(e[good]):
        os_ = o[good & (e == k)]
        out[k] = int("".join(map(str, bits[k, os_[len(os_) // 2]])), 2)
    return out


def main(f1, f2, start=0.0, dur=20.0, thr_x=4.0):
    m1, m2 = (np.memmap(f, dtype="<i2", mode="r") for f in (f1, f2))
    BLOCK = int(5 * FS)
    shifts = np.exp(2j * np.pi * np.arange(16) / 16)
    gains = 10 ** (np.array(WEIGHTS_DB) / 20)
    rows, passes, mixed, seen = [], [], 0, 0
    for a in range(int(start * FS), int((start + dur) * FS), BLOCK):
        x = []
        for m in (m1, m2):
            v = load_block(m, a, BLOCK)
            x.append(v * np.sqrt(np.log(2)) / np.median(np.abs(v)))     # Rayleigh median -> unit noise power
        x1, x2 = x
        mag = np.abs(x1) + np.abs(x2)
        thr = thr_x * np.median(mag)
        on = find_bursts(mag, thr)
        on = on[(on > 20) & (on + LEN < BLOCK)]
        seen += len(on)
        for o in on:
            u1, u2 = x1[o - ON:o - ON + LEN], x2[o - ON:o - ON + LEN]
            p = np.flatnonzero(mag[o:o + int(MSG_US * SPU)] > thr) + ON
            z = u1[p] * np.conj(u2[p])
            c = z.sum()
            P1, P2 = np.vdot(u1[p], u1[p]).real, np.vdot(u2[p], u2[p]).real
            w = np.linalg.eigh(np.array([[P1, c], [np.conj(c), P2]]))[1][:, -1]
            ph = c / (abs(c) + 1e-12)
            a1, a2 = np.abs(u1), np.abs(u2)
            E = np.stack([a1, a2, a1 + a2, np.abs(u1 + ph * u2), np.abs(np.conj(w[0]) * u1 + np.conj(w[1]) * u2),
                          np.abs(u1 - ph * u2)] + [np.abs(u1 + s * u2) for s in shifts]
                         + [a1 + g * a2 for g in gains], axis=1).astype(np.float64)
            d = decode_all(E)
            msgs = {v for v in d if v is not None}
            if not msgs:
                continue
            assert all(crc_ok(v) for v in msgs)
            mixed += len(msgs) > 1
            ok = np.array([v is not None for v in d])
            S8 = ok[6:22:2]
            near = np.argsort(-(np.conj(shifts[::2]) * ph).real)        # of the 8 shifts, nearest to measured first
            half = len(p) // 2
            drift = np.degrees(np.angle(z[half:].sum() * np.conj(z[:half].sum())))
            passes.append(dict(zip(
                ["rx1 only", "rx2 only", "simple sum", "measured", "measured+wt", "wrong", "2 shifts", "4 shifts", "8 shifts",
                 "16 shifts", "hybrid 2", "hybrid 3", "8 weights"],
                [*ok[:6], S8[::4].any(), S8[::2].any(), S8.any(), ok[6:22].any(), S8[near[:2]].any(), S8[near[:3]].any(), ok[22:].any()])))
            rows.append(dict(sample=a + o, hex=f"{sorted(msgs)[0]:028X}", snr_db=10 * np.log10((P1 + P2) / len(p) / 2),
                             drift_deg=drift, rho=abs(c) / np.sqrt(P1 * P2), n_best=int(S8.sum())))
    T, G = pd.DataFrame(rows), pd.DataFrame(passes)
    G["8 shifts + sum"] = G["8 shifts"] | G["simple sum"]
    G["8 shifts + measured+wt"] = G["8 shifts"] | G["measured+wt"]
    G["8 shifts + 8 weights"] = G["8 shifts"] | G["8 weights"]
    base = G["simple sum"]
    chunk = os.path.basename(f1).split("_")[1][:15]
    q = pd.qcut(T.snr_db, 4, labels=False)
    icao = T.hex.str[2:8]
    once = ~icao.duplicated(keep=False)
    print(f"\n{chunk} {dur:g}s thr {thr_x:g}x: {seen} bursts, {len(G)} decodable by any method, {mixed} bursts gave 2 different messages")
    print("SNR quartile edges (dB):", np.round(T.snr_db.quantile([0, .25, .5, .75, 1]).to_numpy(), 1))
    print(f"  {'method':23s} {'msgs':>5s} {'vs sum':>7s}  new lost | gain by SNR quartile, weak->strong | once-only ICAOs")
    for n in G:
        r = G[n]
        g = [f"{100 * (r[q == k].sum() / base[q == k].sum() - 1):+6.1f}%" for k in range(4)]
        print(f"  {n:23s} {r.sum():5d} {100 * (r.sum() / base.sum() - 1):+6.1f}% {(r & ~base).sum():4d} {(~r & base).sum():4d} | {' '.join(g)} | {(once & r).sum()}")
    for name, s in (("missed by 8 shifts, found by sum", base & ~G["8 shifts"]), ("found by both", base & G["8 shifts"]),
                    ("found by 8 shifts, missed by measured+wt", G["8 shifts"] & ~G["measured+wt"])):
        t = T[s]
        print(f"  {name}: n={len(t)}, median SNR {t.snr_db.median():.1f} dB, |phase change 1st->2nd half| median {t.drift_deg.abs().median():.0f} deg, rho {t.rho.median():.2f}")
    pd.concat([T, G.astype(int)], axis=1).to_csv(os.path.join(HERE, "..", "..", "results", f"beamform_{chunk}_{thr_x:g}x.csv"), index=False)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], *map(float, sys.argv[3:]))
