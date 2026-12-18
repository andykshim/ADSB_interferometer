"""MVDR vs the card's 4 fixed phase shifts, software only. Same detector, threshold, strength, 6 start times and CRC as the card.

Per burst (290 samples from the onset), x = [antenna 1, antenna 2]:
  a = direction of the wanted signal, from the preamble only (main eigenvector of the 2x2 covariance of samples 0..14)
  R = 2x2 covariance over the whole burst (+ small diagonal loading)
  mvdr:  w = R^-1 a / (a^H R^-1 a)                 can put a null on a second signal (overlap, strong echo)
  mrc:   w = a                                     control: steering without R (amplitude + phase)
  equal: w = a / |a| per element                   control: steering, phase only (equal gain)
  output y = w^H x, then strength 8max+3min and the same bit decisions as the card.

Usage: python mvdr.py OUT_DIR RX1.dat [MAX_SECONDS]  ->  OUT_DIR/<HHMMSS>.csv, one row per burst that any method decodes, + one summary line
Columns: base, beam (any fixed shift), mvdr, mrc, equal = decoded by that method; corr = |antenna correlation| over the burst;
  mvdr_new = mvdr gave a message the card's 30 decoders did not, in a burst where they did decode one (overlap)
"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "explore", d) for d in ("hw_sweep", "beamforming")]
import hw_sweep as hs  # noqa: E402
from beamform_experiment import H  # noqa: E402

LANES = [-3, -7, 1, 9, -9, -31]
ROT = np.array([1, 1j, -1, -1j], np.complex64)
N = hs.LANE_END + 1
PRE = 15                                                  # preamble samples used for the steering vector (pulses at 0-12)
LOAD = float(os.environ.get("MVDR_LOAD", 0.1))                                              # diagonal loading, fraction of the burst power
BLOCK = 4_800_000
NAMES = ["s0", "s90", "s180", "s270", "base", "mvdr", "mrc", "eq"]


def S(x):
    return hs.strength(x.real, x.imag, "3/8")


def weights(u1, u2):
    """(n,N) complex -> w_mvdr, w_mrc, w_eq, each (n,2); and |correlation| over the burst."""
    def cov(a, b):
        return (np.abs(a) ** 2).mean(1), (np.abs(b) ** 2).mean(1), (a * np.conj(b)).mean(1)
    p11, p22, p12 = cov(u1[:, :PRE], u2[:, :PRE])
    lam = (p11 + p22) / 2 + np.sqrt(((p11 - p22) / 2) ** 2 + np.abs(p12) ** 2)
    a = np.stack([p12, lam - p11], 1)                    # main eigenvector of [[p11, p12], [p12*, p22]]
    a /= np.linalg.norm(a, axis=1, keepdims=True) + 1e-12
    r11, r22, r12 = cov(u1, u2)
    corr = np.abs(r12) / np.sqrt(r11 * r22 + 1e-12)
    d = LOAD * (r11 + r22)
    r11, r22 = r11 + d, r22 + d
    ri_a = np.stack([r22 * a[:, 0] - r12 * a[:, 1], -np.conj(r12) * a[:, 0] + r11 * a[:, 1]], 1)   # R^-1 a, up to 1/det
    w_mvdr = ri_a / np.sum(np.conj(a) * ri_a, 1, keepdims=True)
    return w_mvdr, a, np.exp(1j * np.angle(a)), corr


def comb(w, u1, u2):
    return np.conj(w[:, :1]) * u1 + np.conj(w[:, 1:]) * u2


def main(out_dir, f1, max_s=None):
    os.makedirs(out_dir, exist_ok=True)
    m = [np.memmap(f, "<i2", "r") for f in (f1, f1.replace("_rx1", "_rx2"))]
    n = min(len(a) for a in m) // 2
    if max_s:
        n = min(n, int(float(max_s) * hs.FS))

    def simple_sum(a, b):
        return sum(hs.strength(v[2 * a:2 * b:2].astype(np.int32), v[2 * a + 1:2 * b:2].astype(np.int32), "3/8") for v in m)

    hist = np.zeros(45057, np.int64)                      # threshold exactly as the host: floor(3 * median)
    for a in range(0, n, BLOCK):
        hist += np.bincount(simple_sum(a, min(a + BLOCK, n)), minlength=len(hist))
    c = np.cumsum(hist)
    med = (np.searchsorted(c, (n + 1) // 2) + np.searchsorted(c, n // 2 + 1)) / 2
    thr = int(3 * med)
    hits = np.concatenate([a + np.flatnonzero(simple_sum(a, min(a + BLOCK, n)) > thr) for a in range(0, n, BLOCK)])
    on, _, _ = hs.detect_hits(hits)
    on = on[on + hs.LANE_END < n]

    hs.LANES10 = np.array(LANES)
    D, Hf = hs.lane_matrix(), H.astype(np.float32)
    rows, corr_all = [], []
    for b in range(0, len(on), 64):
        o = on[b:b + 64]
        ix = o[:, None] + np.arange(N)
        u1, u2 = (np.stack([v[2 * ix], v[2 * ix + 1]], -1).astype(np.float32).view(np.complex64)[..., 0] for v in m)
        w_mvdr, w_mrc, w_eq, corr = weights(u1, u2)
        corr_all.append(corr)
        E = np.concatenate([S(u1[:, None] + ROT[None, :, None] * u2[:, None]), (S(u1) + S(u2))[:, None],
                            np.stack([S(comb(w, u1, u2)) for w in (w_mvdr, w_mrc, w_eq)], 1)], 1).astype(np.float32)
        G = E.shape[1]
        bits = ((D @ E.reshape(-1, N).T) > 0).reshape(len(LANES), 112, len(o), G)
        df = np.tensordot(np.array([16, 8, 4, 2, 1]), bits[:, :5], axes=(0, 1))
        l, k, g = np.nonzero((df == 17) | (df == 18))
        B = bits[l, :, k, g]
        ok = ~(np.rint(B.astype(np.float32) @ Hf).astype(np.int64) & 1).any(1)
        l, k, g, B = l[ok], k[ok], g[ok], B[ok]
        for i in np.unique(k):
            q = np.flatnonzero(k == i)
            got = {NAMES[j]: int((g[q] == j).any()) for j in range(G)}
            hx = {j: {np.packbits(B[x]).tobytes().hex().upper() for x in q[g[q] == j]} for j in range(G)}
            fixed = set().union(*(hx[j] for j in range(5)))
            r = q[np.argmin(g[q])]
            rows.append(dict(onset=o[i], hex=np.packbits(B[r]).tobytes().hex().upper(), base=got["base"],
                             beam=int(any(got[s] for s in NAMES[:4])), mvdr=got["mvdr"], mrc=got["mrc"], equal=got["eq"],
                             mvdr_new=int(bool(fixed) and bool(hx[5] - fixed)), n_msgs=len(set().union(*hx.values())), corr=corr[i]))
    t = pd.DataFrame(rows)
    t["icao"] = t.hex.str[2:8]
    t["typecode"] = t.hex.str[8:10].apply(int, base=16) // 8
    chunk = os.path.basename(f1).split("_")[1][9:15]
    t.to_csv(os.path.join(out_dir, f"{chunk}.csv"), index=False)
    corr_all = np.concatenate(corr_all)
    np.save(os.path.join(out_dir, f"{chunk}_corr.npy"), corr_all.astype(np.float32))
    u = (t.beam | t.base)
    print(f"{chunk} {n / hs.FS:.1f}s bursts {len(on)} base {t.base.sum()} beam {t.beam.sum()} mvdr {t.mvdr.sum()} mrc {t.mrc.sum()} "
          f"equal {t.equal.sum()} card(base|beam) {u.sum()} +mvdr {(u | t.mvdr).sum()} mvdr_only {(t.mvdr & ~u & 1).sum()}", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
