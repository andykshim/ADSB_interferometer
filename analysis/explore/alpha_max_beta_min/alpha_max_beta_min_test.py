"""Alpha-max-beta-min test: which signal-strength formula should the FPGA use? Same detector/lanes as hw_sweep.py, different magnitude:
  ratio r   max(|I|,|Q|) + r*min(|I|,|Q|)  (alpha-max-beta-min; only beta/alpha matters because strengths are only compared;
            r = 1 is today's |I|+|Q|, r = 0 is max only)
  2-piece   max(max, 7/8 max + 1/2 min)
  exact     sqrt(I^2+Q^2)
A: the formula is used for decoding only (detector stays |I|+|Q|).  B: used in the detector too.
Lanes: the 4 original, or 6 picked greedily on the TUNE recordings (per formula), always scored separately on TEST.

Usage: python alpha_max_beta_min_test.py TUNE_RX1(comma) TEST_RX1(comma) [START_S DUR_S]
"""
import os
import sys
from multiprocessing import Pool

import numpy as np

_EXPLORE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path[:0] = [os.path.join(_EXPLORE, "hw_sweep"), os.path.join(_EXPLORE, "beamforming")]
import hw_sweep as hs  # noqa: E402
from beamform_experiment import H  # noqa: E402

hs.LANES10 = np.r_[np.arange(-33, -20, 2), np.arange(-11, 12, 2)]
LANES, N = hs.LANES10, hs.LANE_END + 1
THR = [6, 4, 3.5, 3, 2.5]
RATIO = {"max only (0)": (1, 0), "1/4": (4, 1), "3/8": (8, 3), "1/2": (2, 1), "5/8": (8, 5), "3/4": (4, 3), "|I|+|Q| (1)": (1, 1)}
MAGS = list(RATIO) + ["2-piece", "exact"]
LAN4 = [-9, -5, -1, 3]
ROT = np.array([1, 1j, -1, -1j], np.complex64)


def mag(z, name):
    a, b = np.abs(z.real), np.abs(z.imag)
    if name == "exact":
        return np.sqrt(a * a + b * b)
    M, m = np.maximum(a, b), np.minimum(a, b)
    if name == "2-piece":
        return np.maximum(8 * M, 7 * M + 4 * m)
    al, be = RATIO[name]
    return al * M + be * m


def passes(D, Hf, x1, x2, on, names):
    """rows (onset, mag index, comb 0=sum 1..4=shift, lane) for every valid decode."""
    out = []
    for b in range(0, len(on), 32):
        o = on[b:b + 32]
        ix = o[:, None] + np.arange(N)
        u1, u2 = x1[ix], x2[ix]
        y = u1[:, None] + ROT[None, :, None] * u2[:, None]
        E = np.concatenate([np.concatenate([(mag(u1, n) + mag(u2, n))[:, None], mag(y, n)], 1) for n in names], 1)
        nc = E.shape[1]
        bits = ((D @ E.reshape(-1, N).T) > 0).reshape(len(LANES), 112, len(o), nc)
        df = np.tensordot(np.array([16, 8, 4, 2, 1]), bits[:, :5], axes=(0, 1))
        l, k, c = np.nonzero((df == 17) | (df == 18))
        ok = ~(np.rint(bits[l, :, k, c].astype(np.float32) @ Hf).astype(np.int32) & 1).any(1)
        l, k, c = l[ok], k[ok], c[ok]
        out.append(np.c_[o[k], c // 5, c % 5, LANES[l]])
    return np.concatenate(out)


def run(args):
    f1, start, dur = args
    D, Hf = hs.lane_matrix(), H.astype(np.float32)
    a, n = int(start * hs.FS), int(dur * hs.FS)
    x1, x2 = (np.array(np.memmap(f, "<i2", "r")[2 * a:2 * (a + n)]).astype(np.float32).view(np.complex64)
              for f in (f1, f1.replace("_rx1", "_rx2")))
    res = {}
    for mi, name in enumerate(MAGS):
        d = mag(x1, name) + mag(x2, name)
        med = float(np.median(d))
        for t in THR:
            on, _, busy = hs.detect(d, t * med)
            r = passes(D, Hf, x1, x2, on, [name])
            r[:, 1] = mi
            res["B", t, mi] = (r, busy / n)
            if name.startswith("|I|"):
                res["A", t] = passes(D, Hf, x1, x2, on, MAGS)
    return res


def pool(R, key):
    P = []
    for k, r in enumerate(R):
        q = (r[key] if key[0] == "A" else r[key][0]).copy()
        q[:, 0] += k * 10**9
        P.append(q)
    return np.concatenate(P)


def count(r, mi, combs, lanes):
    return len(np.unique(r[(r[:, 1] == mi) & np.isin(r[:, 2], combs) & np.isin(r[:, 3], lanes), 0]))


def greedy(r, mi, combs, n):
    r = r[(r[:, 1] == mi) & np.isin(r[:, 2], combs)]
    got, pick = np.empty(0, np.int64), []
    for _ in range(n):
        s = [len(np.setdiff1d(r[r[:, 3] == l, 0], got)) for l in LANES]
        pick.append(int(LANES[int(np.argmax(s))])); got = np.union1d(got, r[r[:, 3] == pick[-1], 0])
    return pick


if __name__ == "__main__":
    tune, test = sys.argv[1].split(","), sys.argv[2].split(",")
    start, dur = (float(v) for v in (sys.argv[3:5] if len(sys.argv) > 4 else (0, 20)))
    with Pool(3) as p:
        R = p.map(run, [(f, start, dur) for f in tune + test], chunksize=1)
    T, V = R[:len(tune)], R[len(tune):]
    L1 = MAGS.index("|I|+|Q| (1)")
    S4 = [1, 2, 3, 4]
    bt, bv = (count(pool(X, ("A", 6)), L1, [0], hs.HW8) for X in (T, V))
    print(f"current design: tune {bt}, test {bv}. Cells: % gain over it, tune/test")
    for mode in "AB":
        for label, combs, six in (("simple sum, 4 lanes", [0], 0), ("4 shifts, 4 lanes", S4, 0), ("4 shifts, 6 re-picked lanes", S4, 1)):
            print(f"\n{mode}: {'decoder only' if mode == 'A' else 'decoder + detector'} | {label}")
            print(f"{'':14s}" + "".join(f"{t:>13g}x" for t in THR))
            for mi, name in enumerate(MAGS):
                cells = []
                for t in THR:
                    key = ("A", t) if mode == "A" else ("B", t, mi)
                    a, b = pool(T, key), pool(V, key)
                    ln = greedy(a, mi, combs, 6) if six else LAN4
                    cells.append(f"{100 * (count(a, mi, combs, ln) / bt - 1):+6.1f}/{100 * (count(b, mi, combs, ln) / bv - 1):+6.1f}")
                print(f"{name:14s}" + "".join(f"{c:>14s}" for c in cells))
    k3 = [np.mean([r["B", 3, mi][1] for r in R]) for mi in range(len(MAGS))]
    print("\ndetector busy at 3x: " + ", ".join(f"{n} {100 * v:.0f}%" for n, v in zip(MAGS, k3)))
    print("6 lanes picked at 3x (mode B): " + "; ".join(f"{MAGS[mi]} {[l / 10 for l in greedy(pool(T, ('B', 3, mi)), mi, S4, 6)]}" for mi in (3, L1, 8)))
