"""Software estimate of two dump1090 ideas added to OUR design (the card's exact Python model), before touching the hardware.

  A: 1-bit error correction. A decoder whose CRC fails but whose DF reads 17/18: if the CRC remainder equals the remainder of
     a single-bit error at bit 5..111 (DF bits excluded), flip that bit. Applied to all 30 decoders, so baseline and
     beamforming both get it.
  B: second burst context. A threshold crossing that passes a preamble check (4 pulses above the threshold, louder than the
     quiet slots) INSIDE a burst that is already open, while the second context is free, opens a second 290-sample burst,
     decoded by the same 30 decoders. Messages already found by the first context (same hex within 300 samples) don't count.

Usage: python estimate_features.py OUT_DIR RX1.dat [MAX_SECONDS]   -> OUT_DIR/<HHMMSS>.csv (one row per burst with a message) + summary line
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
BLOCK = 4_800_000
PULSES = [(0, 2), (2, 4), (8, 10), (10, 13)]              # sample ranges of the 4 preamble pulses (0, 1, 3.5, 4.5 us)
QUIET = [5, 6, 14, 15, 16, 17]                            # samples between / after the pulses
P2Q = float(os.environ.get("P2Q", 2.0))                   # weakest pulse must be this much louder than the mean quiet sample
MIN_IN = 20                                               # second burst must start at least this many samples into the first
POW = 1 << np.arange(24)
SYN1 = {int(v): i for i, v in enumerate(H.astype(np.int64) @ POW) if i >= 5}   # remainder of a 1-bit error -> bit


def S(x):
    return hs.strength(x.real, x.imag, "3/8")


def decode(m, onsets):
    """30 decoders on each burst -> list of dicts (onset, base, beam, base_fix, beam_fix, hex)."""
    hs.LANES10 = np.array(LANES)
    D, Hf = hs.lane_matrix(), H.astype(np.float32)
    out = []
    for b in range(0, len(onsets), 64):
        o = onsets[b:b + 64]
        ix = o[:, None] + np.arange(N)
        u1, u2 = (np.stack([v[2 * ix], v[2 * ix + 1]], -1).astype(np.float32).view(np.complex64)[..., 0] for v in m)
        E = np.concatenate([S(u1[:, None] + ROT[None, :, None] * u2[:, None]), (S(u1) + S(u2))[:, None]], 1)
        bits = ((D @ E.reshape(-1, N).T) > 0).reshape(len(LANES), 112, len(o), 5)
        df = np.tensordot(np.array([16, 8, 4, 2, 1]), bits[:, :5], axes=(0, 1))
        l, k, g = np.nonzero((df == 17) | (df == 18))
        B = bits[l, :, k, g]
        syn = (np.rint(B.astype(np.float32) @ Hf).astype(np.int64) & 1) @ POW
        fixpos = np.array([SYN1.get(int(s), -1) for s in syn])
        ok, fx = syn == 0, (syn != 0) & (fixpos >= 0)
        for i in np.unique(k[ok | fx]):
            q = np.flatnonzero(k == i)
            exact = {"base": ok[q][g[q] == 4].any(), "beam": ok[q][g[q] < 4].any()}
            fixed = {"base": fx[q][g[q] == 4].any(), "beam": fx[q][g[q] < 4].any()}
            j = q[ok[q]][0] if ok[q].any() else q[fx[q]][0]
            msg = B[j].copy()
            if not ok[j]:
                msg[fixpos[j]] ^= True
            out.append(dict(onset=o[i], hex=np.packbits(msg).tobytes().hex().upper(), base=int(exact["base"]), beam=int(exact["beam"]),
                            base_fix=int(exact["base"] or fixed["base"]), beam_fix=int(exact["beam"] or fixed["beam"])))
    return out


def main(out_dir, f1, max_s=None):
    os.makedirs(out_dir, exist_ok=True)
    m = [np.memmap(f, "<i2", "r") for f in (f1, f1.replace("_rx1", "_rx2"))]
    n = min(len(a) for a in m) // 2
    if max_s:
        n = min(n, int(float(max_s) * hs.FS))

    def simple_sum(a, b):
        b = min(b, n)
        return sum(hs.strength(v[2 * a:2 * b:2].astype(np.int32), v[2 * a + 1:2 * b:2].astype(np.int32), "3/8") for v in m)

    hist = np.zeros(45057, np.int64)                      # threshold exactly as the host
    for a in range(0, n, BLOCK):
        hist += np.bincount(simple_sum(a, a + BLOCK), minlength=len(hist))
    c = np.cumsum(hist)
    thr = int(3 * (np.searchsorted(c, (n + 1) // 2) + np.searchsorted(c, n // 2 + 1)) / 2)

    hits, cand = [], []
    for a in range(0, n, BLOCK):
        L = simple_sum(a, a + BLOCK + 20)
        h = np.flatnonzero(L[:BLOCK] > thr)
        hits.append(a + h)
        t = h[(h > 0) & (h + 18 < len(L))]
        t = t[L[t - 1] <= thr]                            # rising edges
        P = np.min([np.max([L[t + s] for s in range(*r)], 0) for r in PULSES], 0)
        Q = np.mean([L[t + s] for s in QUIET], 0)
        cand.append(a + t[(P > thr) & (P > P2Q * Q)])
    on, _, _ = hs.detect_hits(np.concatenate(hits))
    on = on[on + hs.LANE_END < n]
    cand = np.concatenate(cand)

    # second context: candidates inside an open first-context burst, second context free
    j = np.searchsorted(on, cand, side="right") - 1
    inside = (j >= 0) & (cand - on[np.clip(j, 0, None)] >= MIN_IN) & (cand - on[np.clip(j, 0, None)] <= hs.LANE_END)
    second, free = [], -1
    for x in cand[inside]:
        if x > free and x + hs.LANE_END < n:
            second.append(x)
            free = x + hs.LANE_END
    second = np.array(second, np.int64)

    t1 = pd.DataFrame(decode(m, on)).assign(ctx=1)
    t2 = pd.DataFrame(decode(m, second)).assign(ctx=2) if len(second) else pd.DataFrame(columns=t1.columns)
    if len(t2):                                           # drop messages the first context already has
        k = pd.merge_asof(t2.sort_values("onset"), t1[["onset", "hex"]].rename(columns={"onset": "o1"}).sort_values("o1"),
                          left_on="onset", right_on="o1", by="hex", tolerance=300, direction="nearest")
        t2 = t2[k.o1.isna().values]
    t = pd.concat([t1, t2])
    chunk = os.path.basename(f1).split("_")[1][9:15]
    t.to_csv(os.path.join(out_dir, f"{chunk}.csv"), index=False)
    a, b = t[t.ctx == 1], t
    print(f"{chunk} {n / hs.FS:.1f}s thr {thr} bursts {len(on)} second_ctx_opened {len(second)} | "
          f"now: base {a.base.sum()} beam {a.beam.sum()} | A: base {a.base_fix.sum()} beam {a.beam_fix.sum()} | "
          f"B: base {b.base.sum()} beam {b.beam.sum()} | A+B: base {b.base_fix.sum()} beam {b.beam_fix.sum()}", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
